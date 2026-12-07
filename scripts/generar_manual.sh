#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

manual_project="enlaces-institucionales-manual"

services_ready() {
  curl --noproxy '*' --fail --silent --max-time 4 http://localhost:5173/ >/dev/null &&
    curl --noproxy '*' --fail --silent --max-time 4 http://localhost:8000/health >/dev/null
}

if ! services_ready; then
  export COMPOSE_PROJECT_NAME="${COMPOSE_PROJECT_NAME:-$manual_project}"
  printf '%s\n' 'Iniciando el portal local con Docker Compose…'
  docker compose up -d --build

  deadline=$((SECONDS + 180))
  until services_ready; do
    if (( SECONDS >= deadline )); then
      printf '%s\n' 'El portal o la API no respondió después de 180 segundos.' >&2
      docker compose ps >&2
      docker compose logs --tail=30 backend frontend >&2
      exit 1
    fi
    sleep 2
  done
elif [[ -z "${COMPOSE_PROJECT_NAME:-}" ]] &&
  [[ -n "$(docker compose -p "$manual_project" ps --status running -q backend 2>/dev/null)" ]]; then
  export COMPOSE_PROJECT_NAME="$manual_project"
fi

printf '%s\n' 'Cargando las cuentas y los registros de demostración…'
if ! docker compose exec -T backend python -m app.seed_demo --apply; then
  printf '%s\n' 'La carga demo devolvió un error. Se intentará iniciar sesión con las cuentas disponibles.' >&2
fi

manual_cache="${XDG_CACHE_HOME:-$HOME/.cache}/enlaces-institucionales/manual"
export PLAYWRIGHT_BROWSERS_PATH="$manual_cache/browsers"
export PYTHONUNBUFFERED=1
export PYTHONDONTWRITEBYTECODE=1

if ! python3 -c 'from playwright.sync_api import sync_playwright; import markdown, weasyprint' 2>/dev/null; then
  manual_venv="$manual_cache/venv"
  if [[ ! -x "$manual_venv/bin/python3" ]]; then
    python3 -m venv "$manual_venv"
  fi
  export PATH="$manual_venv/bin:$PATH"
  if ! python3 -c 'from playwright.sync_api import sync_playwright; import markdown, weasyprint' 2>/dev/null; then
    printf '%s\n' 'Instalando Playwright, Markdown y WeasyPrint…'
    python3 -m pip install playwright Markdown WeasyPrint
  fi
fi

if ! python3 - <<'PY'
from pathlib import Path

from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    raise SystemExit(not Path(p.firefox.executable_path).is_file())
PY
then
  printf '%s\n' 'Instalando Firefox para Playwright…'
  python3 -m playwright install firefox
fi

printf '%s\n' 'Capturando las pantallas con Firefox…'
python3 scripts/capture_manual_screenshots.py --preparar-demo

printf '%s\n' 'Convirtiendo el manual a PDF…'
python3 - <<'PY'
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from markdown import markdown
from PIL import Image
from weasyprint import CSS, HTML

from scripts.capture_manual_screenshots import DEMO_SESSIONS, PUBLIC_SCREENS


root = Path.cwd()
source = root / "MANUAL_DE_USUARIO.md"
output = source.with_suffix(".pdf")
body = markdown(source.read_text(encoding="utf-8"), extensions=["tables", "sane_lists"])
linked_images = re.findall(r'<img\b[^>]*\bsrc="(\./manual_screenshots/[^"]+)"', body)
screens = PUBLIC_SCREENS + tuple(screen for _, _, group in DEMO_SESSIONS for screen in group)
expected_images = {f"./manual_screenshots/{filename}" for _, filename in screens}
if set(linked_images) != expected_images or len(linked_images) != len(screens):
    raise SystemExit("Las referencias de imagen del manual no coinciden con las capturas del script.")

for filename in linked_images:
    with Image.open(root / filename) as image:
        image.verify()

html = f"""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <title>Manual de usuario de Enlaces Institucionales ITS</title>
</head>
<body>{body}</body>
</html>
"""

style = CSS(string="""
  @page {
    size: A4;
    margin: 16mm 17mm 16mm;
    @bottom-left {
      content: "Enlaces Institucionales ITS";
      color: #51545b;
      font: 8pt sans-serif;
    }
    @bottom-right {
      content: counter(page) " / " counter(pages);
      color: #51545b;
      font: 8pt sans-serif;
    }
  }
  body {
    font: 10.5pt/1.45 sans-serif;
    color: #24262b;
  }
  h1, h2, h3 {
    color: #57263a;
    break-after: avoid;
    line-height: 1.18;
  }
  h1 { font-size: 24pt; margin: 0 0 5mm; }
  h2 {
    font-size: 16pt;
    margin: 6mm 0 2.5mm;
    padding-bottom: 1.5mm;
    border-bottom: 0.6pt solid #d9cad0;
  }
  h3 { font-size: 12pt; margin: 4mm 0 2mm; }
  p, ul, ol { margin: 0 0 2.75mm; orphans: 2; widows: 2; }
  ul, ol { padding-left: 6mm; }
  li { margin-bottom: 1.2mm; }
  a { color: #57263a; }
  code { font-size: 9pt; }
  table {
    width: 100%;
    table-layout: fixed;
    border-collapse: collapse;
    margin: 2.5mm 0 4mm;
    break-inside: avoid;
    font-size: 9.5pt;
  }
  thead { display: table-header-group; }
  tr { break-inside: avoid; }
  th, td {
    padding: 1.7mm 2mm;
    border: 0.5pt solid #c9c5c8;
    text-align: left;
    vertical-align: top;
    overflow-wrap: break-word;
  }
  th { background: #57263a; color: white; }
  th:first-child { width: 33%; }
  tbody tr:nth-child(even) { background: #f5f2f4; }
  body > h2:last-of-type { break-before: page; }
  body > table:last-child { font-size: 9.25pt; line-height: 1.32; }
  body > table:last-child :is(th, td) { padding: 1.1mm 1.8mm; }
  body > table:last-child th:first-child { width: 43%; }
  p:has(> img) {
    break-inside: avoid;
    margin: 2mm 0 4mm;
  }
  img {
    display: block;
    max-width: 100%;
    max-height: 148mm;
    height: auto;
    width: auto;
    margin: 0 auto;
    border: 0.5pt solid #d9cad0;
    break-inside: avoid;
  }
""")

document = HTML(string=html, base_url=str(root)).render(stylesheets=[style])
with TemporaryDirectory(prefix=".manual-", dir=root) as temp_dir:
    temporary_pdf = Path(temp_dir) / output.name
    document.write_pdf(temporary_pdf)
    temporary_pdf.replace(output)

print(f"PDF generado: {output} ({len(document.pages)} páginas, {len(linked_images)} capturas).")
PY
