import hmac
import secrets
import smtplib
import ssl
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

from fastapi import HTTPException

from app.config import settings
from app.models.usuario import CodigoCuenta

EXPIRATION = timedelta(minutes=10)
RESEND_INTERVAL = timedelta(minutes=1)


def require_mail():
    if not settings.smtp_host or not settings.smtp_from:
        raise HTTPException(503, "El envío de correo todavía no está disponible.")


def send_code(recipient, purpose, code):
    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = recipient
    message["Subject"] = (
        "Código de inicio de sesión" if purpose == "login" else "Recuperación de contraseña"
    )
    message.set_content(
        f"Tu código de Enlaces Institucionales ITS es {code}. "
        "Vence en 10 minutos y solo se puede usar una vez. "
        "Si no lo solicitaste, puedes ignorar este correo."
    )
    context = ssl.create_default_context()
    try:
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
    except (OSError, smtplib.SMTPException, ValueError):
        raise HTTPException(503, "El servicio de correo no está disponible. Inténtalo más tarde.") from None


def code_digest(user, purpose, issued_at, code):
    value = f"{user.id}:{user.auth_version}:{purpose}:{int(issued_at.timestamp())}:{code}"
    return hmac.digest(settings.jwt_secret.encode(), value.encode(), "sha256").hex()


def issue_code(db, user, purpose):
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
    send_code(user.correo.strip(), purpose, code)
    db.commit()


def consume_code(db, user, purpose, code):
    challenge = db.get(CodigoCuenta, (user.id, purpose)) if user else None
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
