"""PhishLens API. Run with: uvicorn app.main:app --reload"""
import os
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.model import PhishingModel
from app.monitor import Monitor

STATIC = Path(__file__).parent / "static"
# Vercel only allows writing to /tmp, and clears it when the server restarts.
DEFAULT_DB = "/tmp/predictions.db" if os.getenv("VERCEL") else "predictions.db"

app = FastAPI(title="PhishLens", version="1.0.0")
model = PhishingModel()
monitor = Monitor(os.getenv("PHISHLENS_DB", DEFAULT_DB))


class CheckRequest(BaseModel):
    url: str = Field(min_length=4, max_length=2048)


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC / "index.html", headers={
        "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'",
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
    })


@app.get("/health")
def health():
    return {"status": "ok", "model": model.meta}


@app.post("/check")
def check(request: CheckRequest):
    start = time.perf_counter()
    try:
        result = model.predict(request.url)
    except ValueError as error:
        message = str(error) if "web address" in str(error) else "That doesn't look like a web address"
        raise HTTPException(status_code=422, detail=message) from error
    monitor.record(result["score"], result["risk"], (time.perf_counter() - start) * 1000)
    return result


@app.get("/stats")
def stats():
    return monitor.stats(model.meta["score_histogram"])


app.mount("/static", StaticFiles(directory=STATIC), name="static")
