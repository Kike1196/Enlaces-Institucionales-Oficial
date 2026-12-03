# Enlaces Institucionales ITS

Portal institucional para los procesos de Incubadora de Empresas, InnovaTec,
Vinculación y Eventos del Instituto Tecnológico de Saltillo.

## Tecnología

- **Frontend:** React y Vite.
- **Backend:** FastAPI, SQLAlchemy y Alembic.
- **Base de datos y documentos:** PostgreSQL.
- **Producción:** aplicación y API servidas desde el mismo origen; el despliegue
  actual está conectado a Render y usa PostgreSQL/Neon.

Los archivos subidos se guardan en la base de datos; no se requiere un servicio
externo de almacenamiento de objetos.

## Estructura

```text
backend/
  app/                 API, autenticación, modelos y módulos
  alembic/             migraciones
  tests/               pruebas de backend
frontend/
  src/                 interfaz y módulos del portal
  public/              marca, fuentes y páginas públicas
  scripts/             comprobaciones de interfaz y smoke tests
docs/                  guías operativas vigentes
scripts/               verificación local del portal
```

Consulta [la guía de uso local](docs/uso-local.md), [datos demo](docs/datos-demo.md),
[administración](docs/GUIA_ADMINISTRACION_ENLACES.md), [boletín](docs/boletin.md)
y [módulos de Incubadora](docs/modulos-incubadora.md).

## Desarrollo local

Requisitos: Docker Desktop con Compose, o Python 3.11+, Node.js y PostgreSQL.

Con Docker, desde la raíz:

```powershell
docker compose up -d --build
docker compose exec backend python -m app.seed_demo --apply
```

- Portal: http://localhost:5173
- API: http://localhost:8000
- PostgreSQL: `127.0.0.1:5433`

La guía local incluye cuentas demo, recorridos funcionales, conexión a
PostgreSQL y comandos de pruebas.

## Configuración

El backend lee variables de entorno; usa [backend/.env.example](backend/.env.example)
como referencia. En producción, `DATABASE_URL` debe apuntar a PostgreSQL y
`JWT_SECRET` debe ser un secreto aleatorio. Nunca guardes credenciales en Git
ni en variables `VITE_*`, que quedan expuestas en el navegador.

Para ejecutar el frontend y el backend por separado, configura
`VITE_API_URL=http://localhost:8000` en `frontend/.env`. El servicio de
producción sirve la API bajo `/api`.

## Verificación

```powershell
npm test --prefix frontend
npm run build --prefix frontend
docker compose exec -T backend python -m unittest discover -s tests -v
```

Las pruebas HTTP de backend requieren Docker y crean su propia base temporal.
El script `scripts/verify-design-local.ps1` verifica el flujo integrado local
con Docker y Chrome.

## Licencias y marca

El proyecto académico se desarrolla para el Tecnológico Nacional de México,
campus Saltillo. Revisa las notas de atribución incluidas con los assets en
`frontend/public/brand/README.md` y las licencias de fuentes en
`frontend/public/fonts/`.
