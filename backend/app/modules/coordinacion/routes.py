from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, StrictBool
from app.auth.security import get_current_user, require_role
from app.auth.email_codes import ASSISTED_RECOVERY, EXPIRATION, prepare_code
from app.auth.rate_limit import login_attempt
from app.models.usuario import RolUsuario
from app.models import Proyecto, Usuario, Evento, EquipoInnovaTec
from app.access import department, has_department_access, require_manager
from app.modules.compartido.documents import download_response
from app.modules.compartido.services import fail, record
from app.schemas.usuario import AutorizarRecuperacion
from app.modules.coordinacion.user_lifecycle import erase_account, lifecycle_target
from app.modules.coordinacion.event_reports import EXCEL_MIME, EventReportFilters, event_stats, export_event_stats
from app.database import get_db
from sqlalchemy import select, func
from sqlalchemy.orm import Session

router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(require_role(RolUsuario.admin))],
)


class AccountStatus(BaseModel):
    activo: StrictBool


class ConfirmAccountDeletion(BaseModel):
    correo: str


@router.patch("/usuarios/{usuario_id}/estado")
def set_account_status(
    usuario_id: UUID, datos: AccountStatus, db: Session = Depends(get_db),
    coordinator: Usuario = Depends(get_current_user),
):
    user = lifecycle_target(db, coordinator, usuario_id)
    if user.activo != datos.activo:
        user.activo = datos.activo
        user.auth_version += 1
    db.commit()
    return {"activo": user.activo}


@router.post("/usuarios/{usuario_id}/baja-definitiva", status_code=204)
def delete_account_permanently(
    usuario_id: UUID, datos: ConfirmAccountDeletion, db: Session = Depends(get_db),
    coordinator: Usuario = Depends(get_current_user),
):
    user = lifecycle_target(db, coordinator, usuario_id)
    if datos.correo.strip().lower() != user.correo.strip().lower():
        fail("Escribe el correo de la cuenta para confirmar la baja definitiva.", 422)
    erase_account(db, user, coordinator)


@router.post("/usuarios/{usuario_id}/recuperacion", status_code=201)
def autorizar_recuperacion(
    usuario_id: UUID, datos: AutorizarRecuperacion, response: Response,
    db: Session = Depends(get_db), coordinator: Usuario = Depends(get_current_user),
):
    login_attempt(f"assisted-recovery:{coordinator.id}")
    user = record(db, Usuario, usuario_id, lock=True)
    if not user.activo:
        fail("Reactiva la cuenta antes de generar un código de recuperación.", 409)
    if user.id == coordinator.id:
        fail("Solicita el código a otra persona autorizada de Coordinación.", 403)
    if user.rol == RolUsuario.admin:
        require_manager(db, coordinator)
    code = prepare_code(db, user, ASSISTED_RECOVERY)
    if code is None:
        raise HTTPException(429, "Espera un minuto antes de generar otro código.")

    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return {"codigo": code, "vigencia_minutos": int(EXPIRATION.total_seconds() // 60)}


@router.get("/dashboard")
def dashboard_resumen(db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    current_department = department(db, user)
    projects = select(func.count()).select_from(Proyecto)
    events = select(func.count()).select_from(Evento).where(Evento.estatus == "Activo")
    if current_department == "incubadora":
        projects = projects.where(~Proyecto.id.in_(
            select(EquipoInnovaTec.proyecto_id).where(EquipoInnovaTec.proyecto_id.is_not(None))
        ))
        events = events.where(Evento.departamento == "incubadora")
    elif current_department == "innovatec":
        projects = projects.where(Proyecto.id.in_(
            select(EquipoInnovaTec.proyecto_id).where(EquipoInnovaTec.proyecto_id.is_not(None))
        ))
        events = events.where(Evento.departamento == "innovatec")
    return {
        "proyectos": db.scalar(projects),
        "emprendedores": db.scalar(select(func.count()).select_from(Usuario).where(Usuario.rol == RolUsuario.estudiante)),
        "eventos_activos": db.scalar(events),
        "progreso_promedio": float(db.scalar(select(func.avg(Proyecto.progreso))) or 0),
    }


@router.get("/reportes/inscripciones-incubadora")
def event_registration_stats(
    filters: EventReportFilters = Depends(),
    db: Session = Depends(get_db),
    user: Usuario = Depends(get_current_user),
):
    if not has_department_access(db, user, "incubadora"):
        fail("No tienes acceso a este reporte.", 403)
    return event_stats(db, filters)


@router.get("/reportes/inscripciones-incubadora/excel")
def event_registration_excel(
    filters: EventReportFilters = Depends(),
    db: Session = Depends(get_db),
    user: Usuario = Depends(get_current_user),
):
    if not has_department_access(db, user, "incubadora"):
        fail("No tienes acceso a este reporte.", 403)
    return download_response(export_event_stats(db, filters), EXCEL_MIME, "inscripciones-incubadora.xlsx")
