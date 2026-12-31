from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # Server
    PORT: int = 8000
    API_BASE_URL: str = "http://localhost:8899"
    TTS_BASE_ENDPOINT: str = "localhost"
    ASR_HOST: str = "localhost"

    # Audio
    AUDIO_SAMPLE_RATE: int = 16000
    AUDIO_CHANNELS: int = 1
    AUDIO_DIR: str = "./audio"
    TEMP_DIR: str = "./temp"

    # Unified TTS
    TTS_ENDPOINT: str = "/v1/tts"
    TTS_REF_TEXT_ENG: str = "This needs to be done according to International agreements."
    TTS_REF_TEXT_HIN: str = "कार्रवाई करने का समय अब है, इससे पहले कि इन गायब हो रहे और कीड़ों की फुसफुसाहट मौन हो जाए।"
    
    # TTS Configuration
    TTS_DEFAULT_SPEED_ENG: float = 1.0
    TTS_DEFAULT_SPEED_HIN: float = 1.0
    TTS_MIN_SPEED: float = 0.5
    TTS_MAX_SPEED: float = 2.0
    TTS_SILENCE_DURATION: float = 0.0  # Seconds
    
    # Reference Audio Base64 (Loads from files in app/ directory if available)
    TTS_REF_AUDIO_ENG_BASE64: str = ""
    TTS_REF_AUDIO_HIN_BASE64: str = ""

    def model_post_init(self, __context):
        from pathlib import Path
        base_dir = Path(__file__).parent
        
        # Load English Reference
        if not self.TTS_REF_AUDIO_ENG_BASE64 or len(self.TTS_REF_AUDIO_ENG_BASE64) < 100:
            eng_file = base_dir / "Mar_F_Eng_Day11_018.txt"
            if eng_file.exists():
                self.TTS_REF_AUDIO_ENG_BASE64 = eng_file.read_text().strip()
            else:
                # Fallback minimal header
                self.TTS_REF_AUDIO_ENG_BASE64 = "UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA="

        # Load Hindi Reference
        if not self.TTS_REF_AUDIO_HIN_BASE64 or len(self.TTS_REF_AUDIO_HIN_BASE64) < 100:
            hin_file = base_dir / "Hin_F_Agri_000.txt"
            if hin_file.exists():
                self.TTS_REF_AUDIO_HIN_BASE64 = hin_file.read_text().strip()
            else:
                # Fallback minimal header
                self.TTS_REF_AUDIO_HIN_BASE64 = "UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA="

    # English ASR
    ENG_WHISPER_ENDPOINT: str = "/predictions/whisper_asr"
    ENG_WHISPER_PORT: int = 8083

    # Hindi ASR
    HIN_WHISPER_ENDPOINT: str = "/predictions/conformer_asr"
    HIN_WHISPER_PORT: int = 8012

    class Config:
        env_file = ".env"
        extra = "ignore"


@lru_cache
def get_settings() -> Settings:
    return Settings()
