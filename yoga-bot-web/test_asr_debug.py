"""
Quick test to verify ASR endpoints are working correctly
"""
import asyncio
from pathlib import Path
from app.services.asr_service import transcribe

async def test_asr():
    # You'll need a test WAV file
    test_wav = "/storage/rajat/yoga_browser_ui/yoga-bot-web/temp/test.wav"
    
    if not Path(test_wav).exists():
        print(f"Test file not found: {test_wav}")
        print("Please record a voice message first to generate a test file")
        return
    
    print("Testing English ASR...")
    try:
        result_eng = await transcribe(test_wav, "eng")
        print(f"English result: {result_eng}")
    except Exception as e:
        print(f"English ASR error: {e}")
    
    print("\nTesting Hindi ASR...")
    try:
        result_hin = await transcribe(test_wav, "hin")
        print(f"Hindi result: {result_hin}")
    except Exception as e:
        print(f"Hindi ASR error: {e}")

if __name__ == "__main__":
    asyncio.run(test_asr())
