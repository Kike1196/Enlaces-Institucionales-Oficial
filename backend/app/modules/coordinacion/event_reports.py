"""Incubadora event registration statistics and Excel export."""
from calendar import monthrange
from collections import Counter
from datetime import date
from io import BytesIO
from uuid import UUID

from fastapi import Query
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.utils import get_column_letter
from sqlalchemy import case, func, select, true

from app.models import Evento, Inscripcion, RegistroInicial, Usuario
from app.modules.compartido.services import fail


MISSING = "Sin dato"
EXCEL_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class EventReportFilters:
    def __init__(
        self,
        evento: UUID | None = None,
        mes: str | None = Query(None, pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$"),
        desde: date | None = None,
        hasta: date | None = None,
        genero: str | None = Query(None, max_length=35),
        carrera: str | None = Query(None, max_length=160),
    ):
        if desde and hasta and desde > hasta:
            fail("La fecha inicial debe ser anterior o igual a la final.", 422)
        if mes:
            year, month = map(int, mes.split("-"))
            if not year:
                fail("Selecciona un año válido.", 422)
            start = date(year, month, 1)
            end = date(year, month, monthrange(year, month)[1])
            desde = max(desde, start) if desde else start
            hasta = min(hasta, end) if hasta else end
        self.evento = evento
        self.desde = desde
        self.hasta = hasta
        self.genero = genero
        self.carrera = carrera


def registration_rows():
    form = RegistroInicial.datos
    # Use the latest submitted form as a fallback for registrations from before reporting.
    background = (
        select(form["principal.genero"].as_string().label("genero"),
               form["principal.especialidad"].as_string().label("carrera"))
        .where(RegistroInicial.user == Usuario.id, RegistroInicial.estatus != "Borrador")
        .order_by(form["identificacion.fecha"].as_string().desc().nulls_last(),
                  form["identificacion.folio"].as_string().desc().nulls_last(), RegistroInicial.id)
        .limit(1)
        .correlate(Usuario)
        .lateral()
    )
    captured = Inscripcion.datos_reporte
    historical_gender = case(
        (background.c.genero == "F", "Femenino"),
        (background.c.genero == "M", "Masculino"),
    )
    career = func.coalesce(
        func.nullif(func.btrim(captured["carrera"].as_string()), ""),
        func.nullif(func.btrim(Usuario.especialidad), ""),
        func.nullif(func.btrim(background.c.carrera), ""), MISSING,
    )
    return (
        select(
            Evento.id.label("evento_id"), Evento.nombre.label("evento"), Evento.fecha.label("fecha_evento"),
            Inscripcion.fecha_registro, func.to_char(Inscripcion.fecha_registro, "YYYY-MM").label("mes"),
            Usuario.nombre, Usuario.correo, Usuario.rol,
            func.coalesce(func.nullif(captured["numero_control"].as_string(), ""), MISSING).label("numero_control"),
            func.coalesce(captured["genero"].as_string(), historical_gender, MISSING).label("genero"),
            career.label("carrera"),
        )
        .select_from(Inscripcion)
        .join(Evento, Evento.id == Inscripcion.event)
        .join(Usuario, Usuario.id == Inscripcion.user)
        .outerjoin(background, true())
        .where(Evento.departamento == "incubadora", Inscripcion.estatus == "Confirmada")
        .subquery()
    )


def conditions(rows, filters):
    return [
        condition for condition in (
            rows.c.evento_id == filters.evento if filters.evento else None,
            rows.c.fecha_registro >= filters.desde if filters.desde else None,
            rows.c.fecha_registro <= filters.hasta if filters.hasta else None,
            rows.c.genero == filters.genero if filters.genero else None,
            func.lower(rows.c.carrera) == filters.carrera.lower() if filters.carrera else None,
        )
        if condition is not None
    ]


def summary_query(rows, where):
    event_fields = (rows.c.evento_id, rows.c.evento, rows.c.fecha_evento, rows.c.mes)
    return (
        select(*event_fields, func.count().label("inscripciones"))
        .where(*where).group_by(*event_fields)
        .order_by(rows.c.mes.asc().nulls_last(), rows.c.fecha_evento, rows.c.evento, rows.c.evento_id)
    )


def event_stats(db, filters):
    rows = registration_rows()
    event_options = db.execute(
        select(Evento.id, Evento.nombre, Evento.fecha).where(Evento.departamento == "incubadora")
        .order_by(Evento.fecha.desc(), Evento.nombre, Evento.id)
    ).mappings()
    careers = db.scalars(
        select(func.min(rows.c.carrera)).group_by(func.lower(rows.c.carrera)).order_by(func.min(rows.c.carrera))
    )
    genders = db.scalars(select(rows.c.genero).distinct().order_by(rows.c.genero))
    year = func.to_char(Inscripcion.fecha_registro, "YYYY")
    years = db.scalars(
        select(year).select_from(Inscripcion).join(Evento, Evento.id == Inscripcion.event)
        .where(Evento.departamento == "incubadora", Inscripcion.estatus == "Confirmada", Inscripcion.fecha_registro.is_not(None))
        .distinct().order_by(year.desc())
    )
    summary = db.execute(summary_query(rows, conditions(rows, filters))).mappings()
    return {
        "eventos": [dict(row) for row in event_options],
        "carreras": list(careers),
        "generos": list(genders),
        "anios": list(years),
        "resumen": [dict(row) for row in summary],
    }


def append_row(sheet, values):
    cells = []
    for value in values:
        cell = WriteOnlyCell(sheet, value=value)
        if isinstance(value, str):
            # Keep identifiers as text, including leading zeroes and formula-like input.
            cell.data_type = "s"
        elif isinstance(value, date):
            cell.number_format = "dd/mm/yyyy"
        cells.append(cell)
    sheet.append(cells)


def export_event_stats(db, filters):
    rows = registration_rows()
    where = conditions(rows, filters)
    workbook = Workbook(write_only=True)
    summary = workbook.create_sheet("Resumen mensual")
    details = workbook.create_sheet("Inscripciones")
    for sheet, widths in ((summary, (21, 38, 20, 26)), (details, (34, 19, 32, 23, 36, 17, 38, 20, 23))):
        sheet.freeze_panes = "A2"
        for index, width in enumerate(widths, 1):
            sheet.column_dimensions[get_column_letter(index)].width = width
    append_row(details, (
        "Nombre", "Número de control", "Carrera", "Género", "Correo", "Rol",
        "Evento", "Fecha del evento", "Fecha de inscripción",
    ))
    people = db.execute(
        select(rows).where(*where)
        .order_by(rows.c.fecha_registro.asc().nulls_last(), rows.c.fecha_evento, rows.c.evento, rows.c.nombre, rows.c.correo)
        .execution_options(yield_per=1000)
    )
    totals = Counter()
    for person in people:
        totals[person.mes, person.fecha_evento, person.evento, person.evento_id] += 1
        append_row(details, (
            person.nombre, person.numero_control, person.carrera, person.genero, person.correo, person.rol.value,
            person.evento, person.fecha_evento, person.fecha_registro or MISSING,
        ))
    append_row(summary, ("Mes de inscripción", "Evento", "Fecha del evento", "Inscripciones confirmadas"))
    for (month, event_date, event, _), total in sorted(
        totals.items(), key=lambda item: (item[0][0] is None, *item[0]),
    ):
        append_row(summary, (month or MISSING, event, event_date, total))
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()
