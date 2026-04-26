from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "Warehouse Simulation API"
    APP_ENV: str = "development"
    DEBUG: bool = True

    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "postgres"
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "warehouse_sim"

    DATABASE_URL: str = (
        "postgresql+psycopg2://postgres:postgres@localhost:5432/warehouse_sim"
    )

    UPLOAD_DIR: str = "uploads"
    # Automatic duplicate edge cleanup
    AUTO_CLEAN_DUPLICATES: bool = False
    # Interval in seconds for automatic duplicate cleanup when enabled
    DUPLICATE_CLEAN_INTERVAL_SECONDS: int = 3600

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
    )


settings = Settings()