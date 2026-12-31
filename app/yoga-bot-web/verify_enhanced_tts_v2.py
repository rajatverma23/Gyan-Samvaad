import asyncio
import os
import sys
import base64

# Ensure app is importable
sys.path.append(os.getcwd())

from app.services.tts_service import get_tts_base64
from app.utils.text_utils import parse_response_for_tts, preprocess_text_for_tts

async def test_splitting():
    print("\n--- Testing Response Splitting ---")
    response_eng = """This is a great pose for your back.
Sanskrit Text: Adho Mukha Svanasana
Reference: Yoga Journal
🤔 You might also want to ask: What are the benefits?"""
    
    sections = parse_response_for_tts(response_eng, "eng")
    print(f"English Main Text: '{sections['mainText']}'")
    print(f"English Sanskrit Text: '{sections['sanskritText']}'")
    
    response_hin = """यह आपकी पीठ के लिए एक शानदार मुद्रा है।
संस्कृत पाठ: अधोमुखश्वानासन
संदर्भ: योग जर्नल
🤔 आप यह भी पूछ सकते हैं: इसके क्या फायदे हैं?"""
    
    sections_hin = parse_response_for_tts(response_hin, "hin")
    print(f"Hindi Main Text: '{sections_hin['mainText']}'")
    print(f"Hindi Sanskrit Text: '{sections_hin['sanskritText']}'")

async def test_preprocessing():
    print("\n--- Testing Enhanced Preprocessing ---")
    hint_input = "नमस्ते [संदर्भ] **दुनिया**! {कुछ ब्रैकेट} (और कुछ) 1. पहला कदम।"
    clean_hin = preprocess_text_for_tts(hint_input, "hin")
    print(f"Hindi Preprocessed: '{clean_hin}'")
    
    eng_input = "Yogasana is good. Reference: [1]. 1. Step one."
    clean_eng = preprocess_text_for_tts(eng_input, "eng")
    print(f"English Preprocessed: '{clean_eng}'")

async def test_full_tts():
    print("\n--- Testing Full TTS Generation (Sectioned) ---")
    test_response = """To improve flexibility, try Paschimottanasana. 
Sanskrit Text: Paścimottānāsana
Reference: Hatha Yoga Pradipika"""
    
    try:
        print("Calling get_tts_base64 (this will call the API and use FFmpeg)...")
        res = await get_tts_base64(test_response, "eng")
        if res:
            print(f"SUCCESS: Received base64 audio (length: {len(res)})")
            # Save to file for manual check if needed
            with open("test_output_sectioned.wav", "wb") as f:
                f.write(base64.b64decode(res))
            print("Saved output to test_output_sectioned.wav")
        else:
            print("FAILURE: No audio returned.")
    except Exception as e:
        print(f"EXCEPTION during TTS: {e}")

if __name__ == "__main__":
    asyncio.run(test_splitting())
    asyncio.run(test_preprocessing())
    asyncio.run(test_full_tts())
