#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

videos_project="enlaces-institucionales-videos"
services_ready() {
  curl --noproxy '*' --fail --silent --max-time 4 http://localhost:5173/ >/dev/null &&
    curl --noproxy '*' --fail --silent --max-time 4 http://localhost:8000/health >/dev/null
}

if ! services_ready; then
  export COMPOSE_PROJECT_NAME="${COMPOSE_PROJECT_NAME:-$videos_project}"
  printf '%s\n' 'Iniciando el portal local para los videos…'
  docker compose up -d --build
  deadline=$((SECONDS + 180))
  until services_ready; do
    if (( SECONDS >= deadline )); then
      printf '%s\n' 'El portal o la API no respondió después de 180 segundos.' >&2
      docker compose ps >&2
      docker compose logs --tail=25 backend frontend >&2
      exit 1
    fi
    sleep 2
  done
elif [[ -z "${COMPOSE_PROJECT_NAME:-}" ]]; then
  for project in "$videos_project" enlaces-institucionales-manual; do
    if [[ -n "$(docker compose -p "$project" ps --status running -q backend 2>/dev/null)" ]]; then
      export COMPOSE_PROJECT_NAME="$project"
      break
    fi
  done
fi

printf '%s\n' 'Cargando los datos demo del portal…'
if ! docker compose exec -T backend python -m app.seed_demo --apply; then
  printf '%s\n' 'No se pudo ejecutar el seed con Docker Compose. Se verificarán las cuentas demo existentes.' >&2
fi

manual_cache="${XDG_CACHE_HOME:-$HOME/.cache}/enlaces-institucionales/manual"
manual_venv="$manual_cache/venv"
export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$manual_cache/browsers}"
export PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
if [[ ! -x "$manual_venv/bin/python3" ]]; then
  python3 -m venv "$manual_venv"
fi
export PATH="$manual_venv/bin:$PATH"

if ! python3 -c 'from playwright.sync_api import sync_playwright; import edge_tts, gtts, reportlab' 2>/dev/null; then
  python3 -m pip install playwright edge-tts gTTS reportlab
fi

if ! python3 - <<'PY'
from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    raise SystemExit(not Path(p.firefox.executable_path).is_file())
PY
then
  python3 -m playwright install firefox
fi

encoders=""
if command -v ffmpeg >/dev/null; then
  encoders="$(ffmpeg -hide_banner -encoders 2>/dev/null)"
fi
if [[ "$encoders" == *" libx264 "* && "$encoders" == *" aac "* ]]; then
  export VIDEO_FFMPEG="$(command -v ffmpeg)"
else
  printf '%s\n' 'Buscando una versión de FFmpeg con codificación H.264 y AAC…'
  if ! python3 -c 'import imageio_ffmpeg' 2>/dev/null; then
    python3 -m pip install imageio-ffmpeg
  fi
  bundled_ffmpeg="$(python3 -c 'import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())')"
  encoders="$("$bundled_ffmpeg" -hide_banner -encoders 2>/dev/null)"
  if [[ "$encoders" != *" libx264 "* || "$encoders" != *" aac "* ]]; then
    printf '%s\n' 'FFmpeg debe disponer de los codificadores libx264 y AAC.' >&2
    exit 1
  fi
  export VIDEO_FFMPEG="$bundled_ffmpeg"
fi

python3 scripts/videos/generar_videos_narrados.py
