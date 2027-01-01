"""Voice: write down a spoken question, and read an answer aloud.

The models run in the app's speech service (app/speech/). No audio is stored. Only the device that asked
can have an answer read, so the server cannot be used to speak any text.
"""

import logging
from typing import Literal

import httpx2
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from gyan_app.auth import Throttle, Visitor, address, get_visitor
from gyan_app.config import Settings, get_settings
from gyan_app.db import get_session
from gyan_app.feedback import check_owner
from gyan_app.models import Entry, Message
from gyan_app.spoken import spoken_text

log = logging.getLogger("uvicorn.error")

router = APIRouter(prefix="/api")

MAX_BYTES = 5_000_000  # well over a minute of compressed speech
MAX_TEXT = 3000  # what the service accepts
# Both directions use the GPU, so each address gets so many requests a minute
requests = Throttle(limit=20, seconds=60)


def service(request: Request, settings: Settings = Depends(get_settings)) -> str:
    """The speech service's address, if voice is on and this address is not asking too often."""
    if not settings.speech_url:
        raise HTTPException(404, "Voice is not set up.")
    if requests.blocked(address(request)):
        raise HTTPException(429, "Too many voice requests. Wait a minute.")
    requests.add(address(request))
    return settings.speech_url.rstrip("/")


def call(url: str, timeout: float, **content) -> httpx2.Response:
    """Ask the speech service. What it says about a bad recording is passed on."""
    try:
        response = httpx2.post(url, timeout=timeout, **content)
        if response.status_code == 422:
            raise HTTPException(422, "No speech could be read from the recording.")
        response.raise_for_status()
    except (httpx2.HTTPError, httpx2.InvalidURL) as error:
        log.warning("Speech service unavailable: %s", error)
        raise HTTPException(503, "Voice is not available right now.") from None
    return response


@router.post("/speech/transcribe")
async def transcribe(
    request: Request,
    language: Literal["hi", "en"],
    url: str = Depends(service),
    settings: Settings = Depends(get_settings),
):
    """The words of a recording, sent as the body of the request."""
    recording = bytearray()
    async for part in request.stream():
        recording += part
        if len(recording) > MAX_BYTES:
            raise HTTPException(413, "The recording is too large.")
    if not recording:
        raise HTTPException(422, "The recording is empty.")
    response = await run_in_threadpool(
        call, f"{url}/transcribe", settings.speech_timeout, params={"language": language}, content=bytes(recording)
    )
    return {"text": response.json()["text"]}


@router.post("/messages/{message_id}/speech")
def speak(
    message_id: int,
    url: str = Depends(service),
    visitor: Visitor = Depends(get_visitor),
    db: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
):
    """The answer, and the verse it quotes, as a WAV file."""
    check_owner(db, visitor, message_id)
    message = db.get(Message, message_id)
    entry = db.get(Entry, message.matched_entry_id) if message.matched_entry_id else None
    text = spoken_text(message.answer, entry.sanskrit if entry else None, message.language)
    language = message.language
    db.commit()  # do not hold a transaction open while the model works
    body = {"text": text[:MAX_TEXT], "language": language}
    response = call(f"{url}/speak", settings.speech_timeout, json=body)
    return Response(response.content, media_type="audio/wav")
