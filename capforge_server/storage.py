"""Database storage layer for the Policy Server."""

# mypy: disable-error-code="no-untyped-call,arg-type,attr-defined,misc"
# SQLAlchemy 2.0 type stubs (types-sqlalchemy v1.4) are outdated for
# SQLAlchemy 2.0 patterns. These are all false positives.

from __future__ import annotations

import json
import logging
from abc import ABC, abstractmethod
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    create_engine,
    event,
    func,
    select,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship

logger = logging.getLogger("capforge_server.storage")


# ── ORM Base ──────────────────────────────────────────────────────


class _Base(DeclarativeBase):
    pass


# ── ORM Models ────────────────────────────────────────────────────


class _ACMManifestORM(_Base):
    __tablename__ = "acm_manifests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    agent_spiffe_id: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    manifest_json: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    revoked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    signature: Mapped[str | None] = mapped_column(String(512), nullable=True)
    kid: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now(UTC)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now(UTC), onupdate=datetime.now(UTC)
    )

    __table_args__ = (UniqueConstraint("agent_spiffe_id", name="uq_agent_spiffe_id"),)

    versions: Mapped[list[_ACMManifestVersionORM]] = relationship(
        back_populates="manifest", cascade="all, delete-orphan"
    )


class _ACMManifestVersionORM(_Base):
    __tablename__ = "acm_manifest_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    manifest_id: Mapped[int] = mapped_column(ForeignKey("acm_manifests.id"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    manifest_json: Mapped[str] = mapped_column(Text, nullable=False)
    signature: Mapped[str | None] = mapped_column(String(512), nullable=True)
    kid: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now(UTC)
    )

    manifest: Mapped[_ACMManifestORM] = relationship(back_populates="versions")


class _SigningKeyORM(_Base):
    __tablename__ = "signing_keys"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kid: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    public_key_pem: Mapped[str] = mapped_column(Text, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now(UTC)
    )
    rotated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class _AuditLogORM(_Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    agent_spiffe_id: Mapped[str | None] = mapped_column(String(512), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    actor: Mapped[str | None] = mapped_column(String(256), nullable=True)
    details_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now(UTC)
    )


# ── SQLite Performance Tuning ─────────────────────────────────────


def _enable_sqlite_wal(conn: Any, _: Any) -> None:
    """Enable WAL mode and optimizations for SQLite.

    SQLAlchemy's ``connect`` event passes the raw DBAPI connection,
    so ``execute()`` takes a plain SQL string, not ``text()``.
    """
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA cache_size=-64000")  # 64 MB cache


# ── Repository Interfaces ─────────────────────────────────────────


class ACMRepository(ABC):
    """Abstract repository for ACM manifests."""

    @abstractmethod
    def create(self, agent_spiffe_id: str, manifest: dict[str, Any]) -> dict[str, Any]: ...

    @abstractmethod
    def get(self, agent_spiffe_id: str) -> dict[str, Any] | None: ...

    @abstractmethod
    def update(self, agent_spiffe_id: str, manifest: dict[str, Any]) -> dict[str, Any]: ...

    @abstractmethod
    def delete(self, agent_spiffe_id: str) -> bool: ...

    @abstractmethod
    def revoke(self, agent_spiffe_id: str) -> bool: ...

    @abstractmethod
    def list_all(
        self,
        skip: int = 0,
        limit: int = 100,
        include_revoked: bool = True,
    ) -> tuple[list[dict[str, Any]], int]: ...

    @abstractmethod
    def search(self, query: str) -> list[dict[str, Any]]: ...

    @abstractmethod
    def get_versions(self, agent_spiffe_id: str) -> list[dict[str, Any]]: ...


class SigningKeyRepository(ABC):
    """Abstract repository for signing keys."""

    @abstractmethod
    def store_key(self, kid: str, public_key_pem: str) -> None: ...

    @abstractmethod
    def get_active_key(self) -> dict[str, Any] | None: ...

    @abstractmethod
    def get_all_keys(self) -> list[dict[str, Any]]: ...

    @abstractmethod
    def deactivate_key(self, kid: str) -> None: ...


class AuditLogRepository(ABC):
    """Abstract repository for audit logs."""

    @abstractmethod
    def log(
        self,
        action: str,
        agent_spiffe_id: str | None = None,
        actor: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None: ...

    @abstractmethod
    def get_recent(
        self,
        skip: int = 0,
        limit: int = 100,
    ) -> tuple[list[dict[str, Any]], int]: ...


# ── SQLAlchemy Implementations ────────────────────────────────────


class SQLACMRepository(ACMRepository):
    """SQLAlchemy implementation of ACM repository."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, agent_spiffe_id: str, manifest: dict[str, Any]) -> dict[str, Any]:
        existing = self._session.execute(
            select(_ACMManifestORM).where(_ACMManifestORM.agent_spiffe_id == agent_spiffe_id)
        ).scalar_one_or_none()
        if existing is not None:
            from capforge_server.exceptions import ConflictException

            raise ConflictException(agent_spiffe_id)

        signature = manifest.get("signature")
        kid = manifest.get("kid")

        record = _ACMManifestORM(
            agent_spiffe_id=agent_spiffe_id,
            manifest_json=json.dumps(manifest),
            version=1,
            signature=signature,
            kid=kid,
        )
        self._session.add(record)
        self._session.flush()
        self._session.commit()
        return self._row_to_dict(record)

    def get(self, agent_spiffe_id: str) -> dict[str, Any] | None:
        record = self._session.execute(
            select(_ACMManifestORM).where(_ACMManifestORM.agent_spiffe_id == agent_spiffe_id)
        ).scalar_one_or_none()
        return self._row_to_dict(record) if record else None

    def update(self, agent_spiffe_id: str, manifest: dict[str, Any]) -> dict[str, Any]:
        record = self._session.execute(
            select(_ACMManifestORM).where(_ACMManifestORM.agent_spiffe_id == agent_spiffe_id)
        ).scalar_one_or_none()
        if record is None:
            from capforge_server.exceptions import NotFoundException

            raise NotFoundException(agent_spiffe_id)

        # Save version history
        old_version = _ACMManifestVersionORM(
            manifest_id=record.id,
            version=record.version,
            manifest_json=record.manifest_json,
            signature=record.signature,
            kid=record.kid,
        )
        self._session.add(old_version)

        # Update current record
        signature = manifest.get("signature")
        kid = manifest.get("kid")
        record.manifest_json = json.dumps(manifest)
        record.version += 1
        record.signature = signature
        record.kid = kid
        record.updated_at = datetime.now(UTC)
        self._session.flush()
        self._session.commit()
        return self._row_to_dict(record)

    def delete(self, agent_spiffe_id: str) -> bool:
        record = self._session.execute(
            select(_ACMManifestORM).where(_ACMManifestORM.agent_spiffe_id == agent_spiffe_id)
        ).scalar_one_or_none()
        if record is None:
            return False
        self._session.delete(record)
        self._session.commit()
        return True

    def revoke(self, agent_spiffe_id: str) -> bool:
        record = self._session.execute(
            select(_ACMManifestORM).where(_ACMManifestORM.agent_spiffe_id == agent_spiffe_id)
        ).scalar_one_or_none()
        if record is None:
            return False
        record.revoked = True
        record.updated_at = datetime.now(UTC)
        self._session.commit()
        return True

    def list_all(
        self,
        skip: int = 0,
        limit: int = 100,
        include_revoked: bool = True,
    ) -> tuple[list[dict[str, Any]], int]:
        query = select(_ACMManifestORM)
        if not include_revoked:
            query = query.where(_ACMManifestORM.revoked == False)  # noqa: E712
        total = (
            self._session.execute(select(func.count()).select_from(query.subquery())).scalar() or 0
        )
        records = (
            self._session.execute(
                query.order_by(_ACMManifestORM.updated_at.desc()).offset(skip).limit(limit)
            )
            .scalars()
            .all()
        )
        items = [self._row_to_dict(r) for r in records]
        return items, total

    def search(self, query_str: str) -> list[dict[str, Any]]:
        pattern = f"%{query_str}%"
        records = (
            self._session.execute(
                select(_ACMManifestORM)
                .where(_ACMManifestORM.agent_spiffe_id.ilike(pattern))
                .order_by(_ACMManifestORM.updated_at.desc())
                .limit(50)
            )
            .scalars()
            .all()
        )
        return [self._row_to_dict(r) for r in records]

    def get_versions(self, agent_spiffe_id: str) -> list[dict[str, Any]]:
        record = self._session.execute(
            select(_ACMManifestORM).where(_ACMManifestORM.agent_spiffe_id == agent_spiffe_id)
        ).scalar_one_or_none()
        if record is None:
            return []
        versions = [self._version_row_to_dict(record)]
        for ver in record.versions:
            versions.append(self._version_row_to_dict(ver))
        versions.sort(key=lambda v: v["version"], reverse=True)
        return versions

    @staticmethod
    def _row_to_dict(row: _ACMManifestORM) -> dict[str, Any]:
        manifest_data = json.loads(row.manifest_json)
        caps = manifest_data.get("capabilities", [])
        sponsor = manifest_data.get("human_sponsor")
        return {
            "id": row.id,
            "agent_spiffe_id": row.agent_spiffe_id,
            "manifest": manifest_data,
            "version": row.version,
            "revoked": row.revoked,
            "signature": row.signature,
            "kid": row.kid,
            "created_at": row.created_at,
            "updated_at": row.updated_at,
            "capability_count": len(caps),
            "sponsor": sponsor,
        }

    @staticmethod
    def _version_row_to_dict(row: _ACMManifestORM | _ACMManifestVersionORM) -> dict[str, Any]:
        return {
            "version": row.version,
            "manifest": json.loads(row.manifest_json),
            "signature": row.signature,
            "kid": row.kid,
            "created_at": row.created_at,
        }


class SQLSigningKeyRepository(SigningKeyRepository):
    """SQLAlchemy implementation of signing key repository."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def store_key(self, kid: str, public_key_pem: str) -> None:
        record = _SigningKeyORM(kid=kid, public_key_pem=public_key_pem)
        self._session.add(record)
        self._session.commit()

    def get_active_key(self) -> dict[str, Any] | None:
        record = self._session.execute(
            select(_SigningKeyORM).where(_SigningKeyORM.active == True)  # noqa: E712
        ).scalar_one_or_none()
        if record is None:
            return None
        return {
            "kid": record.kid,
            "public_key_pem": record.public_key_pem,
            "active": record.active,
            "created_at": record.created_at,
            "rotated_at": record.rotated_at,
        }

    def get_all_keys(self) -> list[dict[str, Any]]:
        records = (
            self._session.execute(select(_SigningKeyORM).order_by(_SigningKeyORM.created_at.desc()))
            .scalars()
            .all()
        )
        return [
            {
                "kid": r.kid,
                "active": r.active,
                "created_at": r.created_at,
                "rotated_at": r.rotated_at,
            }
            for r in records
        ]

    def deactivate_key(self, kid: str) -> None:
        record = self._session.execute(
            select(_SigningKeyORM).where(_SigningKeyORM.kid == kid)
        ).scalar_one_or_none()
        if record is not None:
            record.active = False
            record.rotated_at = datetime.now(UTC)
            self._session.commit()


class SQLAuditLogRepository(AuditLogRepository):
    """SQLAlchemy implementation of audit log repository."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def log(
        self,
        action: str,
        agent_spiffe_id: str | None = None,
        actor: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        record = _AuditLogORM(
            agent_spiffe_id=agent_spiffe_id,
            action=action,
            actor=actor,
            details_json=json.dumps(details) if details else None,
        )
        self._session.add(record)
        self._session.commit()

    def get_recent(
        self,
        skip: int = 0,
        limit: int = 100,
    ) -> tuple[list[dict[str, Any]], int]:
        total = self._session.execute(select(func.count()).select_from(_AuditLogORM)).scalar() or 0
        records = (
            self._session.execute(
                select(_AuditLogORM)
                .order_by(_AuditLogORM.created_at.desc())
                .offset(skip)
                .limit(limit)
            )
            .scalars()
            .all()
        )
        items = [
            {
                "id": r.id,
                "agent_spiffe_id": r.agent_spiffe_id,
                "action": r.action,
                "actor": r.actor,
                "details": json.loads(r.details_json) if r.details_json else None,
                "created_at": r.created_at,
            }
            for r in records
        ]
        return items, total


# ── Database Factory ──────────────────────────────────────────────


class Database:
    """Database factory — creates engine, tables, and repositories."""

    def __init__(self, database_url: str = "sqlite:///capforge_policy.db") -> None:
        self._engine = create_engine(database_url, echo=False)
        self._SessionLocal = Session

        # Enable WAL mode for SQLite
        if database_url.startswith("sqlite"):
            event.listen(self._engine, "connect", _enable_sqlite_wal)

        _Base.metadata.create_all(self._engine)
        logger.info("Database initialized: %s", database_url)

    @property
    def session(self) -> Session:
        """Create a new session."""
        return self._SessionLocal(bind=self._engine)

    def acm_repo(self, session: Session | None = None) -> ACMRepository:
        """Get an ACM repository instance."""
        return SQLACMRepository(session or self.session)

    def signing_key_repo(self, session: Session | None = None) -> SigningKeyRepository:
        """Get a signing key repository instance."""
        return SQLSigningKeyRepository(session or self.session)

    def audit_log_repo(self, session: Session | None = None) -> AuditLogRepository:
        """Get an audit log repository instance."""
        return SQLAuditLogRepository(session or self.session)
