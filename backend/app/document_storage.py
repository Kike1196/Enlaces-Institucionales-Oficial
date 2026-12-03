"""Database-backed file storage; authorization is enforced by portal routes."""
from uuid import uuid4

from fastapi import HTTPException


def store_bytes(content):
    return {"bucket": "postgres-local", "key": str(uuid4()), "content": content}


def read_bytes(content):
    if content is None:
        raise HTTPException(404, "Este registro de ejemplo no tiene archivo adjunto.")
    return content
