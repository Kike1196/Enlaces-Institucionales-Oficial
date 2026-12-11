import hmac
import json
import logging
import secrets
import smtplib
import ssl
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from fastapi import HTTPException

from app.config import settings
from app.models.usuario import CodigoCuenta

EXPIRATION = timedelta(minutes=10)
RESEND_INTERVAL = timedelta(minutes=1)
ASSISTED_RECOVERY = "assisted"
logger = logging.getLogger(__name__)


def require_mail():
    configured = (settings.sendgrid_api_key and settings.sendgrid_from) or (
        settings.smtp_host and settings.smtp_from
    )
    if not configured:
        raise HTTPException(503, "El envío de correo todavía no está disponible.")


def send_code(recipient, purpose, code):
    subject = "Código de inicio de sesión" if purpose == "login" else "Recuperación de contraseña"
    body = (
        f"Tu código de Enlaces Institucionales ITS es {code}. "
        "Vence en 10 minutos y solo se puede usar una vez. "
        "Si no lo solicitaste, puedes ignorar este correo."
    )
    try:
        if settings.sendgrid_api_key and settings.sendgrid_from:
            send_via_sendgrid(recipient, subject, body)
        else:
            send_via_smtp(recipient, subject, body)
    except HTTPError as error:
        with error:
            logger.warning("SendGrid rechazó el envío de un código (HTTP %s).", error.code)
        raise HTTPException(503, "El servicio de correo no está disponible. Inténtalo más tarde.") from None
    except (OSError, ValueError) as error:
        logger.warning("Falló el envío de un código (%s).", type(error).__name__)
        raise HTTPException(503, "El servicio de correo no está disponible. Inténtalo más tarde.") from None


def send_via_sendgrid(recipient, subject, body):
    request = Request(
        "https://api.sendgrid.com/v3/mail/send",
        data=json.dumps({
            "personalizations": [{"to": [{"email": recipient}]}],
            "from": {"email": settings.sendgrid_from},
            "subject": subject,
            "content": [{"type": "text/plain", "value": body}],
            "tracking_settings": {"open_tracking": {"enable": False}},
        }).encode(),
        headers={"Authorization": f"Bearer {settings.sendgrid_api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=8) as response:
        if response.status != 202:
            raise OSError("SendGrid no aceptó el mensaje")


def send_via_smtp(recipient, subject, body):
    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)
    context = ssl.create_default_context()
    if settings.smtp_starttls:
        client = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=8)
    else:
        client = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=8, context=context)
    with client:
        if settings.smtp_starttls:
            client.starttls(context=context)
        if settings.smtp_username:
            client.login(settings.smtp_username, settings.smtp_password)
        client.send_message(message)


def code_digest(user, purpose, issued_at, code):
    value = f"{user.id}:{user.auth_version}:{purpose}:{int(issued_at.timestamp())}:{code}"
    return hmac.digest(settings.jwt_secret.encode(), value.encode(), "sha256").hex()


def prepare_code(db, user, purpose):
    # Callers lock the user row to serialize all requests for this account.
    now = datetime.now(timezone.utc)
    challenge = db.get(CodigoCuenta, (user.id, purpose))
    if challenge and challenge.auth_version == user.auth_version and now - challenge.issued_at < RESEND_INTERVAL:
        return

    code = f"{secrets.randbelow(100_000_000):08d}"
    if challenge is None:
        challenge = CodigoCuenta(usuario_id=user.id, purpose=purpose)
        db.add(challenge)
    challenge.digest = code_digest(user, purpose, now, code)
    challenge.issued_at = now
    challenge.attempts_left = 5
    challenge.auth_version = user.auth_version
    return code


def issue_code(db, user, purpose):
    code = prepare_code(db, user, purpose)
    if code is None:
        return
    send_code(user.correo.strip(), purpose, code)
    db.commit()


def consume_code(db, user, purpose, code):
    challenge = db.get(CodigoCuenta, (user.id, purpose)) if user and user.activo else None
    if (
        challenge
        and challenge.auth_version == user.auth_version
        and challenge.attempts_left > 0
        and datetime.now(timezone.utc) - challenge.issued_at < EXPIRATION
    ):
        if hmac.compare_digest(challenge.digest, code_digest(user, purpose, challenge.issued_at, code)):
            challenge.attempts_left = 0
            return
        challenge.attempts_left -= 1
        db.commit()
    raise HTTPException(401, "El código no es válido o expiró.")
