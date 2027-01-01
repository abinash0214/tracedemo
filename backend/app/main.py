import json
import logging
import os
from contextlib import asynccontextmanager
from queue import Empty, Queue
from threading import Thread
from typing import Annotated

import requests
from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.database import Base, SessionLocal, engine, get_db
from backend.app.pipeline import investigate
from backend.app.providers.gemini import (
    GeminiNotConfiguredError,
    GeminiProviderError,
)
from backend.app.retrieval import EmbeddingModelError
from backend.app.schemas import InvestigationResponse
from backend.app.storage import load_investigation, save_investigation


logger = logging.getLogger(__name__)
MAX_IMAGE_BYTES = 10 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="TruthTrace Investigation API",
    version="0.1.0",
    lifespan=lifespan,
)
origins = [
    origin.strip()
    for origin in os.getenv(
        "FRONTEND_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
    ).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.get("/api/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}


def _prepare_submission(
    message: str | None,
    image: UploadFile | None,
) -> tuple[str, bytes | None, str | None]:
    text_input = message.strip() if message else ""
    if bool(text_input) == (image is not None):
        raise HTTPException(422, "Provide either a message or one image.")
    if text_input and len(text_input) < 5:
        raise HTTPException(422, "Messages must contain at least 5 characters.")
    if text_input and len(text_input) > 5000:
        raise HTTPException(422, "Messages must not exceed 5,000 characters.")

    image_bytes = None
    mime_type = None
    if image is not None:
        mime_type = image.content_type or ""
        if mime_type not in ALLOWED_IMAGE_TYPES:
            raise HTTPException(415, "Upload a JPEG, PNG, or WebP image.")
        image_bytes = image.file.read(MAX_IMAGE_BYTES + 1)
        if not image_bytes:
            raise HTTPException(422, "The uploaded image is empty.")
        if len(image_bytes) > MAX_IMAGE_BYTES:
            raise HTTPException(413, "Images must not exceed 10 MB.")
    return text_input, image_bytes, mime_type


@app.post("/api/investigations", response_model=InvestigationResponse)
def create_investigation(
    message: Annotated[str | None, Form()] = None,
    image: Annotated[UploadFile | None, File()] = None,
    db: Session = Depends(get_db),
):
    text_input, image_bytes, mime_type = _prepare_submission(message, image)

    try:
        result = investigate(
            text_input or None,
            image_bytes,
            mime_type,
        )
        save_investigation(db, result)
    except GeminiNotConfiguredError as error:
        raise HTTPException(503, str(error)) from error
    except GeminiProviderError as error:
        logger.warning("Gemini investigation failed: %s", error)
        if error.status_code == 503:
            raise HTTPException(
                503,
                "Gemini is temporarily unavailable. Please try again shortly.",
            ) from error
        raise HTTPException(502, "Claim analysis failed at the Gemini provider.") from error
    except requests.RequestException as error:
        logger.warning("OpenAlex evidence retrieval failed: %s", error)
        raise HTTPException(502, "Scholarly evidence retrieval failed at OpenAlex.") from error
    except EmbeddingModelError as error:
        logger.exception("Embedding model unavailable")
        raise HTTPException(503, str(error)) from error
    except SQLAlchemyError as error:
        db.rollback()
        logger.exception("Could not persist investigation")
        raise HTTPException(503, "Investigation storage is unavailable.") from error
    return result


@app.post("/api/investigations/stream")
def create_investigation_stream(
    message: Annotated[str | None, Form()] = None,
    image: Annotated[UploadFile | None, File()] = None,
):
    text_input, image_bytes, mime_type = _prepare_submission(message, image)
    events: Queue[tuple[str, dict | None]] = Queue()

    def run_investigation():
        def report_progress(stage: str, detail: str):
            events.put(("progress", {"stage": stage, "message": detail}))

        try:
            result = investigate(
                text_input or None,
                image_bytes,
                mime_type,
                progress=report_progress,
            )
            db = SessionLocal()
            try:
                save_investigation(db, result)
            except SQLAlchemyError:
                db.rollback()
                raise
            finally:
                db.close()
            events.put(("result", result.model_dump(mode="json")))
        except GeminiNotConfiguredError as error:
            events.put(("error", {"detail": str(error), "status_code": 503}))
        except GeminiProviderError as error:
            logger.warning("Gemini investigation failed: %s", error)
            if error.status_code == 503:
                detail = "Gemini is temporarily unavailable. Please try again shortly."
                status_code = 503
            else:
                detail = "Claim analysis failed at the Gemini provider."
                status_code = 502
            events.put(("error", {"detail": detail, "status_code": status_code}))
        except requests.RequestException as error:
            logger.warning("OpenAlex evidence retrieval failed: %s", error)
            events.put(
                (
                    "error",
                    {
                        "detail": "Scholarly evidence retrieval failed at OpenAlex.",
                        "status_code": 502,
                    },
                )
            )
        except EmbeddingModelError as error:
            logger.exception("Embedding model unavailable")
            events.put(("error", {"detail": str(error), "status_code": 503}))
        except SQLAlchemyError:
            logger.exception("Could not persist investigation")
            events.put(
                (
                    "error",
                    {
                        "detail": "Investigation storage is unavailable.",
                        "status_code": 503,
                    },
                )
            )
        except Exception:
            logger.exception("Unexpected investigation failure")
            events.put(
                (
                    "error",
                    {
                        "detail": "The investigation could not be completed due to an unexpected server error.",
                        "status_code": 500,
                    },
                )
            )
        finally:
            events.put(("end", None))

    def stream_events():
        Thread(target=run_investigation, daemon=True).start()
        while True:
            try:
                event_name, payload = events.get(timeout=15)
            except Empty:
                yield ": keep-alive\n\n"
                continue
            if event_name == "end":
                break
            yield (
                f"event: {event_name}\n"
                f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
            )

    return StreamingResponse(
        stream_events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/investigations/{investigation_id}", response_model=InvestigationResponse)
def get_investigation(
    investigation_id: str,
    db: Session = Depends(get_db),
):
    result = load_investigation(db, investigation_id)
    if result is None:
        raise HTTPException(404, "Investigation not found.")
    return result
