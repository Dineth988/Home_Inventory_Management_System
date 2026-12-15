from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from threading import Lock

from sqlalchemy import Engine, create_engine, event, inspect, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.db.models import Base

_engines: dict[str, Engine] = {}
_session_factories: dict[str, sessionmaker[Session]] = {}
_engine_lock = Lock()


def _prepare_sqlite_path(database_url: str) -> None:
    if database_url.startswith("sqlite:///") and database_url != "sqlite:///:memory:":
        db_path = database_url[len("sqlite:///") :]
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)


def _create_configured_engine(database_url: str) -> Engine:
    is_sqlite = database_url.startswith("sqlite")
    if is_sqlite:
        _prepare_sqlite_path(database_url)
        engine = create_engine(
            database_url,
            connect_args={"check_same_thread": False},
            pool_pre_ping=True,
        )

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys = ON;")
            cursor.execute("PRAGMA busy_timeout = 5000;")
            if database_url != "sqlite:///:memory:":
                cursor.execute("PRAGMA journal_mode = WAL;")
                cursor.execute("PRAGMA synchronous = NORMAL;")
            cursor.close()

        return engine

    return create_engine(
        database_url,
        pool_size=20,
        max_overflow=30,
        pool_pre_ping=True,
    )


def get_engine(database_url: str | None = None) -> Engine:
    """Return a cached SQLAlchemy Engine for the given or configured DATABASE_URL."""
    url = database_url or get_settings().DATABASE_URL
    with _engine_lock:
        engine = _engines.get(url)
        if engine is None:
            engine = _create_configured_engine(url)
            _engines[url] = engine
        return engine


def get_session_factory(database_url: str | None = None) -> sessionmaker[Session]:
    """Return a cached sessionmaker bound to the engine for database_url."""
    url = database_url or get_settings().DATABASE_URL
    with _engine_lock:
        factory = _session_factories.get(url)
        if factory is None:
            engine = _engines.get(url)
            if engine is None:
                engine = _create_configured_engine(url)
                _engines[url] = engine
            factory = sessionmaker(
                bind=engine,
                autoflush=False,
                autocommit=False,
                expire_on_commit=False,
            )
            _session_factories[url] = factory
        return factory


def create_session(database_url: str | None = None) -> Session:
    """Create a standalone SQLAlchemy Session."""
    return get_session_factory(database_url)()


def dispose_engines() -> None:
    """Dispose all cached engines and clear session factories."""
    with _engine_lock:
        for engine in _engines.values():
            engine.dispose()
        _engines.clear()
        _session_factories.clear()


def _ensure_column_upgrades(engine: Engine) -> None:
    """Apply lightweight additive column upgrades for pre-existing databases."""
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())

    with engine.begin() as conn:
        if "item" in existing_tables:
            item_cols = {col["name"] for col in inspector.get_columns("item")}
            if "unit" not in item_cols:
                conn.execute(
                    text("ALTER TABLE item ADD COLUMN unit VARCHAR(10) NOT NULL DEFAULT 'count'")
                )
        if "sharing" in existing_tables:
            sharing_cols = {col["name"] for col in inspector.get_columns("sharing")}
            if "custom_name" not in sharing_cols:
                conn.execute(
                    text("ALTER TABLE sharing ADD COLUMN custom_name VARCHAR(100) NULL")
                )


def init_db(database_url: str | None = None) -> None:
    """Create all database tables and indexes via SQLAlchemy metadata."""
    engine = get_engine(database_url)
    Base.metadata.create_all(bind=engine)
    _ensure_column_upgrades(engine)


@contextmanager
def transaction(db: Session) -> Generator[Session, None, None]:
    """Run multiple repository calls inside an explicit atomic SQLAlchemy transaction."""
    depth = int(db.info.get("_tx_depth", 0))
    if depth > 0:
        with db.begin_nested():
            db.info["_tx_depth"] = depth + 1
            try:
                yield db
            finally:
                db.info["_tx_depth"] = depth
        return

    if not db.in_transaction():
        db.begin()
    db.info["_tx_depth"] = 1
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.info["_tx_depth"] = 0


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a per-request SQLAlchemy Session."""
    db = create_session()
    try:
        yield db
    finally:
        if db.in_transaction():
            db.rollback()
        db.close()
