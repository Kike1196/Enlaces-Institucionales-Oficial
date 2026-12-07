from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """
    Configuración centralizada del backend. Todo lo que venga de variables
    de entorno se define aquí, en vez de leer os.environ regado por el código.
    """

    # Base de datos
    database_url: str

    # Auth
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    jwt_expiration_minutes: int = 30
    email_login_required: bool = False
    sendgrid_api_key: str = ""
    sendgrid_from: str = ""
    smtp_host: str = ""
    smtp_port: int = 465
    smtp_starttls: bool = False
    smtp_from: str = ""
    smtp_username: str = ""
    smtp_password: str = ""

    # Pagos
    stripe_secret_key: str = ""
    demo_payments_enabled: bool = False

    # CORS - dominios permitidos, separados por coma
    cors_origins: str = "http://localhost:5173"

    class Config:
        env_file = ".env"


settings = Settings()
