import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, Column, String, DateTime, Enum, Integer, ForeignKey, Index, func, column, CheckConstraint, true
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database import Base


class RolUsuario(str, enum.Enum):
    admin = "admin"
    estudiante = "estudiante"
    externo = "externo"


class Usuario(Base):
    __tablename__ = "usuarios"
    __table_args__ = (Index("uq_usuarios_correo_normalizado", func.lower(func.btrim(column("correo"))), unique=True), CheckConstraint("length(btrim(nombre)) BETWEEN 1 AND 160", name="ck_usuario_nombre"), CheckConstraint("length(correo) BETWEEN 3 AND 254", name="ck_usuario_correo"))

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    nombre = Column(String, nullable=False)
    especialidad = Column(String, nullable=False, default="", server_default="")
    correo = Column(String, unique=True, nullable=False, index=True)
    password_hash = Column(String, nullable=False)
    auth_version = Column(Integer, nullable=False, default=0, server_default="0")
    activo = Column(Boolean, nullable=False, default=True, server_default=true())
    rol = Column(Enum(RolUsuario), nullable=False)
    creado_en = Column(DateTime, default=datetime.utcnow)

    # Relación con proyectos
    proyectos = relationship("Proyecto", back_populates="propietario", cascade="all, delete-orphan")


class CodigoCuenta(Base):
    __tablename__ = "codigos_cuenta"

    usuario_id = Column(UUID(as_uuid=True), ForeignKey("usuarios.id", ondelete="CASCADE"), primary_key=True)
    purpose = Column(String(12), primary_key=True)
    digest = Column(String(64), nullable=False)
    issued_at = Column(DateTime(timezone=True), nullable=False)
    attempts_left = Column(Integer, nullable=False)
    auth_version = Column(Integer, nullable=False)
