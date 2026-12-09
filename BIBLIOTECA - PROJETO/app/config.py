import os
from urllib.parse import quote_plus
from dotenv import load_dotenv

load_dotenv()

APP_ENV = os.getenv("APP_ENV", "development").strip().lower()
IS_PRODUCTION = APP_ENV == "production"

SECRET_KEY = os.getenv("SECRET_KEY")
if IS_PRODUCTION and not SECRET_KEY:
    raise RuntimeError("Defina SECRET_KEY nas variáveis de ambiente antes de iniciar em produção.")


def _database_uri():
    # Plataformas de hospedagem costumam fornecer a conexão completa nesta variável.
    database_url = os.getenv("DATABASE_URL", "").strip()
    if database_url:
        # Compatibilidade com URLs MySQL que não especificam o driver PyMySQL.
        if database_url.startswith("mysql://"):
            database_url = database_url.replace("mysql://", "mysql+pymysql://", 1)
        return database_url

    # Configuração local usada com MySQL/XAMPP.
    user = quote_plus(os.getenv("DB_USER", "root"))
    password = quote_plus(os.getenv("DB_PASSWORD", ""))
    host = os.getenv("DB_HOST", "localhost")
    name = os.getenv("DB_NAME", "biblioteca")
    return f"mysql+pymysql://{user}:{password}@{host}/{name}?charset=utf8mb4"


class Config:
    SECRET_KEY = SECRET_KEY or "chave-apenas-para-desenvolvimento-biblioteca-ifpi"
    DEBUG = os.getenv("DEBUG", "false").strip().lower() in {"1", "true", "yes", "on"}
    SQLALCHEMY_DATABASE_URI = _database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = IS_PRODUCTION

    GOOGLE_BOOKS_API_KEY = os.getenv("GOOGLE_BOOKS_API_KEY", "").strip()
    CADASTRO_FUNCIONARIO_CODIGO = os.getenv("CADASTRO_FUNCIONARIO_CODIGO", "").strip()
    PRAZO_EMPRESTIMO_DIAS = max(1, int(os.getenv("PRAZO_EMPRESTIMO_DIAS", "14")))
    UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER", "").strip() or None
