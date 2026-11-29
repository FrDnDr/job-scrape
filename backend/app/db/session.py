from collections.abc import Generator
import logging
from threading import Lock

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.models.warehouse import Base


logger = logging.getLogger(__name__)
_session_factory: sessionmaker[Session] | None = None
_warehouse_lock = Lock()


def open_session() -> Session:
    global _session_factory

    with _warehouse_lock:
        if _session_factory is None:
            url = make_url(settings.database_url)
            options = {}
            if url.drivername in {"postgres", "postgresql"}:
                url = url.set(drivername="postgresql+psycopg")
            if url.drivername == "postgresql+psycopg" and "connect_timeout" not in url.query:
                options["connect_timeout"] = 5
            engine = create_engine(url, pool_pre_ping=True, connect_args=options)
            try:
                Base.metadata.create_all(bind=engine)
            except SQLAlchemyError:
                engine.dispose()
                raise
            _session_factory = sessionmaker(bind=engine, autoflush=False)
        return _session_factory()


def get_db() -> Generator[Session, None, None]:
    try:
        with open_session() as db:
            yield db
    except SQLAlchemyError as exc:
        logger.warning("Warehouse connection failed (%s).", type(exc).__name__)
        raise HTTPException(status_code=503, detail="Job warehouse unavailable.") from None
