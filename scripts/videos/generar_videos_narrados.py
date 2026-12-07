"""Genera los tutoriales narrados a partir de los guiones JSON de este directorio."""

import asyncio
import json
import math
import os
import re
import shutil
import subprocess
import time
import wave
import zipfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from uuid import NAMESPACE_URL, uuid4, uuid5
from zoneinfo import ZoneInfo

import edge_tts
from gtts import gTTS
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import expect, sync_playwright
from reportlab.pdfgen import canvas


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUTPUT = ROOT / "manual_videos"
SITE = "http://localhost:5173"
API = "http://localhost:8000"
VIEWPORT = {"width": 1366, "height": 850}
ADMIN = "admin.demo@example.com"
STUDENT = "ana.demo@example.com"
EXTERNAL = "externo.demo@example.com"
PASSWORD = "DemoTec2026!"
VOICE = "es-MX-DaliaNeural"
FPS = 24
SAMPLE_RATE = 48_000
SAMPLES_PER_FRAME = SAMPLE_RATE // FPS
FFMPEG = os.environ.get("VIDEO_FFMPEG", "ffmpeg")


def ffmpeg(*args):
    result = subprocess.run(
        [FFMPEG, "-hide_banner", "-loglevel", "error", "-nostdin", "-y", *map(str, args)],
        capture_output=True,
        text=True,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "FFmpeg no pudo procesar el archivo.")


def media_info(path):
    if shutil.which("ffprobe"):
        return json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)
        ], text=True))
    result = subprocess.run([FFMPEG, "-hide_banner", "-i", str(path)], capture_output=True, text=True)
    match = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", result.stderr)
    if not match:
        raise RuntimeError(f"No se pudo leer la duración de {path.name}.")
    hours, minutes, seconds = map(float, match.groups())
    duration = hours * 3600 + minutes * 60 + seconds
    streams = [{"codec_type": kind.lower(), "codec_name": codec, "duration": duration}
               for kind, codec in re.findall(r"\b(Video|Audio): (\w+)", result.stderr)]
    return {"format": {"duration": duration}, "streams": streams}


def seconds(frames):
    return frames / FPS


async def edge_audio(scenes, folder):
    semaphore = asyncio.Semaphore(3)

    async def synthesize(index, scene):
        async with semaphore:
            clip = folder / f"voz-{index:02}.mp3"
            for attempt in range(2):
                try:
                    voice = edge_tts.Communicate(
                        scene["narracion"], VOICE, connect_timeout=10, receive_timeout=20
                    )
                    await asyncio.wait_for(voice.save(str(clip)), timeout=32)
                    return clip
                except Exception:
                    if attempt == 1:
                        raise
                    await asyncio.sleep(1)

    results = await asyncio.gather(*(synthesize(i, s) for i, s in enumerate(scenes)), return_exceptions=True)
    error = next((value for value in results if isinstance(value, Exception)), None)
    if error is not None:
        raise error
    return results


def narrate(scenes, folder):
    try:
        # Playwright mantiene su propio bucle activo en el hilo de grabación.
        with ThreadPoolExecutor(max_workers=1) as worker:
            clips = worker.submit(lambda: asyncio.run(edge_audio(scenes, folder))).result()
        print(f"  Voz: {VOICE} (edge-tts).")
    except Exception as exc:
        print(f"  Edge TTS no respondió ({type(exc).__name__}). Se usará gTTS en español de México.")
        clips = []
        for index, scene in enumerate(scenes):
            clip = folder / f"voz-{index:02}.mp3"
            gTTS(scene["narracion"], lang="es", tld="com.mx", timeout=(10, 25)).save(str(clip))
            clips.append(clip)

    frames_by_scene = []
    narration = folder / "narracion.wav"
    with wave.open(str(narration), "wb") as track:
        track.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        for index, clip in enumerate(clips):
            decoded = folder / f"voz-{index:02}.wav"
            ffmpeg("-i", clip, "-ar", SAMPLE_RATE, "-ac", 1, "-c:a", "pcm_s16le", decoded)
            with wave.open(str(decoded), "rb") as wav:
                pcm = wav.readframes(wav.getnframes())
            if not pcm or not any(pcm):
                raise RuntimeError(f"La narración de la escena {index + 1} está vacía.")
            lead = 5 * SAMPLES_PER_FRAME
            total = lead + len(pcm) // 2 + 8 * SAMPLES_PER_FRAME
            frames = math.ceil(total / SAMPLES_PER_FRAME)
            frames_by_scene.append(frames)
            track.writeframesraw(bytes(lead * 2) + pcm + bytes(2 * (frames * SAMPLES_PER_FRAME - lead - len(pcm) // 2)))
    return narration, frames_by_scene


def seed_id(key):
    return str(uuid5(NAMESPACE_URL, f"incubadora-local-demo/{key}"))


def request(client, method, path, data=None, headers=None):
    options = {"headers": headers} if headers else {}
    if data is not None:
        options["data"] = data
    response = client.fetch(f"{API}{path}", method=method, **options)
    if not response.ok:
        raise RuntimeError(f"{path}: HTTP {response.status}. {response.text()[:400]}")
    return response.json()


def login_api(client, email):
    token = request(client, "POST", "/auth/login", {"correo": email, "password": PASSWORD})["access_token"]
    return {"Authorization": f"Bearer {token}"}


class Demo:
    """Prepara solamente ejemplos ficticios en la base de demostración local."""

    def __init__(self, client, folder):
        self.client = client
        self.code = uuid4().hex[:6].upper()
        self.email = f"recorrido.video.{self.code.lower()}@example.com"
        self.project = f"EcoKit Demo {self.code}"
        self.application = f"Kit Solar Video Demo {self.code}"
        self.event_id = str(uuid4())
        self.event_name = f"Taller de prototipos Demo {self.code}"
        self.public_event_id = str(uuid4())
        self.slot = str(uuid4())
        self.today = datetime.now(ZoneInfo("America/Mexico_City")).date()
        self.admin = login_api(client, ADMIN)

        seed_users = {seed_id(f"usuario/{alias}"): f"{alias}.demo@example.com"
                      for alias in ("admin", "ana", "luis", "maria", "pedro", "sofia", "externo")}
        state = self.admin_state()
        for user in state["data"]["users"]:
            email = user["correo"]
            if seed_users.get(user["id"]) == email:
                continue
            if not re.fullmatch(r"recorrido\.video\.[0-9a-f]{6}@example\.com", email):
                raise RuntimeError("La base local contiene cuentas ajenas a la demostración. Usa una base con el seed local para grabar los recorridos.")
        if state["user"]["departamento"] not in {"incubadora", "institucional"}:
            raise RuntimeError("La cuenta demo de Coordinación requiere acceso a Incubadora.")
        if not any(person["correo"] == EXTERNAL and person["rol"] == "externo" for person in state["data"]["users"]):
            raise RuntimeError("La cuenta externa de prueba necesita conservar el rol Externo.")

        self.pdf = folder / "Anexo demostrativo.pdf"
        pdf = canvas.Canvas(str(self.pdf))
        pdf.setTitle("Documento demostrativo")
        pdf.drawString(72, 750, "Documento demostrativo para el tutorial de Enlaces Institucionales.")
        pdf.drawString(72, 728, "Ejemplo ficticio sin datos personales. No es un documento oficial.")
        pdf.save()

        config_path = "/portal/incubadora/configuracion"
        config = self.admin_request("GET", config_path)
        if not config["aviso_aprobado"]:
            self.admin_request("PUT", config_path, {
                "version": config["version"],
                "dias_inactividad": config["dias_inactividad"],
                "aviso_privacidad": "Aviso ficticio para una grabación local con datos de demostración.",
                "aviso_aprobado": True,
            })

        diploma = [
            {"tipo": kind, "x": 10, "y": y, "ancho": 80, "tamano": size, "texto": title}
            for kind, y, size, title in (
                ("texto", 18, 34, "Diploma de inscripción"),
                ("estudiante", 36, 28, ""),
                ("evento", 51, 22, ""),
                ("fecha", 66, 16, ""),
            )
        ]
        future = self.today + timedelta(days=7)
        self.admin_request("PUT", f"/portal/events/{self.event_id}", {
            "nombre": self.event_name, "descripcion": "Actividad gratuita de demostración para revisar el registro de un prototipo.",
            "tipo": "Taller", "departamento": "incubadora", "fecha": future.isoformat(), "hora": "10:00",
            "cupo": 24, "precio": 0, "modalidad": "Presencial", "estatus": "Activo",
            "diseno_diploma": {"activo": True, "orientacion": "horizontal", "elementos": diploma},
        })
        self.admin_request("PUT", f"/portal/difusion/fichas/{self.public_event_id}", {
            "version": 0, "titulo": self.event_name, "descripcion": "Conoce cómo validar tu primera propuesta.",
            "lugar": "Incubadora de Empresas", "evento_id": self.event_id, "publicada": True,
        })
        used_dates = {slot["fecha"] for slot in state["data"]["slots"]}
        available = self.today + timedelta(days=3)
        while available.isoformat() in used_dates:
            available += timedelta(days=1)
        self.admin_request("PUT", f"/portal/slots/{self.slot}", {
            "fecha": available.isoformat(), "inicio": "11:00", "fin": "11:30",
        })
        self.reset_external(state["data"])

    def admin_request(self, method, path, payload=None):
        return request(self.client, method, path, payload, self.admin)

    def admin_state(self):
        return self.admin_request("GET", "/portal/state")

    def review(self, record, previous, new, note=""):
        self.admin_request("POST", f"/portal/initial-registrations/{record}/review", {
            "estatus_anterior": previous, "estatus": new, "observaciones": note,
        })

    def reset_external(self, data):
        """Reabre un ejemplo de una ejecución anterior para repetir el flujo."""
        owner = seed_id("usuario/externo")
        note = "Preparación de una nueva grabación del ejemplo local."
        previous = next((row for row in data["requests"] if row["user"] == owner), None)
        if previous:
            if not previous["nombre"].startswith("Kit Solar Video Demo "):
                raise RuntimeError("La cuenta externa tiene una solicitud que no pertenece a los tutoriales.")
            if previous["estatus"] == "En revisión":
                payload = {key: previous[key] for key in (
                    "registro_id", "nombre", "descripcion", "especialidad", "producto_servicio", "telefono"
                )}
                self.admin_request("PUT", f"/portal/requests/{previous['id']}", {
                    **payload, "estatus": "Rechazada", "observaciones": note,
                })
            return

        record = next((row for row in data["initialRegistrations"] if row["user"] == owner), None)
        if not record or record["estatus"] == "Borrador":
            return
        if not record["datos"].get("empresa.nombre", "").startswith("Kit Solar Video Demo "):
            raise RuntimeError("La cuenta externa tiene un registro que no pertenece a los tutoriales.")
        status = record["estatus"]
        if status == "Pendiente":
            self.review(record["id"], status, "En revisión")
            status = "En revisión"
        if status == "En revisión":
            self.review(record["id"], status, "Correcciones solicitadas", note)
        if status == "Aprobado":
            # Recupera una ejecución interrumpida justo antes de enviar su propuesta.
            data = record["datos"]
            app = str(uuid4())
            payload = {
                "registro_id": record["id"], "nombre": data["empresa.nombre"],
                "descripcion": data["descripcion.problema"], "producto_servicio": data["descripcion.producto"],
                "especialidad": data.get("principal.especialidad", ""), "telefono": data.get("principal.telefono_celular", ""),
            }
            request(self.client, "PUT", f"/portal/requests/{app}", payload, login_api(self.client, EXTERNAL))
            self.admin_request("PUT", f"/portal/requests/{app}", {**payload, "estatus": "Rechazada", "observaciones": note})


class Tour:
    def __init__(self, page, demo):
        self.page = page
        self.demo = demo
        page.set_default_timeout(12_000)
        page.on("dialog", lambda dialog: dialog.dismiss())

    def heading(self, name):
        return self.page.get_by_role("heading", name=name, exact=True)

    def button(self, name):
        return self.page.get_by_role("button", name=name, exact=True)

    def link(self, name):
        return self.page.get_by_role("link", name=name, exact=True)

    def field(self, name):
        return self.page.locator(f'[name="{name}"]')

    def row(self, text):
        return self.page.get_by_role("row").filter(
            has=self.page.get_by_text(text, exact=True)
        )

    def panel(self, title):
        return self.page.locator("section.panel").filter(has=self.heading(title))

    def show(self, locator):
        locator.evaluate("(element) => element.scrollIntoView({block:'center', behavior:'instant'})")

    def completed(self, text):
        self.page.get_by_text(text, exact=True).first.wait_for(state="visible")

    def go(self, path):
        response = self.page.goto(f"{SITE}{path}", wait_until="domcontentloaded")
        if not response or not (response.ok or response.status == 304):
            raise RuntimeError(f"No se pudo abrir {path}.")
        self.page.get_by_role("heading", level=1).first.wait_for(state="visible")
        if urlsplit(self.page.url).path != urlsplit(path).path:
            raise RuntimeError(f"{path} redirigió a {urlsplit(self.page.url).path}.")
        if self.heading("Acceso restringido").is_visible():
            raise RuntimeError(f"Acceso restringido en {path}.")

    def fill(self, **values):
        for name, value in values.items():
            self.field(name).fill(str(value))

    def login(self, email, home):
        if urlsplit(self.page.url).path != "/login":
            self.open_login()
        self.page.locator("#correo").fill(email)
        self.page.locator("#password").fill(PASSWORD)
        self.button("Iniciar sesión").click()
        self.page.wait_for_url(f"{SITE}{home}")
        self.page.locator(".portal-main").wait_for(state="visible")

    def open_login(self):
        self.go("/login")

    def enter_student(self):
        self.login(STUDENT, "/emprendedor/inicio")

    def enter_external(self):
        self.login(EXTERNAL, "/externo/inicio")

    def enter_admin(self):
        self.login(ADMIN, "/coordinador/inicio")

    def public_home(self):
        self.go("/")

    def public_events(self):
        self.go("/eventos")
        self.heading(self.demo.event_name).wait_for(state="visible")
        self.show(self.heading(self.demo.event_name))

    def public_event_detail(self):
        card = self.panel(self.demo.event_name)
        card.get_by_role("link", name="Ver detalle", exact=True).click()
        self.page.wait_for_url(f"{SITE}/eventos/{self.demo.event_id}")
        self.link("Consultar inscripción").wait_for(state="visible")

    def public_incubator(self):
        self.go("/incubadora")

    def public_catalog(self):
        self.link("Catálogo").click()
        self.page.wait_for_url(f"{SITE}/incubadora/catalogo")
        self.link("Registra tu proyecto").wait_for(state="visible")

    def signup_open(self):
        self.open_login()
        self.link("Regístrate aquí").click()
        self.page.wait_for_url(f"{SITE}/registro")
        self.heading("Crear cuenta").wait_for(state="visible")

    def signup_fill(self):
        self.button("Externo (empresa / mentor / público)").click()
        self.page.locator("#nombre").fill("Lucía Video Demo")
        self.page.locator("#correo").fill(self.demo.email)
        self.page.locator("#password").fill(PASSWORD)

    def signup_submit(self):
        self.button("Crear cuenta").click()
        self.page.wait_for_url(f"{SITE}/login")
        self.heading("Bienvenido de vuelta").wait_for(state="visible")

    def enter_signup(self):
        self.login(self.demo.email, "/externo/inicio")

    def logout(self):
        self.button("Cerrar sesión").click()
        self.page.wait_for_url(f"{SITE}/")

    def project_open(self):
        self.go("/emprendedor/proyectos/nuevo")
        self.heading("Formato de registro inicial").wait_for(state="visible")
        self.button("Registrar proyecto").wait_for(state="attached")

    def project_contact(self):
        self.fill(telefono="8440000101", institucion="Instituto Tecnológico de Saltillo",
                  carrera="Ingeniería en Sistemas", nombre=self.demo.project)
        # El formulario de esta versión no solicita el semestre que exige el perfil Estudiante.
        self.field("tipo_usuario").select_option(label="Egresado(a)")
        self.field("giro").select_option(label="Tecnología")
        self.field("etapa_proyecto").select_option(label="prototipo")
        self.show(self.field("nombre"))

    def project_description(self):
        self.fill(problema="Los talleres escolares generan sobrantes que podrían reutilizarse.",
                  producto_servicio="Un kit modular para crear prototipos con materiales recuperados.",
                  clientes="Estudiantes y docentes que organizan talleres de prototipos.",
                  diferencia="Cada pieza contiene una guía para clasificar y reutilizar los materiales.")
        self.show(self.field("producto_servicio"))

    def project_needs(self):
        self.page.get_by_label("Validar idea o prototipo", exact=True).check()
        self.fill(objetivo="Probar el kit con un grupo piloto y ajustar el modelo de negocio.")
        self.field("acepto_privacidad").check()
        self.show(self.button("Registrar proyecto"))

    def project_submit(self):
        self.button("Registrar proyecto").click()
        self.page.wait_for_url(re.compile(r"/emprendedor/proyectos/[^/]+/ruta\?seccion=economia"))
        self.page.get_by_role("heading", level=1).first.wait_for(state="visible")

    def project_list(self):
        self.go("/emprendedor/proyectos")
        self.fieldless_search("Buscar proyecto", self.demo.project)
        self.row(self.demo.project).wait_for(state="visible")

    def project_detail(self):
        self.row(self.demo.project).get_by_role("link", name="Ver", exact=True).click()
        self.heading(self.demo.project).first.wait_for(state="visible")

    def milestone_form(self):
        self.button("+ Registrar avance").click()
        self.fill(hito="Primer prototipo probado", notas="Probamos el kit con un grupo pequeño y reunimos comentarios.",
                  progreso=25)

    def milestone_save(self):
        self.button("Guardar avance").click()
        self.completed("Avance registrado.")
        self.show(self.heading("Bitácora de avances"))

    def task_form(self):
        self.button("+ Agregar tarea").click()
        self.page.get_by_role("dialog").locator('[name="nombre"]').fill("Ajustar instrucciones del kit")

    def task_save(self):
        self.page.get_by_role("dialog").get_by_role("button", name="Agregar tarea", exact=True).click()
        self.completed("Ajustar instrucciones del kit")

    def member_form(self):
        self.field("correo").fill("luis.demo@example.com")
        self.show(self.heading("Integrantes"))

    def member_save(self):
        self.button("Agregar integrante").click()
        self.completed("Integrante agregado.")
        self.panel("Integrantes").get_by_text("Luis García Demo", exact=True).wait_for(state="visible")
        self.show(self.heading("Integrantes"))

    def document_form(self):
        self.button("Subir documento").click()
        self.field("file").set_input_files(str(self.demo.pdf))

    def document_save(self):
        self.page.get_by_role("dialog").get_by_role("button", name="Enviar a revisión", exact=True).click()
        self.completed("Documento enviado a revisión.")
        self.show(self.heading("Documentos del proyecto"))

    def tutoring_open(self):
        self.go("/emprendedor/tutorias/agendar")
        self.heading("Agendar tutoría").wait_for(state="visible")

    def tutoring_choose(self):
        self.page.locator(f'input[name="slot"][value="{self.demo.slot}"]').check()
        self.show(self.button("Confirmar tutoría"))

    def tutoring_book(self):
        self.button("Confirmar tutoría").click()
        self.completed("Tutoría agendada.")
        self.heading("Próximas sesiones").wait_for(state="visible")

    def student_event_open(self):
        self.go("/emprendedor/eventos")
        self.fieldless_search("Buscar evento", self.demo.event_name)
        self.heading(self.demo.event_name).wait_for(state="visible")

    def student_event_modal(self):
        card = self.page.locator("article.event-card").filter(has=self.heading(self.demo.event_name))
        card.get_by_role("button", name="Inscribirme", exact=True).click()
        self.page.get_by_role("dialog").wait_for(state="visible")

    def student_event_data(self):
        self.fill(carrera="Ingeniería en Sistemas", numero_control="DEMO-VIDEO")
        self.field("genero").select_option(label="Femenino")

    def student_event_register(self):
        self.button("Confirmar inscripción").click()
        self.completed("Inscripción confirmada. Puedes verla en Mis inscripciones.")

    def student_registrations(self):
        self.go("/emprendedor/inscripciones")
        self.show(self.row(self.demo.event_name))

    def student_diploma(self):
        button = self.row(self.demo.event_name).get_by_role("button", name="Descargar diploma PDF", exact=True)
        self.show(button)
        with self.page.expect_download() as pending:
            button.click()
        if Path(pending.value.path()).read_bytes()[:5] != b"%PDF-":
            raise RuntimeError("La descarga del diploma no produjo un PDF.")

    def innovation_open(self):
        self.go("/innovatecnm/inicio")
        self.heading("InnovaTecNM").wait_for(state="visible")

    def innovation_records(self):
        self.go("/innovatecnm/registros")
        self.heading("Registro y seguimiento").wait_for(state="visible")

    def external_open(self):
        self.go("/externo/solicitud")
        self.heading("FORMATO DE REGISTRO").wait_for(state="visible")

    def external_person(self):
        values = {
            "identificacion.plantel": "Tecnológico de Saltillo",
            "identificacion.incubadora": "Incubadora de Empresas",
            "identificacion.numero_solicitantes": "1",
            "principal.primer_nombre": "Elena",
            "principal.apellido_paterno": "Demo",
            "principal.nacimiento": "1996-04-12",
            "principal.calle": "Calle de prueba",
            "principal.exterior": "101",
            "principal.cp": "25000",
            "principal.colonia": "Centro",
            "principal.municipio": "Saltillo",
            "principal.estado": "Coahuila",
            "principal.correo1": EXTERNAL,
            "principal.telefono_celular": "8440000102",
            "principal.firma": "Elena Demo",
        }
        self.fill(**values)
        self.field("principal.genero").select_option(label="F")
        self.field("principal.discapacidad").select_option(label="No")
        self.show(self.field("principal.primer_nombre"))

    def external_project(self):
        values = {
            "empresa.nombre": self.demo.application,
            "clasificacion.giro": "Soluciones educativas",
            "descripcion.nombre": self.demo.application,
            "descripcion.problema": "Los talleres necesitan recursos de bajo costo para enseñar energía solar.",
            "descripcion.producto": "Un kit didáctico con piezas reutilizables y guías de prácticas.",
            "descripcion.mercado": "Escuelas y talleres de Saltillo.",
            "descripcion.diferenciacion": "Piezas reparables y una guía con prácticas de distinta dificultad.",
            "descripcion.ventajas": "Un prototipo, materiales disponibles y cercanía con las escuelas.",
            "descripcion.experiencia": "Experiencia de prueba impartiendo talleres escolares.",
            "descripcion.experiencia_empresarial": "Primera experiencia con un proyecto educativo.",
            "descripcion.objetivo": "Validar un primer lote de kits con docentes.",
        }
        self.fill(**values)
        for field, value in {
            "estratificacion.tamano": "Micro Empresa", "estratificacion.sector": "Servicios",
            "clasificacion.tecnologia": "Tradicional", "clasificacion.ventas": "0 a 50",
            "descripcion.motivacion": "Oportunidad",
        }.items():
            self.field(field).select_option(label=value)
        jobs = ("convencionales", "discapacitados", "indigenas", "mujeres", "hombres", "total")
        for row in ("actuales", "generar"):
            for job in jobs:
                self.field(f"empleos.{row}.{job}").fill("0")
        self.show(self.field("descripcion.producto"))

    def external_annexes(self):
        attachments = self.page.locator('input[type="file"][aria-label^="principal: "]')
        expect(attachments).to_have_count(7)
        for attachment in attachments.all():
            expect(attachment).to_be_enabled()
            attachment.set_input_files(str(self.demo.pdf))
        self.show(attachments.first)

    def external_draft(self):
        self.button("Guardar borrador").click()
        self.completed("Borrador guardado. Puedes continuar después.")

    def external_review(self):
        self.button("Enviar a revisión").click()
        self.completed("Registro enviado. Coordinación revisará tus datos y anexos.")
        self.show(self.heading("Estado del registro"))

    def external_approved(self):
        record = next(
            (row for row in self.demo.admin_state()["data"]["initialRegistrations"]
             if row["datos"].get("empresa.nombre") == self.demo.application), None
        )
        if not record or record["estatus"] != "Pendiente":
            raise RuntimeError("El formato externo no llegó a Pendiente.")
        self.demo.review(record["id"], "Pendiente", "En revisión")
        self.demo.review(record["id"], "En revisión", "Aprobado")
        self.go("/externo/solicitud")
        submit = self.button("Enviar solicitud de proyecto")
        expect(submit).to_be_enabled()
        self.show(submit)

    def external_submit(self):
        self.button("Enviar solicitud de proyecto").click()
        self.completed("Solicitud enviada. Puedes revisar su estado aquí.")
        self.show(self.heading("Estado de mi solicitud"))

    def external_status(self):
        self.show(self.heading("Estado de mi solicitud"))
        self.panel("Estado de mi solicitud").get_by_text("En revisión", exact=True).wait_for(state="visible")

    def fieldless_search(self, label, value):
        self.page.get_by_label(label, exact=True).fill(value)

    def admin_tracking(self):
        self.go("/coordinador/seguimiento")
        self.fieldless_search("Buscar proyecto", self.demo.project)
        self.show(self.row(self.demo.project))

    def admin_project_detail(self):
        self.row(self.demo.project).get_by_role("link", name="Ver", exact=True).click()
        self.heading(self.demo.project).first.wait_for(state="visible")

    def admin_project_followup(self):
        self.show(self.button("Guardar seguimiento"))

    def admin_requests(self):
        self.go("/coordinador/solicitudes")
        self.show(self.row(self.demo.application))

    def admin_request_detail(self):
        self.row(self.demo.application).get_by_role("button", name="Revisar", exact=True).click()
        self.page.get_by_role("dialog").wait_for(state="visible")

    def admin_events(self):
        self.go("/coordinador/eventos")

    def admin_event_edit(self):
        self.show(self.row(self.demo.event_name))
        self.row(self.demo.event_name).get_by_role("link", name="Editar", exact=True).click()
        self.page.wait_for_url(f"{SITE}/coordinador/eventos/{self.demo.event_id}/editar")
        self.page.get_by_label("Nombre del evento", exact=True).wait_for(state="visible")

    def admin_event_diploma(self):
        self.show(self.heading("Diploma de inscripción"))
        expect(self.page.get_by_label("Generar diploma automáticamente", exact=True)).to_be_checked()

    def admin_event_roster(self):
        self.go(f"/coordinador/eventos/inscripciones?evento={self.demo.event_id}")
        self.heading("Personas inscritas").wait_for(state="visible")
        self.page.get_by_role("row").filter(has_text=STUDENT).wait_for(state="visible")

    def admin_reports(self):
        self.go("/coordinador/reportes/estadisticas")
        self.heading("Inscripciones a eventos de Incubadora").wait_for(state="visible")

    def admin_report_filters(self):
        filters = self.panel("Inscripciones a eventos de Incubadora")
        month = filters.locator("label").filter(has_text="Mes de inscripción").locator("select")
        month.select_option(f"{self.demo.today.month:02}")
        self.field("evento").select_option(self.demo.event_id)
        export = self.button("Exportar Excel (.xlsx)")
        expect(export).to_be_enabled()
        self.show(export)

    def admin_report_export(self):
        with self.page.expect_download() as pending:
            self.button("Exportar Excel (.xlsx)").click()
        if not zipfile.is_zipfile(pending.value.path()):
            raise RuntimeError("La exportación no produjo un archivo XLSX.")

    def admin_users(self):
        self.go("/coordinador/usuarios")
        self.fieldless_search("Buscar usuario", "Ana")

    def admin_user_form(self):
        self.button("+ Nuevo usuario").click()
        dialog = self.page.get_by_role("dialog")
        dialog.get_by_label("Nombre completo", exact=True).fill("Cuenta de demostración")
        dialog.get_by_label("Correo", exact=True).fill("cuenta.demo@example.com")


@dataclass
class SceneCapture:
    start: float
    end: float
    frames: int
    stills: list[tuple[Path, int]]


def record(browser, demo, scenes, lengths, folder):
    context_options = {"viewport": VIEWPORT, "locale": "es-MX", "reduced_motion": "reduce"}
    context = None
    with_native = True
    try:
        context = browser.new_context(
            **context_options, record_video_dir=folder / "firefox", record_video_size=VIEWPORT
        )
        opened = time.monotonic()
        page = context.new_page()
    except PlaywrightError as exc:
        if context:
            with suppress(PlaywrightError):
                context.close()
        print(f"  Grabación nativa no disponible. Se usarán cuadros de Firefox ({type(exc).__name__}).")
        context = browser.new_context(**context_options)
        opened = time.monotonic()
        page = context.new_page()
        with_native = False

    tour = Tour(page, demo)
    captures = []
    raw = page.video if with_native else None
    try:
        for index, (scene, frames) in enumerate(zip(scenes, lengths, strict=True), 1):
            print(f"  Escena {index}/{len(scenes)} · {scene['id']} ({seconds(frames):.1f} s)")
            actions = scene["pasos"]
            start = time.monotonic()
            previous_boundary = 0
            stills = []
            for step, action in enumerate(actions, 1):
                try:
                    getattr(tour, action)()
                except (PlaywrightError, AssertionError, RuntimeError) as exc:
                    alerts = " ".join(page.get_by_role("alert").all_inner_texts()).strip()
                    raise RuntimeError(f"Escena {scene['id']}, paso {action}: {exc}\n{alerts}") from exc
                # También se conservan cuadros reales para recuperarse si falla la grabación nativa.
                frame = folder / f"escena-{index:02}-{step:02}.png"
                page.screenshot(path=frame, animations="disabled")
                boundary = frames * step // len(actions)
                stills.append((frame, boundary - previous_boundary))
                previous_boundary = boundary
                if with_native:
                    pause = max(0.25, start + seconds(boundary) - time.monotonic())
                    page.wait_for_timeout(round(pause * 1000))
            captures.append(SceneCapture(start, time.monotonic(), frames, stills))
    finally:
        try:
            context.close()
        except PlaywrightError:
            raw = None
            print("  Firefox no pudo cerrar la grabación nativa. Se usarán los cuadros capturados.")

    if raw:
        try:
            return captures, Path(raw.path()), opened
        except PlaywrightError:
            print("  Firefox no entregó un archivo de grabación. Se usarán los cuadros capturados.")
    return captures, None, opened


def native_segments(captures, raw, opened, folder):
    raw_duration = float(media_info(raw)["format"]["duration"])
    origin = max(opened, captures[-1].end - raw_duration)
    clips = []
    for index, scene in enumerate(captures, 1):
        start = max(0, scene.start - origin)
        span = min(scene.end - scene.start, raw_duration - start)
        if span < 0.1:
            raise RuntimeError("La grabación de Firefox no cubre todas las escenas.")
        target = seconds(scene.frames)
        # Ajusta solo la duración de esta escena. La siguiente siempre empieza con su propia voz.
        filters = (
            f"setpts=(PTS-STARTPTS)*{target / span:.9f},fps={FPS}:start_time=0,"
            f"tpad=stop_mode=clone:stop_duration={target:.6f},trim=end_frame={scene.frames},setsar=1"
        )
        output = folder / f"video-{index:02}.mp4"
        ffmpeg("-ss", f"{start:.6f}", "-t", f"{span:.6f}", "-threads", 2, "-i", raw,
               "-vf", filters, "-frames:v", scene.frames, "-an", "-c:v", "libx264",
               "-threads", 2, "-preset", "ultrafast", "-crf", 16, "-pix_fmt", "yuv420p", output)
        clips.append(output)
    playlist = folder / "video.ffconcat"
    playlist.write_text("ffconcat version 1.0\n" + "".join(f"file '{clip.name}'\n" for clip in clips), encoding="utf-8")
    return playlist


def still_playlist(captures, folder):
    playlist = folder / "cuadros.ffconcat"
    lines = ["ffconcat version 1.0"]
    for scene in captures:
        for frame, frames in scene.stills:
            lines.extend([f"file '{frame.name}'", f"option framerate {FPS}", f"duration {seconds(frames):.9f}"])
    lines.extend([f"file '{captures[-1].stills[-1][0].name}'", f"option framerate {FPS}"])
    playlist.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return playlist


def mux(playlist, narration, length, output):
    ffmpeg("-f", "concat", "-safe", 0, "-i", playlist, "-i", narration,
           "-map", "0:v:0", "-map", "1:a:0", "-vf", f"fps={FPS},setsar=1,trim=end_frame={length}",
           "-t", f"{seconds(length):.9f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", 20,
           "-threads", 3, "-c:a", "aac", "-b:a", "128k", "-pix_fmt", "yuv420p",
           "-movflags", "+faststart", "-metadata:s:a:0", "language=spa", output)

    metadata = media_info(output)
    tracks = {stream["codec_type"]: stream for stream in metadata["streams"]}
    duration = float(metadata["format"]["duration"])
    if tracks.get("video", {}).get("codec_name") != "h264" or tracks.get("audio", {}).get("codec_name") != "aac":
        raise RuntimeError("El resultado no contiene las pistas H.264 y AAC esperadas.")
    if any(tracks["video"].get(key, expected) != expected for key, expected in VIEWPORT.items()):
        raise RuntimeError("El video no conserva el tamaño de la ventana de Firefox.")
    if abs(duration - seconds(length)) > 0.12:
        raise RuntimeError("El video no coincide con la duración de la narración.")
    if any(abs(float(track.get("duration", duration)) - seconds(length)) > 0.12 for track in tracks.values()):
        raise RuntimeError("Las pistas de audio y video tienen duraciones diferentes.")
    return duration


def render_tutorial(browser, demo, script):
    filename = script["archivo"]
    scenes = script["escenas"]
    print(f"\n{filename}")
    with TemporaryDirectory(dir=OUTPUT, prefix=".video-") as scratch:
        folder = Path(scratch)
        narration, lengths = narrate(scenes, folder)
        captures, raw, opened = record(browser, demo, scenes, lengths, folder)
        final = folder / filename
        if raw:
            try:
                print("  Ensamblando la grabación nativa de Firefox…")
                playlist = native_segments(captures, raw, opened, folder)
                duration = mux(playlist, narration, sum(lengths), final)
                final.replace(OUTPUT / filename)
                return duration
            except (OSError, subprocess.SubprocessError, RuntimeError, ValueError) as exc:
                print(f"  Se recuperará el video con cuadros de Firefox: {exc}")
        duration = mux(still_playlist(captures, folder), narration, sum(lengths), final)
        final.replace(OUTPUT / filename)
        return duration


def load_scripts():
    scripts = []
    for path in sorted((HERE / "guiones").glob("*.json")):
        script = json.loads(path.read_text(encoding="utf-8"))
        if script["archivo"] != path.with_suffix(".mp4").name or not script["escenas"]:
            raise RuntimeError(f"Guion incompleto: {path.name}.")
        for scene in script["escenas"]:
            if not scene["narracion"].strip() or not scene["pasos"]:
                raise RuntimeError(f"Escena vacía en {path.name}.")
            for step in scene["pasos"]:
                if step.startswith("_") or not callable(getattr(Tour, step, None)):
                    raise RuntimeError(f"Paso desconocido en {path.name}: {step}.")
        scripts.append(script)
    if len(scripts) != 5:
        raise RuntimeError("Se necesitan los cinco guiones de video.")
    return scripts


def main():
    scripts = load_scripts()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    results = []
    with TemporaryDirectory(prefix="enlaces-video-demo-") as scratch, sync_playwright() as p:
        client = p.request.new_context(timeout=15_000)
        try:
            demo = Demo(client, Path(scratch))
            with p.firefox.launch(headless=True) as browser:
                for script in scripts:
                    results.append((script["archivo"], render_tutorial(browser, demo, script)))
        finally:
            client.dispose()

    print("\nVideos generados en manual_videos/")
    for filename, duration in results:
        minutes, seconds = divmod(round(duration), 60)
        print(f"  {minutes:02}:{seconds:02}  {filename}")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, PlaywrightError, subprocess.SubprocessError) as error:
        raise SystemExit(f"Error: {error}") from None
