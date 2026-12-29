import os

from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(
    title="Study Buddy",
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)


class Health(BaseModel):
    status: str
    region: str


@app.get("/api/health")
def health() -> Health:
    return Health(status="ok", region=os.getenv("VERCEL_REGION", "local"))
