"""The speech service's API. Only the website's server calls it. It keeps no audio."""

import os
import subprocess
import tempfile
from contextlib import asynccontextmanager
from typing import Literal

import numpy as np
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

MAX_BYTES = 5_000_000
MAX_SECONDS = 60
# What browsers record, and WAV. Anything else is refused, such as playlists that point elsewhere.
FORMATS = "matroska,webm,ogg,mov,mp4,m4a,3gp,3g2,mj2,wav,mp3,aac,flac"

models = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    from engines import Listener, Speaker

    device = os.environ.get("SPEECH_DEVICE", "cuda")
    models["listener"] = Listener(device)
    models["speaker"] = Speaker(device)
    yield


app = FastAPI(title="Gyan Samvaad speech", lifespan=lifespan)


def decode(recording: bytes) -> np.ndarray:
    """The first minute of a recording, mono at 16 kHz."""
    with tempfile.NamedTemporaryFile() as file:  # some formats cannot be read from a pipe
        file.write(recording)
        file.flush()
        result = subprocess.run(
            ["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file", "-format_whitelist", FORMATS,
             "-i", file.name, "-t", str(MAX_SECONDS), "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "pipe:1"],
            capture_output=True,
            timeout=30,
        )
    if result.returncode != 0 or len(result.stdout) < 16000 * 4 // 5:  # under a fifth of a second
        raise HTTPException(422, "No speech could be read from the recording.")
    return np.frombuffer(result.stdout, dtype=np.float32).copy()


class SpeakRequest(BaseModel):
    text: str = Field(min_length=1, max_length=3000)
    language: Literal["hi", "en"]


@app.get("/health")
def health():
    return {"status": "ok"}  # answers only once both models are loaded


@app.post("/transcribe")
async def transcribe(request: Request, language: Literal["hi", "en"]):
    recording = bytearray()
    async for part in request.stream():
        recording += part
        if len(recording) > MAX_BYTES:
            raise HTTPException(413, "The recording is too large.")
    audio = await run_in_threadpool(decode, bytes(recording))
    return {"text": await run_in_threadpool(models["listener"].transcribe, audio, language)}


@app.post("/speak")
def speak(body: SpeakRequest):
    return Response(models["speaker"].speak(body.text, body.language), media_type="audio/wav")
