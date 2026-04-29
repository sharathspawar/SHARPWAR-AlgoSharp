from pydantic_settings import BaseSettings
import os

class Settings(BaseSettings):
    PROJECT_NAME: str = "APEX TRADING TERMINAL"
    API_V1_STR: str = "/api/v1"
    SECRET_KEY: str = os.getenv("SECRET_KEY", "development_secret_key_change_in_prod")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 11520 # 8 days
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL", 
        "postgresql+asyncpg://apex_user:apex_password@localhost:5432/apex_db"
    )
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    KAFKA_BOOTSTRAP_SERVERS: str = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")

    # Zerodha / Kite Connect
    KITE_API_KEY: Optional[str] = os.getenv("KITE_API_KEY")
    KITE_API_SECRET: Optional[str] = os.getenv("KITE_API_SECRET")

    class Config:
        case_sensitive = True

settings = Settings()
