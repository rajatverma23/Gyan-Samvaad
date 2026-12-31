import asyncio
import os
import sys
import traceback
sys.path.append(os.getcwd())

from app.services.tts_service import get_tts_base64
from app.config import get_settings

async def debug_eng():
    settings = get_settings()
    ref_audio = settings.TTS_REF_AUDIO_ENG_BASE64
    print(f"Loaded English Ref Audio Length: {len(ref_audio)}")
    print(f"snippet: {ref_audio[:50]}...")
    
    try:
        print("Calling TTS for English...")
        res = await get_tts_base64("Testing English Debug", "eng")
        if res:
            print(f"SUCCESS: Got {len(res)} chars")
        else:
            print("FAILURE: returned None")
    except Exception:
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(debug_eng())
