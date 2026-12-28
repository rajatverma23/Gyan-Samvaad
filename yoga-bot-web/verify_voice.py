import asyncio
import os
import sys
import wave
import struct

# Ensure app is importable
sys.path.append(os.getcwd())

from app.services.asr_service import transcribe
from app.config import get_settings

def create_dummy_wav(filename):
    with wave.open(filename, 'w') as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(16000)
        # Write 1 second of silence
        data = struct.pack('<' + ('h'*16000), *[0]*16000)
        f.writeframes(data)

async def test_asr():
    settings = get_settings()
    print(f"Testing ASR connection to {settings.ASR_HOST}...")
    
    filename = "test_audio.wav"
    create_dummy_wav(filename)
    
    try:
        # Test English
        print(f"Attempting English transcription at port {settings.ENG_WHISPER_PORT}...")
        try:
            res = await transcribe(filename, "eng")
            print(f"SUCCESS (eng): Transcribed text: '{res}'")
        except Exception as e:
            print(f"FAILURE (eng): {e}")

        # Test Hindi
        print(f"Attempting Hindi transcription at port {settings.HIN_WHISPER_PORT}...")
        try:
            res = await transcribe(filename, "hin")
            print(f"SUCCESS (hin): Transcribed text: '{res}'")
        except Exception as e:
            print(f"FAILURE (hin): {e}")

    finally:
        if os.path.exists(filename):
            os.remove(filename)

if __name__ == "__main__":
    asyncio.run(test_asr())
