import asyncio
import os
import sys

# Ensure app is importable
sys.path.append(os.getcwd())

from app.services.tts_service import get_tts_base64
from app.config import get_settings
from app.utils.text_utils import preprocess_text_for_tts

async def test_tts():
    settings = get_settings()
    print(f"Testing TTS connection to {settings.TTS_BASE_ENDPOINT}...")
    print(f"TTS Endpoint: {settings.TTS_ENDPOINT}")

    # Test Preprocessing
    print("\n--- Testing Preprocessing ---")
    raw_text = "Hello **world**! Price: ₹500. [1]"
    clean_text = preprocess_text_for_tts(raw_text, "eng")
    print(f"Original: '{raw_text}'")
    print(f"Cleaned : '{clean_text}'")

    raw_hint = "नमस्ते [संदर्भ] **दुनिया**! 1."
    clean_hint = preprocess_text_for_tts(raw_hint, "hin")
    print(f"Original: '{raw_hint}'")
    print(f"Cleaned : '{clean_hint}'")

    # Test English TTS
    print("\n--- Testing English TTS ---")
    eng_text = "This is a test of the new TTS system."
    try:
        eng_res = await get_tts_base64(eng_text, "eng")
        if eng_res:
            print(f"SUCCESS (eng): Received base64 audio (length: {len(eng_res)})")
        else:
            print(f"FAILURE (eng): Could not get audio.")
    except Exception as e:
        print(f"EXCEPTION (eng): {e}")

    # Test Hindi TTS
    print("\n--- Testing Hindi TTS ---")
    hin_text = "यह नई टीटीएस प्रणाली का एक परीक्षण है।"
    try:
        hin_res = await get_tts_base64(hin_text, "hin")
        if hin_res:
            print(f"SUCCESS (hin): Received base64 audio (length: {len(hin_res)})")
        else:
            print(f"FAILURE (hin): Could not get audio.")
    except Exception as e:
        print(f"EXCEPTION (hin): {e}")

if __name__ == "__main__":
    asyncio.run(test_tts())
