# Documentos y anexos

## Documentos de proyectos

En el detalle de un proyecto, **Documentos del proyecto** permite subir PDF,
DOC y DOCX de hasta 5 MB. El propietario, sus integrantes y coordinación pueden
consultar los documentos del proyecto; otras cuentas no tienen acceso.

Cada carga queda **Pendiente**. Coordinación puede aprobarla o solicitar
correcciones, que requieren observaciones. Al enviar una corrección se crea una
nueva versión y la anterior conserva su estado e historial.

## Anexos de registro

Los anexos del formato de registro admiten PDF, PNG y JPG, hasta 2 MB cada uno
y 20 MB en conjunto. El acceso está limitado al solicitante y coordinación.
Otros integrantes del proyecto no reciben los datos personales ni los anexos.

## Almacenamiento y operación

Los archivos subidos se almacenan en PostgreSQL y se descargan desde la API
con autorización. No se requieren credenciales de almacenamiento externo.
Los metadatos demo sin contenido no tienen archivo descargable.

En una instalación existente, las migraciones de esquema se aplican con:

```powershell
docker compose exec -T backend alembic upgrade head
```

El esquema de documentos se conserva; no se necesita una migración para cambiar
la configuración de almacenamiento.

## Verificación

```powershell
docker compose exec -T backend python -m unittest discover -s tests -v
docker compose exec -T frontend npm run build
docker compose exec -T frontend npm run check:interfaces
```
