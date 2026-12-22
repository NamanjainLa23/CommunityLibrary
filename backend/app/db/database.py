import os
from sqlalchemy import create_engine, event
from sqlalchemy.engine import URL
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.pool import StaticPool
from dotenv import load_dotenv

load_dotenv()

# DB_URL_OVERRIDE is for local development and tests. Deployments keep using the
# separate user/password/host/port/dbname variables.
DATABASE_URL = os.getenv("DB_URL_OVERRIDE") or URL.create(
    "postgresql+psycopg2",
    username=os.getenv("user"),
    password=os.getenv("password"),
    host=os.getenv("host"),
    port=int(os.getenv("port") or 5432),
    database=os.getenv("dbname"),
    query={"sslmode": "require"},
)

if str(DATABASE_URL) == "sqlite://":
    # in-memory database for tests: one shared connection keeps it alive
    engine = create_engine(DATABASE_URL, poolclass=StaticPool, connect_args={"check_same_thread": False})
    event.listen(engine, "connect", lambda conn, _: conn.execute("PRAGMA foreign_keys=ON"))
else:
    # pre_ping: Supabase's pooler drops idle connections
    engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_recycle=300)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
