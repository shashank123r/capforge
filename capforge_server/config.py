"""Server configuration.

Uses ``pydantic-settings`` for environment variable and .env file support.
"""

from __future__ import annotations

from pydantic_settings import BaseSettings


class ServerConfig(BaseSettings):
    """Configuration for the CapForge Policy Server.

    Loaded from environment variables or a ``.env`` file.
    All parameters have sensible defaults for development.

    Attributes
    ----------
    database_url:
        SQLAlchemy database URL. Defaults to SQLite.
        For PostgreSQL: ``postgresql://user:pass@host/db``
    bearer_token:
        Bearer token for API authentication.
        If not set, authentication is disabled.
    api_key_header:
        Header name for API key authentication (optional).
    sign_key_path:
        Path to a PEM private key for signing ACMs.
        If not set, a key is generated on startup.
    key_rotation_interval_days:
        How often to rotate signing keys in days. 0 = no automatic rotation.
    host:
        Server host.
    port:
        Server port.
    log_level:
        Logging level.
    cors_origins:
        Comma-separated list of allowed CORS origins.
    """

    # Database
    database_url: str = "sqlite:///capforge_policy.db"

    # Auth
    bearer_token: str = ""
    api_key_header: str = "X-API-Key"

    # Signing
    sign_key_path: str = ""
    key_rotation_interval_days: int = 0

    # Server
    host: str = "0.0.0.0"
    port: int = 8000
    log_level: str = "info"

    # CORS
    cors_origins: str = "*"

    model_config = {"env_prefix": "CAPFORGE_"}
