import os
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query

from app.schemas import CollectionSummary, Schema, StudySession
from app.services.collections import all_collections, section_names, summarise
from app.services.questions import pick_session, questions_for

app = FastAPI(
    title="Study Buddy",
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)


class Health(Schema):
    status: str
    region: str


@app.get("/api/health")
def health() -> Health:
    return Health(status="ok", region=os.getenv("VERCEL_REGION", "local"))


@app.get("/api/collections")
def list_collections() -> list[CollectionSummary]:
    return [summarise(c) for c in all_collections().values()]


@app.get("/api/collections/{key}/session")
def start_session(
    key: str,
    section: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> StudySession:
    collection = all_collections().get(key)
    if collection is None:
        raise HTTPException(404, "There is no such collection")
    names = section_names(collection)
    if section is not None and section not in names:
        raise HTTPException(404, "There is no such section")
    return StudySession(
        title=names[section] if section else collection.name,
        lang=collection.lang,
        questions=pick_session(questions_for(collection, section), limit),
    )
