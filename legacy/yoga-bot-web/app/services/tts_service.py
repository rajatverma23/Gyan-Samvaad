import asyncio
import base64
import os
import subprocess
import tempfile
from pathlib import Path

import httpx
from app.config import get_settings
from app.utils.text_utils import (
    preprocess_text_for_tts,
    parse_response_for_tts,
    transliterate_sanskrit
)


async def adjust_audio_speed(input_file: str, speed: float = 1.0) -> str:
    """Adjust audio playback speed using FFmpeg atempo filter."""
    if speed == 1.0:
        return input_file

    settings = get_settings()
    clamped_speed = max(settings.TTS_MIN_SPEED, min(settings.TTS_MAX_SPEED, speed))
    
    output_file = input_file.replace(".wav", f"_speed{clamped_speed}.wav")
    
    try:
        # atempo filter: changes speed without affecting pitch
        cmd = [
            "ffmpeg", "-y", "-i", input_file,
            "-filter:a", f"atempo={clamped_speed}",
            "-vn", output_file
        ]
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        await process.communicate()
        
        if process.returncode == 0:
            if os.path.exists(input_file):
                os.remove(input_file)
            return output_file
    except Exception as e:
        print(f"Speed adjustment failed: {e}")
        
    return input_file


async def generate_silence(duration: float) -> str | None:
    """Generate a silent WAV file using FFmpeg."""
    if duration <= 0:
        return None
        
    silence_file = os.path.join(tempfile.gettempdir(), f"silence_{os.urandom(4).hex()}.wav")
    try:
        cmd = [
            "ffmpeg", "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono",
            "-t", str(duration), "-q:a", "9", "-acodec", "pcm_s16le", silence_file
        ]
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        await process.communicate()
        
        if process.returncode == 0:
            return silence_file
    except Exception as e:
        print(f"Silence generation failed: {e}")
        
    return None


async def get_single_tts_audio(text: str, language: str, speed: float) -> str | None:
    """Call TTS API for a single text segment and adjust speed."""
    settings = get_settings()
    cleaned_text = preprocess_text_for_tts(text, language)
    if not cleaned_text:
        return None

    if language == "hin":
        lang_param = "hi"
        ref_text = settings.TTS_REF_TEXT_HIN
        ref_audio = settings.TTS_REF_AUDIO_HIN_BASE64
    else:
        lang_param = "en"
        ref_text = settings.TTS_REF_TEXT_ENG
        ref_audio = settings.TTS_REF_AUDIO_ENG_BASE64

    url = f"http://{settings.TTS_BASE_ENDPOINT}{settings.TTS_ENDPOINT}?lang={lang_param}"
    payload = {
        "ref_audio_base64": ref_audio,
        "ref_text": ref_text,
        "gen_text": cleaned_text,
    }

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            r = await client.post(url, json=payload)
            r.raise_for_status()
            data = r.json()
            audio_base64 = data.get("audio_base64")
            if not audio_base64:
                return None
            
            # Save to temp file
            tmp_file = os.path.join(tempfile.gettempdir(), f"tts_{os.urandom(4).hex()}.wav")
            with open(tmp_file, "wb") as f:
                f.write(base64.b64decode(audio_base64))
            
            # Adjust speed
            return await adjust_audio_speed(tmp_file, speed)
    except Exception as e:
        print(f"Single TTS Error ({language}): {e}")
        return None


async def get_tts_base64(text: str, language: str) -> str | None:
    """
    Unified TTS entry point:
    - Parses response into sections
    - Generates TTS for each section in parallel
    - Merges with silence padding
    - Returns final base64 string
    """
    sections = parse_response_for_tts(text, language)
    if not sections["shouldGenerateTTS"]:
        return None

    settings = get_settings()
    eng_speed = settings.TTS_DEFAULT_SPEED_ENG
    hin_speed = settings.TTS_DEFAULT_SPEED_HIN
    
    tasks = []
    
    # 1. Main Text Task
    if sections["mainText"]:
        tasks.append(get_single_tts_audio(sections["mainText"], language, eng_speed if language == "eng" else hin_speed))
    
    # 2. Sanskrit Text Task (always uses Hindi TTS)
    if sections["sanskritText"]:
        sanskrit_hindi = transliterate_sanskrit(sections["sanskritText"], "devanagari")
        tasks.append(get_single_tts_audio(sanskrit_hindi, "hin", hin_speed))

    audio_files = await asyncio.gather(*tasks)
    audio_files = [f for f in audio_files if f and os.path.exists(f)]
    
    if not audio_files:
        return None

    final_audio_path = audio_files[0]
    cleanup_files = list(audio_files)

    try:
        if len(audio_files) > 1:
            # Need to merge with silence
            merged_files = []
            for i, f in enumerate(audio_files):
                merged_files.append(f)
                if i < len(audio_files) - 1:
                    silence = await generate_silence(settings.TTS_SILENCE_DURATION)
                    if silence:
                        merged_files.append(silence)
                        cleanup_files.append(silence)

            # Create file list for ffmpeg concat
            list_file_path = os.path.join(tempfile.gettempdir(), f"list_{os.urandom(4).hex()}.txt")
            with open(list_file_path, "w") as lf:
                for f in merged_files:
                    lf.write(f"file '{os.path.abspath(f)}'\n")
            cleanup_files.append(list_file_path)

            merged_output = os.path.join(tempfile.gettempdir(), f"merged_{os.urandom(4).hex()}.wav")
            cmd = [
                "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", list_file_path,
                "-ar", "16000", "-ac", "1", "-acodec", "pcm_s16le", merged_output
            ]
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            await process.communicate()
            
            if process.returncode == 0:
                final_audio_path = merged_output
                cleanup_files.append(merged_output)

        # Read final file and convert to base64
        with open(final_audio_path, "rb") as f:
            audio_data = f.read()
            return base64.b64encode(audio_data).decode("utf-8")

    finally:
        # Cleanup temp files
        for f in cleanup_files:
            try:
                if os.path.exists(f):
                    os.remove(f)
            except Exception as e:
                print(f"Cleanup error for {f}: {e}")

    return None

