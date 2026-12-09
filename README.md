# Enlaces Institucionales ITS

Portal institucional del Instituto Tecnológico de Saltillo para gestionar los
procesos de Incubadora de Empresas, InnovaTec, Vinculación y Eventos.

**Aplicación:** https://incubadora-tec.onrender.com

## Funcionalidades

- Gestión de proyectos, registros de ingreso, avances y documentos.
- Ruta emprendedora y seguimiento de proyectos de incubación.
- Módulos de coordinación, asesoría e InnovaTec.
- Administración de eventos, inscripciones y comprobantes.
- Boletín institucional, noticias y galerías.
- Reportes y constancias de asistencia.

El portal distingue las funciones de coordinación, emprendedores y usuarios
externos. Los permisos se verifican en el backend. Los cobros reales requieren
integrar y configurar un proveedor de pagos; los pagos de prueba no realizan
cargos.

## Tecnologías

- **Frontend:** React y Vite.
- **Backend:** FastAPI, SQLAlchemy y Alembic.
- **Base de datos:** PostgreSQL, con Neon para producción.
- **Despliegue:** Render; la API y el sitio se sirven desde el mismo origen.
- **Archivos:** los documentos e imágenes se almacenan en PostgreSQL.

## Desarrollo local

Requisitos: Docker Desktop con Compose. También puedes ejecutar frontend,
backend y PostgreSQL por separado.

Desde la raíz del proyecto:

```powershell
docker compose up -d --build
docker compose exec backend python -m app.seed_demo --apply

Direcciones locales:

Portal: http://localhost:5173
API: http://localhost:8000
Salud del servicio: http://localhost:8000/health
PostgreSQL: 127.0.0.1:5433
La carga de datos demo es opcional. Consulta Datos demo
para ver los escenarios y cuentas disponibles.

Configuración
Usa backend/.env.example como referencia para las
variables del backend. Configura como mínimo DATABASE_URL y JWT_SECRET.
En producción, utiliza los valores de Neon y un secreto aleatorio, almacenados
en la configuración privada del servicio.

Para ejecutar el frontend y el backend por separado, configura
VITE_API_URL=http://localhost:8000 en frontend/.env. En producción, el
frontend utiliza /api.

Nunca guardes credenciales en el repositorio ni en variables VITE_*, porque
estas últimas pueden quedar expuestas en el navegador.

Pruebas y compilación
npm test --prefix frontend
npm run build --prefix frontend
docker compose exec -T backend python -m unittest discover -s tests -v

Las pruebas HTTP de backend requieren PostgreSQL. Consulta
Uso local para el recorrido de prueba y los comandos de
operación.

Despliegue
Render está conectado a la rama main y despliega los cambios publicados en
esa rama. Antes de liberar una versión, verifica que DATABASE_URL apunte a
la base correcta y que las migraciones de Alembic estén aplicadas.

Documentación
Uso local
Datos demo
Administración
Documentos y anexos
Boletín
Módulos de Incubadora
Organización por actores
Marca y licencias
Consulta las notas de atribución de la marca
Las pruebas HTTP de backend requieren PostgreSQL. Consulta
Uso local para el recorrido de prueba y los comandos de
operación.

Despliegue
Render está conectado a la rama main y despliega los cambios publicados en
esa rama. Antes de liberar una versión, verifica que DATABASE_URL apunte a
la base correcta y que las migraciones de Alembic estén aplicadas.

Documentación
Uso local
Datos demo
Administración
Documentos y anexos
Boletín
Módulos de Incubadora
Organización por actores
Marca y licencias
Consulta las notas de atribución de la marca
Las pruebas HTTP de backend requieren PostgreSQL. Consulta
Uso local para el recorrido de prueba y los comandos de
operación.

Despliegue
Render está conectado a la rama main y despliega los cambios publicados en
esa rama. Antes de liberar una versión, verifica que DATABASE_URL apunte a
la base correcta y que las migraciones de Alembic estén aplicadas.

Documentación
Uso local
Datos demo
Administración
Documentos y anexos
Boletín
Módulos de Incubadora
Organización por actores
Marca y licencias
Consulta las notas de atribución de la marca
Las pruebas HTTP de backend requieren PostgreSQL. Consulta
Uso local para el recorrido de prueba y los comandos de
operación.

Despliegue
Render está conectado a la rama main y despliega los cambios publicados en
esa rama. Antes de liberar una versión, verifica que DATABASE_URL apunte a
la base correcta y que las migraciones de Alembic estén aplicadas.

Documentación
Uso local
Datos demo
Administración
Documentos y anexos
Boletín
Módulos de Incubadora
Organización por actores
Marca y licencias
Consulta las notas de atribución de la marca
Las pruebas HTTP de backend requieren PostgreSQL. Consulta
Uso local para el recorrido de prueba y los comandos de
operación.

Despliegue
Render está conectado a la rama main y despliega los cambios publicados en
esa rama. Antes de liberar una versión, verifica que DATABASE_URL apunte a
la base correcta y que las migraciones de Alembic estén aplicadas.

Documentación
Uso local
Datos demo
Administración
Documentos y anexos
Boletín
Módulos de Incubadora
Organización por actores
Marca y licencias
Consulta las notas de atribución de la marca
Las pruebas HTTP de backend requieren PostgreSQL. Consulta
Uso local para el recorrido de prueba y los comandos de
operación.

Despliegue
Render está conectado a la rama main y despliega los cambios publicados en
esa rama. Antes de liberar una versión, verifica que DATABASE_URL apunte a
la base correcta y que las migraciones de Alembic estén aplicadas.

Documentación
Uso local
Datos demo
Administración
Documentos y anexos
Boletín
Módulos de Incubadora
Organización por actores
Marca y licencias
Consulta las notas de atribución de la marca
y las licencias de fuentes en frontend/public/fonts/.
```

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

### Recuperación de contraseña y verificación de acceso

La recuperación funciona con un código de Coordinación. En **Usuarios**,
Coordinación verifica la identidad y genera el código. La persona ingresa su
correo registrado y el código en **¿Olvidaste tu contraseña?**. El código vence
en diez minutos y admite cinco intentos. Restablecer la contraseña cierra las
sesiones previas.

Para la verificación opcional del inicio de sesión, configura un servicio de correo.

En Render puedes enviar por HTTPS con `SENDGRID_API_KEY` y
`SENDGRID_FROM` (remitente verificado en SendGrid). Configura ambas variables en
**Environment** y guarda la clave como secreto. Esta opción funciona en el plan
gratuito de Render, que bloquea los puertos SMTP habituales.

Para un servidor con salida SMTP, configura `SMTP_HOST`, `SMTP_FROM`, `SMTP_PORT`, `SMTP_USERNAME` y
`SMTP_PASSWORD` en el entorno del backend. Guarda las credenciales en el
gestor de secretos del despliegue. La conexión usa TLS implícito por defecto
(puerto 465). Si tu proveedor usa STARTTLS, configura
`SMTP_STARTTLS=true` y el puerto indicado por el proveedor.

Ejecuta `alembic upgrade head` y activa `EMAIL_LOGIN_REQUIRED=true` en el entorno
de pruebas para verificar la entrega de un código de inicio de sesión al correo
registrado antes de habilitar la opción en producción.

El portal enlaza el aviso integral publicado por TecNM desde
`/aviso-de-privacidad`. En **Catálogo → Privacidad e inactividad** se guarda
el texto aprobado para los formularios del campus, que comparten esa
configuración. Las convocatorias de InnovaTec guardan el aviso correspondiente
desde **Convocatoria y manual**.
