import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.db import engine, Base

# import models so SQLAlchemy metadata includes them
from app.models import user as user_model  # noqa: F401
from app.models import book as book_model  # noqa: F401
from app.models import borrow as borrow_model  # noqa: F401
from app.models import community as community_model  # noqa: F401
from app.models import notification as notification_model  # noqa: F401

from app.routers import auth, books, borrow_requests, communities, notifications, users

# creates missing tables only; it never alters existing ones
Base.metadata.create_all(bind=engine)

app = FastAPI(title="BookLender API", version="0.2.0")

origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,https://community-library-six.vercel.app")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for module in (auth, books, users, borrow_requests, communities, notifications):
    app.include_router(module.router)


@app.get("/api/health")
def health_check():
    return {"status": "ok", "app": "BookLender"}
