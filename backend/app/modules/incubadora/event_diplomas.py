"""Validate event diploma layouts and render the stored registration snapshot."""
from base64 import b64decode
from io import BytesIO
from typing import Annotated, Literal

from PIL import Image
from pydantic import Field, StrictBool, field_validator, model_validator
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from app.models import Inscripcion, RolUsuario
from app.schemas.validation import RequestInput


MAX_LOGOS = 4
PNG_PREFIX = "data:image/png;base64,"
PERCENT = Annotated[float, Field(ge=0, le=100)]


class DiplomaElement(RequestInput):
    x: PERCENT
    y: float = Field(ge=0, le=95)
    ancho: float = Field(ge=5, le=100)

    @model_validator(mode="after")
    def fits_width(self):
        if self.x + self.ancho > 100.001:
            raise ValueError("El elemento debe quedar dentro del ancho de la hoja.")
        return self


class DiplomaText(DiplomaElement):
    tipo: Literal["texto", "estudiante", "evento", "fecha"]
    texto: str = Field(default="", max_length=160)
    tamano: float = Field(ge=8, le=64)


class DiplomaLogo(DiplomaElement):
    tipo: Literal["logo"]
    png: str = Field(max_length=len(PNG_PREFIX) + 699_052)

    @field_validator("png")
    @classmethod
    def valid_png(cls, value):
        try:
            if not value.startswith(PNG_PREFIX):
                raise ValueError()
            raw = b64decode(value[len(PNG_PREFIX):], validate=True)
            if len(raw) > 512 * 1024:
                raise ValueError()
            with Image.open(BytesIO(raw), formats=["PNG"]) as image:
                if max(image.size) > 2048 or getattr(image, "is_animated", False):
                    raise ValueError()
                image.load()
        except (ValueError, SyntaxError, OSError, Image.DecompressionBombError):
            raise ValueError("Usa un PNG estático de hasta 512 KB y 2048 píxeles por lado.") from None
        return value


class DiplomaDesign(RequestInput):
    activo: StrictBool
    orientacion: Literal["horizontal", "vertical"]
    elementos: list[DiplomaLogo | DiplomaText] = Field(max_length=20)

    @model_validator(mode="after")
    def automatic_fields(self):
        kinds = [element.tipo for element in self.elementos]
        if kinds.count("logo") > MAX_LOGOS:
            raise ValueError("Puedes agregar hasta cuatro logos.")
        if self.activo and not {"estudiante", "fecha"}.issubset(kinds):
            raise ValueError("Agrega los campos Nombre del estudiante y Fecha de registro.")
        return self


def build_event_diploma(design, event, student, registration_date):
    width, height = (842, 595) if design["orientacion"] == "horizontal" else (595, 842)
    out = BytesIO()
    pdf = Canvas(out, pagesize=(width, height))
    pdf.setTitle("Diploma de inscripción")
    values = {
        "estudiante": student.nombre,
        "evento": event.nombre,
        "fecha": registration_date.strftime("%d/%m/%Y"),
    }
    for item in design["elementos"]:
        left = width * item["x"] / 100
        top = height * item["y"] / 100
        available_width = width * item["ancho"] / 100
        if item["tipo"] == "logo":
            image = ImageReader(BytesIO(b64decode(item["png"][len(PNG_PREFIX):])))
            image_width, image_height = image.getSize()
            scale = min(available_width / image_width, (height - top) / image_height)
            if scale > 0:
                pdf.drawImage(image, left, height - top - image_height * scale,
                              width=image_width * scale, height=image_height * scale, mask="auto")
        else:
            value = values.get(item["tipo"], item.get("texto", ""))
            value = " ".join(value.split())
            size = min(item["tamano"], height - top)
            if not value or size <= 0:
                continue
            measured = pdf.stringWidth(value, "Helvetica", size)
            if measured > available_width:
                size *= available_width / measured
            pdf.setFont("Helvetica", size)
            pdf.drawCentredString(left + available_width / 2, height - top - size * 0.8, value)
    pdf.showPage()
    pdf.save()
    return out.getvalue()


def confirmed_event_registration(event, participant, registration_date):
    registration = Inscripcion(event=event.id, user=participant.id, estatus="Confirmada",
                                fecha_registro=registration_date)
    design = event.diseno_diploma
    if (event.departamento == "incubadora" and participant.rol == RolUsuario.estudiante
            and design and design["activo"]):
        registration.diploma_pdf = build_event_diploma(design, event, participant, registration_date)
    return registration
