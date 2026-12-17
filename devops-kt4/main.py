from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, StrictBool, StringConstraints

import repository
import service


@asynccontextmanager
async def lifespan(app):
    repository.init()
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class Task(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Title
    done: StrictBool = False


class Changes(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Title | None = None
    done: StrictBool | None = None


@app.exception_handler(service.TaskNotFound)
async def not_found(request, exc):
    return JSONResponse({"error": "task not found"}, status_code=404)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/tasks")
def tasks(response: Response):
    rows, source = service.tasks()
    response.headers["X-Cache"] = source
    return rows


@app.get("/tasks/{task_id}")
def get(task_id: int):
    return service.get(task_id)


@app.post("/tasks", status_code=201)
def add(task: Task):
    return service.add(task.title, task.done)


@app.patch("/tasks/{task_id}")
def edit(task_id: int, changes: Changes):
    try:
        return service.edit(task_id, changes.title, changes.done)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.delete("/tasks/{task_id}", status_code=204)
def remove(task_id: int):
    service.remove(task_id)
    return Response(status_code=204)
