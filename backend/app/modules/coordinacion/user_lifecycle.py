from sqlalchemy import Uuid, column, delete, or_, select, table, update

from app.access import profile, require_manager
from app.models import (
    AtencionIncubadora, AuditoriaAcceso, CalculoEconomico, CanalizacionIncubadora,
    CanalizacionRutaEmprendedora, DiagnosticoIncubadora, Documento, EnvioMensaje,
    EquipoInnovaTec, ExpedienteIncubadora, Horario, Innovacion, Inscripcion, Pago,
    PerfilAcceso, PiezaDifusion, Proyecto, ProyectoHito, RegistroInicial,
    RespuestaEncuesta, RolUsuario, Solicitud, TareaRutaEmprendedora, Tutoria,
    Usuario, VisitaSalon,
)
from app.modules.compartido.services import fail, record


legacy_certificate_templates = table("plantillas_certificado", column("creado_por", Uuid()))


def lifecycle_target(db, coordinator, key):
    if key == coordinator.id:
        fail("No puedes dar de baja tu propia cuenta.", 403)
    # Use the same lock order as changes to administrative profiles.
    coordinators = db.scalars(select(Usuario).where(Usuario.rol == RolUsuario.admin)
                             .order_by(Usuario.id).with_for_update()
                             .execution_options(populate_existing=True)).all()
    if coordinator not in coordinators or not coordinator.activo:
        fail("Tu cuenta ya no tiene acceso a esta operación.", 403)
    target = record(db, Usuario, key, lock=True)
    if target.rol == RolUsuario.admin:
        require_manager(db, coordinator)
    if target.activo and profile(db, target) == "administrador" and profile(db, coordinator) != "administrador":
        fail("Conserva al menos un Administrador activo.", 409)
    return target


def erase_account(db, target, coordinator):
    key = target.id
    projects = select(Proyecto.id).where(Proyecto.usuario_id == key)
    registrations = select(RegistroInicial.id).where(RegistroInicial.user == key)
    applications = select(Solicitud.id).where(Solicitud.user == key)
    innovations = select(Innovacion.id).where(Innovacion.user == key)
    schedules = select(Horario.id).where(Horario.coordinador == key)
    documents = select(Documento.id).where(
        or_(Documento.proyecto_id.in_(projects), Documento.subido_por_id == key)
    )
    attentions = select(AtencionIncubadora.id).where(AtencionIncubadora.proyecto_id.in_(projects))

    # Remove children without cascades and detach optional references in shared records.
    db.execute(delete(CanalizacionIncubadora).where(or_(
        CanalizacionIncubadora.proyecto_id.in_(projects),
        CanalizacionIncubadora.atencion_id.in_(attentions),
    )))
    for model in (AtencionIncubadora, ExpedienteIncubadora, ProyectoHito):
        db.execute(delete(model).where(model.proyecto_id.in_(projects)))
    db.execute(delete(DiagnosticoIncubadora).where(or_(
        DiagnosticoIncubadora.usuario_id == key,
        DiagnosticoIncubadora.proyecto_id.in_(projects),
        DiagnosticoIncubadora.registro_id.in_(registrations),
    )))
    for model in (AtencionIncubadora, CanalizacionIncubadora, ProyectoHito,
                  TareaRutaEmprendedora, CanalizacionRutaEmprendedora):
        db.execute(update(model).where(model.documento_id.in_(documents)).values(documento_id=None))
    db.execute(update(Documento).where(Documento.reemplaza_id.in_(documents)).values(reemplaza_id=None))
    db.execute(delete(Documento).where(Documento.id.in_(documents)))
    db.execute(delete(EquipoInnovaTec).where(EquipoInnovaTec.innovacion_id.in_(innovations)))
    db.execute(update(EquipoInnovaTec).where(EquipoInnovaTec.proyecto_id.in_(projects)).values(proyecto_id=None))
    db.execute(delete(Proyecto).where(Proyecto.usuario_id == key))
    db.execute(update(Proyecto).where(Proyecto.registro_id.in_(registrations)).values(registro_id=None))
    db.execute(update(Proyecto).where(Proyecto.solicitud_id.in_(applications)).values(solicitud_id=None))
    db.execute(delete(Solicitud).where(Solicitud.user == key))
    db.execute(update(Solicitud).where(Solicitud.registro_id.in_(registrations)).values(registro_id=None))

    db.execute(delete(Tutoria).where(or_(Tutoria.user == key, Tutoria.slot.in_(schedules))))
    for model, owner in (
        (Horario, Horario.coordinador), (RegistroInicial, RegistroInicial.user),
        (Innovacion, Innovacion.user), (Inscripcion, Inscripcion.user),
        (Pago, Pago.user), (RespuestaEncuesta, RespuestaEncuesta.usuario_id),
        (PerfilAcceso, PerfilAcceso.usuario_id),
    ):
        db.execute(delete(model).where(owner == key))

    # Preserve other people's records and transfer operational responsibilities.
    for model, reference in (
        (ExpedienteIncubadora, ExpedienteIncubadora.asesor_id),
        (Inscripcion, Inscripcion.asistencia_por), (Pago, Pago.revisado_por_id),
        (AtencionIncubadora, AtencionIncubadora.registrado_por),
        (CalculoEconomico, CalculoEconomico.creado_por),
        (TareaRutaEmprendedora, TareaRutaEmprendedora.creado_por),
        (TareaRutaEmprendedora, TareaRutaEmprendedora.revisado_por),
        (CanalizacionRutaEmprendedora, CanalizacionRutaEmprendedora.creado_por),
    ):
        db.execute(update(model).where(reference == key).values({reference: None}))
    for model in (AtencionIncubadora, TareaRutaEmprendedora, PiezaDifusion, VisitaSalon, EnvioMensaje):
        db.execute(update(model).where(model.responsable_id == key).values(responsable_id=coordinator.id))
    db.execute(update(legacy_certificate_templates)
               .where(legacy_certificate_templates.c.creado_por == key).values(creado_por=None))

    db.execute(delete(AuditoriaAcceso).where(or_(
        AuditoriaAcceso.actor_id == key,
        (AuditoriaAcceso.entidad.in_(("usuarios", "perfiles_acceso"))) &
        (AuditoriaAcceso.registro_id == str(key)),
        (AuditoriaAcceso.entidad == "codigos_cuenta") &
        AuditoriaAcceso.registro_id.startswith(f"{key}:"),
    )))
    db.execute(delete(Usuario).where(Usuario.id == key))
    db.add(AuditoriaAcceso(actor_id=coordinator.id, entidad="usuarios", registro_id=str(key),
                          operacion="eliminar", campos=["baja_definitiva"]))
    db.commit()
