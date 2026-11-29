from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_SECRET = "dev-secret-change-me"

DEMO_ADMIN = ("admin@example.com", "Admin@12345", "Goodwill Admin")
DEMO_STUDENT = ("student@example.com", "Student@12345", "Demo Student")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="GW_", env_file=".env", extra="ignore")

    env: Literal["dev", "production"] = "dev"
    # Production: postgresql+psycopg2://user:pass@host:5432/goodwill
    database_url: str = "sqlite:///./goodwill.db"
    jwt_secret: str = DEFAULT_SECRET
    jwt_days: int = 7
    frontend_dist: str = "../frontend/dist"
    cors_origins: str = "http://localhost:5173"

    # Demo admin and student accounts. Default: on in dev, off in production.
    seed_demo_accounts: bool | None = None

    # Sign-in throttling, per account
    max_failed_logins: int = 5
    lock_minutes: int = 15

    # scrypt cost exponent (n = 2**cost). Tests lower it for speed.
    password_cost: int = 14

    # Quiz marking scheme
    quiz_plus: float = 2.0
    quiz_minus: float = 0.5

    @property
    def demo_accounts(self) -> bool:
        return self.seed_demo_accounts if self.seed_demo_accounts is not None else self.env != "production"


settings = Settings()
