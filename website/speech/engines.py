"""The speech models, loaded from the mounted Hugging Face cache.

Shrutam-2 writes down Hindi and Whisper English (Shrutam-2 has no English). Sooktam 2 speaks both.
The BharatGen models run code that comes with them, so each is fixed to a revision that was read.
Read the new code before changing one.
"""

import contextlib
import io
import os
import sys
import threading
import unicodedata
from pathlib import Path

import numpy as np
import soundfile
import torch

SHRUTAM = ("bharatgenai/Shrutam-2", "a540ff0337501b86fd9becae5c087d906ec22dff")
WHISPER = ("openai/whisper-large-v3-turbo", "41f01f3fe87f28c78e2fbf8b568835947dd65ed9")
SOOKTAM = ("bharatgenai/sooktam2", "6e5dd62f1672bea7911bdedda01c8aa6ac85b6cc")
VOCOS = ("charactr/vocos-mel-24khz", "0feb3fdd929bcd6649e0e7c5a688cf7dd012ef21")  # turns Sooktam's output into sound

LANGUAGE_NAMES = {"hi": "Hindi", "en": "English"}

# The voice to copy: the sample in Sooktam's repository, and the words spoken in it (from its test.py)
VOICE_TEXT = "सर, मैं तब से यह कह रहा हूँ कि मैंने अपना टिकट कैंसल कर दिया है, लेकिन अब तक मेरे पैसे वापस नहीं आए हैं। आप इस मामले को देखेंगे भी या नहीं?"
ENGLISH_LETTERS_PER_SECOND = 12  # about 150 words a minute
SILENCE = 0.01  # a recording that never gets louder than this holds no speech
PAUSE_SECONDS = 0.25  # between the pieces of a long text


def snapshot(repo: str, revision: str) -> Path:
    path = Path(os.environ["HF_HOME"]) / "hub" / f"models--{repo.replace('/', '--')}" / "snapshots" / revision
    if not path.is_dir():
        raise RuntimeError(f"{repo} at {revision} is not downloaded, see README.md")
    return path


def letters(text: str) -> tuple[int, int]:
    """How many Latin letters, and how many letters and vowel signs of other scripts."""
    spoken = [c for c in text if unicodedata.category(c)[0] in "LM"]
    latin = sum(c.isascii() for c in spoken)
    return latin, len(spoken) - latin


def pace(text: str, voice_seconds: float) -> float:
    """The `speed` that gives this text a natural length.

    Sooktam times speech by the bytes of the text, compared with the voice sample. A Devanagari letter
    takes three bytes and a Latin one a single byte, so with a Hindi sample English would be hurried
    to a third of its time. The length is worked out from the letters instead: Latin ones at an
    English pace, others at the pace of the sample.
    """
    latin, other = letters(text)
    wanted = latin / ENGLISH_LETTERS_PER_SECOND + other / (letters(VOICE_TEXT)[1] / voice_seconds)
    modelled = len(text.encode()) / (len(VOICE_TEXT.encode()) / voice_seconds)
    return modelled / wanted if wanted else 1.0


class Listener:
    """Speech to text."""

    def __init__(self, device: str):
        from transformers import AutoModel, AutoTokenizer, pipeline

        path = str(snapshot(*SHRUTAM))
        self.hindi = AutoModel.from_pretrained(path, trust_remote_code=True).to(device).eval()
        self.tokenizer = AutoTokenizer.from_pretrained(path)
        self.english = pipeline(
            "automatic-speech-recognition", model=str(snapshot(*WHISPER)), torch_dtype=torch.float16, device=device
        )
        self.lock = threading.Lock()

    def transcribe(self, audio: np.ndarray, language: str) -> str:
        """`audio` is mono at 16 kHz."""
        if np.abs(audio).max() < SILENCE:
            return ""  # the models make up words for silence
        with self.lock:
            if language == "en":
                text = self.english(
                    {"raw": audio, "sampling_rate": 16000},
                    return_timestamps=True,  # needed beyond 30 seconds
                    generate_kwargs={"language": "english", "task": "transcribe"},
                )["text"]
            else:
                [text] = self.hindi.transcribe(
                    [torch.from_numpy(audio)],
                    prompts="Transcribe speech to Hindi text.",
                    tokenizer=self.tokenizer,
                    max_new_tokens=400,  # the default is too short for a minute of speech
                )
        return text.strip()


class Speaker:
    """Text to speech."""

    def __init__(self, device: str):
        path = snapshot(*SOOKTAM)
        sys.path.insert(0, str(path / "src"))
        from f5_tts.api import F5TTS
        from f5_tts.infer.utils_infer import chunk_text

        self.chunk_text = chunk_text
        self.tts = F5TTS(
            model="F5TTS_v1_Base",
            ckpt_file=str(path / "sooktam.safetensors"),
            vocab_file=str(path / "vocab.txt"),
            vocoder_local_path=str(snapshot(*VOCOS)),
            device=device,
        )
        self.voice = str(path / "ref.wav")
        info = soundfile.info(self.voice)
        self.voice_seconds = info.frames / info.samplerate
        self.lock = threading.Lock()

    def speak(self, text: str, language: str) -> bytes:
        """A WAV file of the text."""
        voice_rate = len(VOICE_TEXT.encode()) / self.voice_seconds  # bytes a second
        # A little under the model's own limit, so it does not split a piece again
        limit = int(voice_rate * (22 - self.voice_seconds) * pace(text, self.voice_seconds) * 0.8)
        waves = []
        with self.lock, contextlib.redirect_stdout(io.StringIO()):  # it prints every step
            for piece in self.chunk_text(text, max_chars=limit):
                wave, rate, _ = self.tts.infer(
                    ref_file=self.voice,
                    ref_text=VOICE_TEXT,
                    gen_text=piece,
                    tokenizer="cls",
                    cls_language=LANGUAGE_NAMES[language].lower(),
                    speed=pace(piece, self.voice_seconds),
                    seed=0,  # the same text sounds the same every time
                    show_info=lambda *args: None,
                )
                waves += [wave, np.zeros(int(rate * PAUSE_SECONDS), dtype=wave.dtype)]
        out = io.BytesIO()
        soundfile.write(out, np.concatenate(waves[:-1]), rate, format="WAV", subtype="PCM_16")
        return out.getvalue()
