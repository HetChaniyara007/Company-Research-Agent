"""Run with python server.py, or uvicorn server:app."""
import os
from pathlib import Path
from threading import BoundedSemaphore

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse

from agent import research

app = FastAPI(title="Fieldnote Research Agent")
root = Path(__file__).parent
slots = BoundedSemaphore(4)


@app.get("/health")
def health():
    return {"service": "fieldnote"}


@app.get("/")
def index():
    return FileResponse(root / "index.html")


@app.get("/app.js")
def script():
    return FileResponse(root / "app.js", media_type="application/javascript")


@app.get("/api/research")
def run(company: str = Query(min_length=1, max_length=100)):
    if not company.strip():
        raise HTTPException(400, "Enter a company name.")
    if not slots.acquire(blocking=False):
        raise HTTPException(429, "All researchers are busy. Try again shortly.")
    try:
        return research(company.strip())
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    finally:
        slots.release()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("PORT", "8000")))
