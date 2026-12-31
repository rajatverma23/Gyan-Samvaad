"""
ASR (speech-to-text) via Whisper (English) and Conformer (Hindi).
Matches Node.js index.js transcribeWithWhisper behavior.
"""
import uuid
from pathlib import Path
from typing import Literal

import httpx

from app.config import get_settings

LanguageCode = Literal["eng", "hin"]


async def transcribe(wav_path: str, language: LanguageCode) -> str:
    """
    Transcribe WAV file to text.
    - English: POST raw WAV bytes (application/octet-stream), response is plain text.
    - Hindi: POST multipart file with correlation-id header, response JSON with transcript/text/transcription.
    """
    settings = get_settings()
    path = Path(wav_path)
    if not path.exists():
        raise FileNotFoundError(wav_path)

    wav_bytes = path.read_bytes()
    
    print(f"[ASR DEBUG] Language: {language}")
    print(f"[ASR DEBUG] WAV file size: {len(wav_bytes)} bytes")

    if language == "hin":
        url = f"http://{settings.ASR_HOST}:{settings.HIN_WHISPER_PORT}{settings.HIN_WHISPER_ENDPOINT}"
        print(f"[ASR DEBUG] Using Hindi endpoint: {url}")
        headers = {"correlation-id": str(uuid.uuid4())}
        files = {"file": ("audio.wav", wav_bytes, "audio/wav")}
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.post(url, files=files, headers=headers)
            r.raise_for_status()
            data = r.json()
            result = (
                data.get("transcript")
                or data.get("text")
                or data.get("transcription")
                or ""
            ).strip()
            print(f"[ASR DEBUG] Hindi result: {result}")
            return result
    else:
        url = f"http://{settings.ASR_HOST}:{settings.ENG_WHISPER_PORT}{settings.ENG_WHISPER_ENDPOINT}"
        print(f"[ASR DEBUG] Using English endpoint: {url}")
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.post(
                url,
                content=wav_bytes,
                headers={"Content-Type": "application/octet-stream"},
            )
            r.raise_for_status()
            result = r.text.strip()
            print(f"[ASR DEBUG] English result: {result}")
            return result
