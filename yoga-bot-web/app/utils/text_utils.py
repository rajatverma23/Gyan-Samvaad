import re
from typing import Literal, TypedDict
from indic_transliteration import sanscript

LanguageCode = Literal["eng", "hin"]


class TTSSection(TypedDict):
    mainText: str
    sanskritText: str
    shouldGenerateTTS: bool


def contains_iast(text: str) -> bool:
    """Check if text contains IAST diacritics."""
    return bool(re.search(r"[āīūṛṝṅñṭḍṇśṣḥĀĪŪṚṜṄÑṬḌṆŚṢḤ]", text))


def transliterate_sanskrit(text: str, to_script: str = "devanagari") -> str:
    """Transliterate IAST to other scripts (default Devanagari)."""
    if not text or not contains_iast(text):
        return text
    try:
        return sanscript.transliterate(text, sanscript.IAST, getattr(sanscript, to_script.upper()))
    except Exception as e:
        print(f"Transliteration error: {e}")
        return text


def parse_response_for_tts(response: str, language: LanguageCode) -> TTSSection:
    """
    Split response into main text and Sanskrit text sections.
    Matches Node.js implementation markers.
    """
    sections: TTSSection = {
        "mainText": "",
        "sanskritText": "",
        "shouldGenerateTTS": False
    }

    markers = {
        "eng": {
            "sanskritLabel": "Sanskrit Text:",
            "referenceLabel": "Reference:",
            "questionsLabel": "🤔 You might also want to ask:"
        },
        "hin": {
            "sanskritLabel": "संस्कृत पाठ:",
            "referenceLabel": "संदर्भ:",
            "questionsLabel": "🤔 आप यह भी पूछ सकते हैं:"
        }
    }

    m = markers.get(language, markers["eng"])
    
    # Split by Sanskrit label
    parts = response.split(m["sanskritLabel"])
    
    if len(parts) == 1:
        sections["mainText"] = parts[0]
    else:
        sections["mainText"] = (parts[0] + "\n" + m["sanskritLabel"]).strip()
        
        sanskrit_part = parts[1]
        # Remove Reference section onwards
        if m["referenceLabel"] in sanskrit_part:
            sanskrit_part = sanskrit_part.split(m["referenceLabel"])[0]
        # Remove Questions section onwards
        if m["questionsLabel"] in sanskrit_part:
            sanskrit_part = sanskrit_part.split(m["questionsLabel"])[0]
        
        sections["sanskritText"] = sanskrit_part.strip()

    # Clean up main text from other labels if they exist
    for label in [m["referenceLabel"], m["questionsLabel"]]:
        if label in sections["mainText"]:
            sections["mainText"] = sections["mainText"].split(label)[0]
    
    sections["mainText"] = sections["mainText"].strip()
    sections["shouldGenerateTTS"] = bool(sections["mainText"] or sections["sanskritText"])
    
    return sections


def process_markdown(text: str) -> str:
# ... (rest of the file)
    """Format markdown for web display (keep ** for bold, etc.)."""
    if not text:
        return text
    # Normalize list spacing
    text = re.sub(r"^\s*[-*]\s+(.*)$", r"\n• \1\n", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*(\d+)\.\s+(.*)$", r"\n\1. \2\n", text, flags=re.MULTILINE)
    # Devanagari line breaks
    text = re.sub(r"([।॥])", r"\1\n", text)
    # Space URLs for clickability
    text = re.sub(r"(https?://[^\s]+)", r"\n\1\n", text)
    text = re.sub(r"\n\s*\n\s*\n+", "\n\n", text)
    return text.strip()


def extract_product_info(text: str, language: LanguageCode) -> tuple[list[dict], str]:
    """Extract product blocks (name, price, link, imageUrl) and remaining text."""
    patterns = {
        "eng": {
            "name": r"\*\*(.*?)\*\*",
            "price": r"Price:\s*₹?(\d+)",
            "link": r"\[Product Link\]\((.*?)\)",
            "thumbnail": r"!\[Thumbnail\]\((.*?)\)",
        },
        "hin": {
            "name": r"\*\*(.*?)\*\*",
            "price": r"कीमत:\s*₹?(\d+)",
            "link": r"\[उत्पाद लिंक\]\((.*?)\)",
            "thumbnail": r"!\[थंबनेल\]\((.*?)\)",
        },
    }
    p = patterns.get(language, patterns["eng"])
    # Combined product block: **Name** \n - Price: ... \n - [Link](...) \n - ![Thumb](...)
    product_re = re.compile(
        rf"{p['name']}\s*\n\s*-\s*{p['price']}\s*\n\s*-\s*{p['link']}\s*\n\s*-\s*{p['thumbnail']}",
        re.MULTILINE | re.DOTALL,
    )
    products = []
    last_end = 0
    for m in product_re.finditer(text):
        products.append({
            "name": m.group(1),
            "price": m.group(2),
            "link": m.group(3),
            "imageUrl": m.group(4),
        })
        last_end = m.end()
    remaining = text[last_end:].strip()
    return products, remaining


# ==================== TTS PREPROCESSING ====================

HI_MAP = {
    0: "शून्य", 1: "एक", 2: "दो", 3: "तीन", 4: "चार", 5: "पाँच", 6: "छह", 7: "सात", 8: "आठ", 9: "नौ",
    10: "दस", 11: "ग्यारह", 12: "बारह", 13: "तेरह", 14: "चौदह", 15: "पंद्रह", 16: "सोलह", 17: "सत्रह",
    18: "अठारह", 19: "उन्नीस", 20: "बीस", 21: "इक्कीस", 22: "बाईस", 23: "तेईस", 24: "चौबीस",
    25: "पच्चीस", 26: "छब्बीस", 27: "सत्ताईस", 28: "अट्ठाईस", 29: "उनतीस",
    30: "तीस", 31: "इकतीस", 32: "बत्तीस", 33: "तैंतीस", 34: "चौंतीस", 35: "पैंतीस",
    36: "छत्तीस", 37: "सैंतीस", 38: "अड़तीस", 39: "उनतालीस",
    40: "चालीस", 41: "इकतालीस", 42: "बयालीस", 43: "तैंतालीस", 44: "चवालीस",
    45: "पैंतालीस", 46: "छियालीस", 47: "सैंतालीस", 48: "अड़तालीस", 49: "उनचास",
    50: "पचास", 51: "इक्यावन", 52: "बावन", 53: "तिरेपन", 54: "चौवन", 55: "पचपन",
    56: "छप्पन", 57: "सत्तावन", 58: "अट्ठावन", 59: "उनसठ",
    60: "साठ", 61: "इकसठ", 62: "बासठ", 63: "तिरेसठ", 64: "चौंसठ",
    65: "पैंसठ", 66: "छियासठ", 67: "सड़सठ", 68: "अड़सठ", 69: "उनहत्तर",
    70: "सत्तर", 71: "इकहत्तर", 72: "बहत्तर", 73: "तिहत्तर", 74: "चौहत्तर",
    75: "पचहत्तर", 76: "छिहत्तर", 77: "सतहत्तर", 78: "अठहत्तर", 79: "उनासी",
    80: "अस्सी", 81: "इक्यासी", 82: "बयासी", 83: "तिरासी", 84: "चौरासी",
    85: "पचासी", 86: "छियासी", 87: "सत्तासी", 88: "अठासी", 89: "नवासी",
    90: "नब्बे", 91: "इक्यानवे", 92: "बानवे", 93: "तिरानवे", 94: "चौरानवे",
    95: "पचानवे", 96: "छियानवे", 97: "सत्तानवे", 98: "अट्ठानवे", 99: "निन्यानवे",
}

EN_ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
EN_TEENS = ["ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen",
            "nineteen"]
EN_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]


def _english_number(n: int) -> str:
    if 2000 <= n <= 2099:
        first = n // 100
        last = n % 100
        return _english_number(first) + (" " + _english_number(last) if last else "")
    if n < 10:
        return EN_ONES[n]
    if n < 20:
        return EN_TEENS[n - 10]
    if n < 100:
        return EN_TENS[n // 10] + (" " + EN_ONES[n % 10] if n % 10 else "")
    if n < 1000:
        return EN_ONES[n // 100] + " hundred" + (" " + _english_number(n % 100) if n % 100 else "")
    return str(n)


def _hindi_number(n: int) -> str:
    if n < 100:
        return HI_MAP.get(n, str(n))
    if n < 1000:
        hundreds = n // 100
        remainder = n % 100
        return HI_MAP.get(hundreds, str(hundreds)) + " सौ" + (" " + _hindi_number(remainder) if remainder else "")
    return str(n)


def convert_numbers_to_words(text: str, language: LanguageCode) -> str:
    if not text:
        return text

    def replace(match):
        pre, num, post = match.groups()
        n = int(num)
        word = _hindi_number(n) if language == "hin" else _english_number(n)
        return f"{pre}{word}{post}"

    return re.sub(r"(\s*)\b(\d+)\b(\s*)", replace, text)


def expand_abbreviations(text: str, language: LanguageCode) -> str:
    if not text:
        return ""
    
    abbreviations = {
        "hin": {
             r"डॉ\.": "डॉक्टर",
             r"श्री": "श्रीमान",
             r"कि\.मी\.": "किलोमीटर",
             r"कि\.ग्रा\.": "किलोग्राम",
        },
        "eng": {
            r"Dr\.": "Doctor",
            r"Mr\.": "Mister",
            r"Mrs\.": "Misses",
            r"km": "kilometers",
            r"kg": "kilograms",
        }
    }
    
    for abbr, full in abbreviations.get(language, {}).items():
        text = re.sub(rf"\b{abbr}\b", full, text, flags=re.IGNORECASE)
        
    return text


def remove_emojis(text: str) -> str:
    if not text:
        return text
    # Unicode blocks for emojis and symbols
    return re.sub(
        r"[\U0001F600-\U0001F64F\U0001F300-\U0001F5FF\U0001F680-\U0001F6FF\U0001F700-\U0001F77F"
        r"\U0001F780-\U0001F7FF\U0001F800-\U0001F8FF\U0001F900-\U0001F9FF\U0001FA00-\U0001FAFF"
        r"\u2600-\u26FF\u2700-\u27BF]",
        "",
        text,
    )


def preprocess_text_for_tts(text: str, language: LanguageCode) -> str:
    if not text:
        return ""
    
    cleaned_text = remove_emojis(text)
    
    # Remove URLs
    cleaned_text = re.sub(r"https?://[^\s]+", "", cleaned_text)
    cleaned_text = re.sub(r"www\.[^\s]+", "", cleaned_text)
    cleaned_text = cleaned_text.replace("-", " ")
    
    # Remove markdown code
    cleaned_text = re.sub(r"```[\s\S]*?```", "", cleaned_text)
    cleaned_text = re.sub(r"`[^`]+`", "", cleaned_text)
    
    # Remove markdown formatting
    cleaned_text = re.sub(r"\*\*(.*?)\*\*", r"\1", cleaned_text)
    cleaned_text = re.sub(r"\*(.*?)\*", r"\1", cleaned_text)
    cleaned_text = re.sub(r"__(.*?)__", r"\1", cleaned_text)
    cleaned_text = re.sub(r"_(.*?)_", r"\1", cleaned_text)
    cleaned_text = re.sub(r"~~(.*?)~~", r"\1", cleaned_text)
    
    # Remove references [1], [source]
    cleaned_text = re.sub(r"\[\d+\]", "", cleaned_text)
    cleaned_text = re.sub(r"\[[^\]]+\]", "", cleaned_text)
    
    # Remove headers, bullets
    cleaned_text = re.sub(r"^#{1,6}\s+", "", cleaned_text, flags=re.MULTILINE)
    cleaned_text = re.sub(r"^\s*[-*+]\s+", "", cleaned_text, flags=re.MULTILINE)
    cleaned_text = re.sub(r"^\s*\d+\.\s+", "", cleaned_text, flags=re.MULTILINE)
    
    # Remove brackets/quotes
    for char in "()[]{}'\"":
        cleaned_text = cleaned_text.replace(char, " ")
        
    cleaned_text = cleaned_text.replace("Type M for Main Menu", "")
    
    if language == "hin":
        # Hindi specific cleaning
        # Remove all brackets and parentheses with their content
        cleaned_text = re.sub(r"\([^)]*\)", "", cleaned_text)
        cleaned_text = re.sub(r"\[[^\]]*\]", "", cleaned_text)
        cleaned_text = re.sub(r"\{[^}]*\}", "", cleaned_text)
        cleaned_text = re.sub(r"⟨[^⟩]*⟩", "", cleaned_text)
        cleaned_text = re.sub(r"⟪[^⟫]*⟫", "", cleaned_text)
        
        replacements = {
            "1.": "पहला ", "2.": "दूसरा ", "3.": "तीसरा ", "4.": "चौथा ", "5.": "पाँचवाँ ",
            "6.": "छठा ", "7.": "सातवाँ ", "8.": "आठवाँ ", "9.": "नौवाँ ", "10.": "दसवाँ ",
            "१.": "पहला ", "२.": "दूसरा ", "३.": "तीसरा ", "४.": "चौथा ", "५.": "पाँचवाँ ",
            "६.": "छठा ", "७.": "सातवाँ ", "८.": "आठवाँ ", "९.": "नौवाँ ", "१०.": "दसवाँ ",
            "Sanskrit Text:": "\nसंस्कृत पाठ:",
            "Sanskrit Text :": "\nसंस्कृत पाठ:",
            "संस्कृत पाठ:": "\nसंस्कृत पाठ:",
        }
        for k, v in replacements.items():
            cleaned_text = cleaned_text.replace(k, v)
            
        cleaned_text = re.sub(r"[-–—]", " ", cleaned_text)
        # Remove extra punctuation
        cleaned_text = re.sub(r"[\":;!?@#$%^&*_+=<>{}[\]\\|`~]", "", cleaned_text)
        cleaned_text = re.sub(r"[''\"""]", "", cleaned_text)
        cleaned_text = re.sub(r"\.{2,}", ".", cleaned_text)
        # Remove standalone numbers without context
        cleaned_text = re.sub(r"\b\d+\b", "", cleaned_text)
        cleaned_text = cleaned_text.replace("संदर्भ:", " ")
        
    else:
        # English specific cleaning
        replacements = {
            "1.": "First ", "2.": "Second ", "3.": "Third ", "4.": "Fourth ", "5.": "Fifth ",
            "6.": "Sixth ", "7.": "Seventh ", "8.": "Eighth ", "9.": "Ninth ", "10.": "Tenth ",
            "Yogasana": "Yoga aasan", "Yoga asana": "Yoga asan",
            "wheat": "weet", "breathe": "breath",
            "Sanskrit Text:": "\nSanskrit Text:",
            "References:": "", "Reference:": "", "REFERENCES:": "", "REFERENCE:": "",
            "UN": "U N"
        }
        for k, v in replacements.items():
            cleaned_text = cleaned_text.replace(k, v)
            
        cleaned_text = re.sub(r"[#@$%^&*_+=<>{}[\]\\|`~]", "", cleaned_text)
        cleaned_text = re.sub(r"\s+", " ", cleaned_text)
        
    # Expand abbreviations
    cleaned_text = expand_abbreviations(cleaned_text, language)

    # Fix stuck dates (e.g., "May2023" -> "May 2023")
    cleaned_text = re.sub(r"([a-zA-Z])(\d+)", r"\1 \2", cleaned_text)
    cleaned_text = re.sub(r"(\d+)([a-zA-Z])", r"\1 \2", cleaned_text)

    # Convert numbers to words
    cleaned_text = convert_numbers_to_words(cleaned_text, language)
    
    return re.sub(r"\s+", " ", cleaned_text).strip()

