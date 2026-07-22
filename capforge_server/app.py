"""FastAPI application factory for the CapForge Policy Server.

Usage::

    from capforge_server import create_app

    app = create_app(
        database_url="sqlite:///capforge_policy.db",
        bearer_token="my-secret-token",
    )
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from capforge_server.auth import AuthDependency
from capforge_server.config import ServerConfig
from capforge_server.routes import create_router
from capforge_server.signing import SigningManager
from capforge_server.storage import Database

logger = logging.getLogger("capforge_server")


def create_app(
    database_url: str | None = None,
    bearer_token: str | None = None,
    sign_key_path: str | None = None,
    cors_origins: str | None = None,
    log_level: str | None = None,
) -> FastAPI:
    """Create and configure a CapForge Policy Server instance.

    Parameters
    ----------
    database_url:
        SQLAlchemy database URL. Defaults to ``sqlite:///capforge_policy.db``.
    bearer_token:
        Bearer token for API authentication. If omitted, auth is not required.
    sign_key_path:
        Path to a PEM private key. If omitted, a key is generated.
    cors_origins:
        Comma-separated list of allowed CORS origins. Defaults to ``*``.
    log_level:
        Logging level. Defaults to ``info``.

    Returns
    -------
    FastAPI
        Configured FastAPI application.
    """
    config = ServerConfig()
    if database_url is not None:
        config.database_url = database_url
    if bearer_token is not None:
        config.bearer_token = bearer_token
    if sign_key_path is not None:
        config.sign_key_path = sign_key_path
    if cors_origins is not None:
        config.cors_origins = cors_origins
    if log_level is not None:
        config.log_level = log_level

    # Logging
    logging.basicConfig(
        level=getattr(logging, config.log_level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    # Database
    database = Database(config.database_url)

    # Signing manager
    signing_manager = SigningManager(key_path=config.sign_key_path)

    # Auth dependency
    auth = AuthDependency(bearer_token=config.bearer_token)

    # Lifespan handler (replaces deprecated on_event)
    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncGenerator[None, Any]:
        logger.info(
            "CapForge Policy Server starting \u2014 database=%s auth=%s",
            config.database_url,
            "enabled" if config.bearer_token else "disabled",
        )
        yield
        logger.info("CapForge Policy Server shutting down")

    # FastAPI app
    app = FastAPI(
        title="CapForge Policy Server",
        description="Centralized Agent Capability Manifest (ACM) management server "
        "with REST API, signing, key rotation, and audit logging.",
        version="0.4.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    # CORS middleware
    origins = [o.strip() for o in config.cors_origins.split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Routes
    router = create_router(database=database, signing_manager=signing_manager, auth=auth)
    app.include_router(router)

    @app.get("/")
    def root() -> dict[str, str]:
        return {
            "service": "CapForge Policy Server",
            "version": "0.4.0",
            "docs": "/docs",
            "health": "/health",
        }

    return app
