import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database import SessionLocal, get_db
from app.models.usuario import Usuario, RolUsuario
from app.schemas.usuario import (
    CambiarPassword, CodigoRequerido, CorreoCuenta, LoginRequest, RecuperarPassword,
    TokenResponse, UsuarioCreate, UsuarioOut, VerificarCodigo,
)
from app.config import settings
from app.auth.email_codes import ASSISTED_RECOVERY, consume_code, issue_code, require_mail
from app.auth.security import hash_password, verify_password, create_access_token, get_current_user
from app.auth.rate_limit import login_attempt, public_attempt

router = APIRouter(prefix="/auth", tags=["auth"])



@router.post("/registro", response_model=UsuarioOut, status_code=status.HTTP_201_CREATED)
def registrar_usuario(datos: UsuarioCreate, db: Session = Depends(get_db)):
    if datos.rol == RolUsuario.admin:
        raise HTTPException(status_code=403, detail="Solo una coordinadora puede crear otra cuenta administrativa.")
    datos.correo = datos.correo.lower()
    datos.nombre = datos.nombre.strip()
    if not datos.nombre:
        raise HTTPException(status_code=422, detail="Escribe tu nombre.")
    existente = db.query(Usuario).filter(func.lower(func.trim(Usuario.correo)) == datos.correo).first()
    if existente:
        raise HTTPException(status_code=409, detail="Ese correo ya está registrado")

    usuario = Usuario(
        nombre=datos.nombre,
        correo=datos.correo,
        password_hash=hash_password(datos.password),
        rol=datos.rol,
    )
    db.add(usuario)
    db.commit()
    db.refresh(usuario)
    return usuario



def account(db, correo, *, lock=False):
    query = db.query(Usuario).filter(func.lower(func.trim(Usuario.correo)) == correo)
    return (query.with_for_update() if lock else query).first()


def token_for(user):
    token = create_access_token({"sub": str(user.id), "rol": user.rol.value, "version": user.auth_version})
    return TokenResponse(access_token=token)


@router.post("/login", response_model=TokenResponse | CodigoRequerido)
def login(datos: LoginRequest, db: Session = Depends(get_db)):
    login_attempt(datos.correo)
    user = account(db, datos.correo, lock=settings.email_login_required)
    if not user or not verify_password(datos.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Correo o contraseña incorrectos")

    if settings.email_login_required:
        require_mail()
        issue_code(db, user, "login")
        return CodigoRequerido()
    return token_for(user)


@router.post("/login/codigo", response_model=TokenResponse)
def verificar_login(datos: VerificarCodigo, db: Session = Depends(get_db)):
    login_attempt(datos.correo)
    user = account(db, datos.correo, lock=True)
    consume_code(db, user, "login", datos.codigo)
    token = token_for(user)
    db.commit()
    return token


def enviar_recuperacion(correo):
    with SessionLocal() as db:
        user = account(db, correo, lock=True)
        if user:
            try:
                issue_code(db, user, "recovery")
            except HTTPException:
                logging.getLogger(__name__).warning("No se pudo enviar un correo de recuperación.")


@router.post("/recuperacion", status_code=202)
def solicitar_recuperacion(datos: CorreoCuenta, request: Request, tasks: BackgroundTasks):
    require_mail()
    public_attempt("account-recovery", request.client.host if request.client else "unknown")
    login_attempt(f"recovery:{datos.correo}")
    tasks.add_task(enviar_recuperacion, datos.correo)
    return {"mensaje": "Si el correo corresponde a una cuenta, recibirás un código."}


@router.post("/recuperacion/confirmar", status_code=204)
def confirmar_recuperacion(datos: RecuperarPassword, db: Session = Depends(get_db)):
    login_attempt(f"recovery-verification:{datos.correo}")
    user = account(db, datos.correo, lock=True)
    purpose = ASSISTED_RECOVERY if datos.metodo == "coordinacion" else "recovery"
    consume_code(db, user, purpose, datos.codigo)
    db.info["actor_id"] = user.id
    user.password_hash = hash_password(datos.password)
    user.auth_version += 1
    db.commit()


@router.post("/password", status_code=204)
def cambiar_password(
    datos: CambiarPassword, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db),
):
    login_attempt(f"change-password:{user.id}")
    session_version = user.auth_version
    current = db.query(Usuario).filter_by(id=user.id).populate_existing().with_for_update().one()
    if current.auth_version != session_version:
        raise HTTPException(401, "Tu sesión expiró. Vuelve a iniciar sesión.")
    if not verify_password(datos.password_actual, current.password_hash):
        raise HTTPException(401, "La contraseña actual es incorrecta.")
    current.password_hash = hash_password(datos.password)
    current.auth_version += 1
    db.commit()
