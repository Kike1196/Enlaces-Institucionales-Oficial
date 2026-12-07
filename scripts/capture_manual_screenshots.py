"""Captura con Firefox las pantallas de MANUAL_DE_USUARIO.md."""

import argparse
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit
from uuid import NAMESPACE_URL, uuid5

from playwright.sync_api import Error, Page, TimeoutError, sync_playwright


BASE_URL = "http://localhost:5173"
API_URL = "http://localhost:8000"
OUTPUT_DIR = Path(__file__).resolve().parents[1] / "manual_screenshots"
VIEWPORT = {"width": 1366, "height": 850}
DEMO_PASSWORD = "DemoTec2026!"
DEMO_ADMIN = "admin.demo@example.com"
DEMO_STUDENT = "ana.demo@example.com"
TIMEOUT = 15_000

PUBLIC_SCREENS = (
    ("/", "01_inicio_publico.png"),
    ("/login", "02_login.png"),
    ("/registro", "03_registro.png"),
    ("/eventos", "04_eventos_publicos.png"),
    ("/incubadora", "05_incubadora_publica.png"),
    ("/innovatec", "06_innovatec_publico.png"),
)

DEMO_SESSIONS = (
    (
        DEMO_STUDENT,
        "/emprendedor/inicio",
        (
            ("/emprendedor/inicio", "07_emprendedor_inicio.png"),
            ("/emprendedor/proyectos", "08_emprendedor_proyectos.png"),
            ("/emprendedor/proyectos/nuevo", "09_emprendedor_nuevo_proyecto.png"),
            ("/emprendedor/tutorias/agendar", "10_emprendedor_tutorias.png"),
            ("/emprendedor/inscripciones", "11_emprendedor_inscripciones.png"),
            ("/innovatecnm/inicio", "12_innovatecnm_portal.png"),
        ),
    ),
    (
        "externo.demo@example.com",
        "/externo/inicio",
        (("/externo/solicitud", "13_externo_solicitud.png"),),
    ),
    (
        DEMO_ADMIN,
        "/coordinador/inicio",
        (
            ("/coordinador/inicio", "14_admin_inicio.png"),
            ("/coordinador/eventos", "15_admin_eventos.png"),
            ("/coordinador/seguimiento", "16_admin_seguimiento.png"),
            ("/coordinador/solicitudes", "17_admin_solicitudes.png"),
            ("/coordinador/reportes/estadisticas", "18_admin_reportes.png"),
            ("/coordinador/innovatec/equipos", "19_admin_innovatec.png"),
            ("/coordinador/usuarios", "20_admin_usuarios.png"),
        ),
    ),
)


def open_page(page: Page, path: str) -> None:
    response = page.goto(f"{BASE_URL}{path}", wait_until="domcontentloaded")
    if response is None or not (response.ok or response.status == 304):
        status = response.status if response else "sin respuesta"
        raise RuntimeError(f"{path}: respuesta HTTP {status}")


def login(page: Page, email: str, home_path: str) -> None:
    open_page(page, "/login")
    page.get_by_label("Correo institucional", exact=True).fill(email)
    page.get_by_label("Contraseña", exact=True).fill(DEMO_PASSWORD)
    page.get_by_role("button", name="Iniciar sesión", exact=True).click()
    try:
        page.wait_for_url(f"{BASE_URL}{home_path}", timeout=TIMEOUT)
        page.locator("#contenido.portal-main").wait_for(state="visible")
    except TimeoutError as exc:
        alerts = " ".join(page.get_by_role("alert").all_inner_texts()).strip()
        detail = alerts or f"no se abrió {home_path}"
        raise RuntimeError(f"No se pudo iniciar sesión como {email}: {detail}") from exc


def demo_id(key: str) -> str:
    return str(uuid5(NAMESPACE_URL, f"incubadora-local-demo/{key}"))


def session_headers(page: Page) -> dict[str, str]:
    token = page.evaluate("localStorage.getItem('access_token')")
    return {"Authorization": f"Bearer {token}"}


def prepare_demo(page: Page) -> bool:
    """Completa la configuración para las capturas en una base del seed local."""
    login(page, DEMO_ADMIN, "/coordinador/inicio")
    headers = session_headers(page)
    state = page.request.get(f"{API_URL}/portal/state", headers=headers, fail_on_status_code=True).json()
    aliases = ("admin", "ana", "luis", "maria", "pedro", "sofia", "externo")
    demo_people = {(demo_id(f"usuario/{alias}"), f"{alias}.demo@example.com") for alias in aliases}
    people = {(person["id"], person["correo"]) for person in state["data"]["users"]}
    if people != demo_people or state["paymentsMode"] != "prueba":
        print("Se usarán las cuentas y la configuración actuales para las capturas.")
        return False

    user = state["user"]
    if user["departamento"] != "institucional":
        profiles_url = f"{API_URL}/portal/gobierno/perfiles"
        profiles = page.request.get(profiles_url, headers=headers, fail_on_status_code=True).json()
        admin_profile = next(person for person in profiles if person["id"] == user["id"])
        page.request.put(
            f"{profiles_url}/{user['id']}",
            headers=headers,
            data={
                "version": admin_profile["version_perfil"],
                "perfil": "administrador",
                "departamento": "institucional",
                "motivo": "Acceso a ambos departamentos para las capturas del manual local.",
            },
            fail_on_status_code=True,
        )
        print("Perfil demo habilitado para Incubadora e InnovaTec.")
        login(page, DEMO_ADMIN, "/coordinador/inicio")
        headers = session_headers(page)

    config_url = f"{API_URL}/portal/incubadora/configuracion"
    config = page.request.get(config_url, headers=headers, fail_on_status_code=True).json()
    if config["version"] == 0:
        page.request.put(
            config_url,
            headers=headers,
            data={
                "version": 0,
                "dias_inactividad": None,
                "aviso_privacidad": "Aviso ficticio para la demostración local. Utiliza solamente datos de prueba.",
                "aviso_aprobado": True,
            },
            fail_on_status_code=True,
        )
        print("Aviso de privacidad de prueba preparado para mostrar el formulario de alta.")
    return True


def register_demo_event(page: Page) -> None:
    """Da a Mis inscripciones y al reporte una fila de ejemplo del seed."""
    headers = session_headers(page)
    data = page.request.get(f"{API_URL}/portal/state", headers=headers, fail_on_status_code=True).json()["data"]
    event_id = demo_id("evento/0")
    event = next((row for row in data["events"] if row["id"] == event_id), None)
    if not event or event["estatus"] != "Activo" or event["precio"] != 0 or event["fecha"] <= date.today().isoformat():
        return
    if any(row["event"] == event_id for row in data["registrations"]):
        return
    page.request.post(
        f"{API_URL}/portal/events/{event_id}/register",
        headers=headers,
        data={"datos_reporte": {"carrera": "Ingeniería en Sistemas", "genero": "Femenino", "numero_control": "DEMO001"}},
        fail_on_status_code=True,
    )
    print("Inscripción demo registrada para las capturas de inscripciones y reportes.")


def capture(page: Page, path: str, filename: str) -> bool:
    open_page(page, path)
    page.get_by_role("heading", level=1).first.wait_for(state="visible")
    # Las peticiones secundarias no deben bloquear toda la serie.
    try:
        page.wait_for_load_state("networkidle", timeout=4_000)
    except TimeoutError:
        pass
    try:
        page.wait_for_function(
            "() => !document.querySelector('.loading-skeleton, [data-route-loading=true]')",
            timeout=5_000,
        )
    except TimeoutError:
        print(f"Aviso: {path} aún muestra contenido en carga.")

    actual_path = urlsplit(page.url).path
    if actual_path != path:
        raise RuntimeError(f"{path} redirigió a {actual_path}")

    blocked = page.get_by_role("heading", name="Acceso restringido", exact=True).is_visible()
    failed = page.get_by_role("heading", name="No se pudo cargar esta pantalla", exact=True).is_visible()
    if blocked:
        print(f"Aviso: {path} muestra Acceso restringido. Revisa el rol o departamento de la cuenta.")
        return False
    if failed:
        print(f"Aviso: {path} muestra un error al cargar la pantalla.")
        return False

    if path == "/coordinador/reportes/estadisticas":
        excel = page.get_by_role("button", name="Exportar Excel (.xlsx)", exact=True)
        if excel.is_visible():
            # Encuadra los filtros, el botón de exportación y el inicio de las gráficas.
            excel.evaluate("(button) => button.scrollIntoView({block: 'center', behavior: 'instant'})")

    page.screenshot(path=OUTPUT_DIR / filename, animations="disabled")
    print(f"{path} → manual_screenshots/{filename}")
    return True


def capture_screens(page: Page, screens: tuple[tuple[str, str], ...]) -> int:
    failures = 0
    for path, filename in screens:
        try:
            if not capture(page, path, filename):
                failures += 1
        except (Error, RuntimeError) as exc:
            print(f"No se pudo capturar {path}: {exc}")
            failures += 1
    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--preparar-demo",
        action="store_true",
        help="Configura las pantallas que necesitan datos de ejemplo en la base del seed local.",
    )
    args = parser.parse_args()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.firefox.launch(headless=True)
        try:
            demo_ready = False
            if args.preparar_demo:
                with browser.new_context(viewport=VIEWPORT, locale="es-MX") as context:
                    page = context.new_page()
                    page.set_default_timeout(TIMEOUT)
                    try:
                        demo_ready = prepare_demo(page)
                    except (Error, RuntimeError) as exc:
                        print(f"Aviso: no se pudo completar la configuración demo: {exc}")

            with browser.new_context(viewport=VIEWPORT, locale="es-MX") as context:
                page = context.new_page()
                page.set_default_timeout(TIMEOUT)
                failures = capture_screens(page, PUBLIC_SCREENS)

            for email, home_path, screens in DEMO_SESSIONS:
                with browser.new_context(viewport=VIEWPORT, locale="es-MX") as context:
                    page = context.new_page()
                    page.set_default_timeout(TIMEOUT)
                    try:
                        login(page, email, home_path)
                    except (Error, RuntimeError) as exc:
                        print(exc)
                        failures += len(screens)
                        continue
                    if demo_ready and email == DEMO_STUDENT:
                        try:
                            register_demo_event(page)
                        except Error as exc:
                            print(f"Aviso: no se pudo crear la inscripción demo: {exc}")
                    failures += capture_screens(page, screens)
        finally:
            browser.close()

    if failures:
        print(f"Capturas pendientes o con pantalla de error: {failures}.")
        return 1
    print("Todas las capturas se guardaron en manual_screenshots/.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
