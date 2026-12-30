from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes import router
from app.infrastructure.database import wait_for_db
from app.infrastructure.rag import seed_embeddings_if_needed


@asynccontextmanager
async def lifespan(_: FastAPI):
    wait_for_db()
    seed_embeddings_if_needed()
    yield


app = FastAPI(
    title="Sabesp NFSe Conference — Referência LLMOps",
    version="1.0.0",
    lifespan=lifespan,
)
app.include_router(router)


@app.get("/health")
def health():
    return {"status": "ok"}