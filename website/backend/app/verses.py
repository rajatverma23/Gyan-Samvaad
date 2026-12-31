"""Recognise a request for a numbered verse, such as "the 30th shloka" or "पतंजलि का बारहवाँ सूत्र".

Embeddings tell numbers apart badly, so these are looked up by number.
"""

import re
import unicodedata


def normalise(text: str) -> str:
    return unicodedata.normalize("NFC", text.lower()).replace("ँ", "ं").replace("ṭ", "t").replace("ū", "u")


def numbered(words: str, start: int = 1) -> dict[str, int]:
    return {normalise(word): number for number, word in enumerate(words.split(), start)}


ENGLISH = numbered(
    "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth "
    "fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth"
)
for tens, (cardinal, ordinal) in enumerate(
    [("twenty", "twentieth"), ("thirty", "thirtieth"), ("forty", "fortieth"), ("fifty", "fiftieth"),
     ("sixty", "sixtieth"), ("seventy", "seventieth"), ("eighty", "eightieth"), ("ninety", "ninetieth")], 2
):
    ENGLISH[ordinal] = tens * 10
    ENGLISH.update({f"{cardinal}-{word}": tens * 10 + n for word, n in list(ENGLISH.items())[:9]})
ENGLISH["hundredth"] = 100

# Hindi: पहला … छठा are irregular, the others are the number word with वाँ
HINDI = numbered("पहला दूसरा तीसरा चौथा")
HINDI.update({normalise(w): 6 for w in ("छठा", "छठवाँ")})
HINDI_STEMS = numbered(
    "पांच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस इक्कीस बाईस तेईस "
    "चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस "
    "उनतालीस चालीस इकतालीस बयालीस तैंतालीस चवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास इक्यावन "
    "बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ "
    "उनहत्तर सत्तर",
    start=5,
)
HINDI.update({stem + normalise("वाँ"): n for stem, n in HINDI_STEMS.items() if n != 6})
HINDI.update({normalise(w): n for w, n in (("अस्सीवाँ", 80), ("नब्बेवाँ", 90), ("सौवाँ", 100))})

# Sanskrit ordinals, used in the stored Hindi questions about shlokas
SANSKRIT = numbered(
    "प्रथम द्वितीय तृतीय चतुर्थ पंचम षष्ठ सप्तम अष्टम नवम दशम एकादश द्वादश त्रयोदश चतुर्दश पंचदश षोडश "
    "सप्तदश अष्टादश नवदश विंशतिम एकविंशतिम द्वाविंशतिम त्रयोविंशतिम चतुर्विंशतिम पंचविंशतिम षड्विंशतिम "
    "सप्तविंशतिम अष्टाविंशतिम नवविंशतिम त्रिंशत्तम एकत्रिंशत्तम द्वात्रिंशत्तम त्रयस्त्रिंशत्तम चतुस्त्रिंशत्तम "
    "पंचत्रिंशत्तम षट्त्रिंशत्तम सप्तत्रिंशत्तम अष्टत्रिंशत्तम नवत्रिंशत्तम चत्वारिंशत्तम एकचत्वारिंशत्तम "
    "द्विचत्वारिंशत्तम त्रिचत्वारिंशत्तम चतुश्चत्वारिंशत्तम पंचचत्वारिंशत्तम षट्चत्वारिंशत्तम सप्तचत्वारिंशत्तम "
    "अष्टचत्वारिंशत्तम नवचत्वारिंशत्तम पञ्चाशत्तम एकपञ्चाशत्तम द्विपञ्चाशत्तम त्रिपञ्चाशत्तम चतुर्पञ्चाशत्तम "
    "पंचपञ्चाशत्तम षट्पञ्चाशत्तम सप्तपञ्चाशत्तम अष्टपञ्चाशत्तम नवपञ्चाशत्तम षष्टितम एकषष्टितम द्विषष्टितम "
    "त्रिषष्टितम चतुष्षष्टितम पंचषष्टितम षट्षष्टितम सप्तषष्टितम अष्टषष्टितम नवषष्टितम सप्ततितम"
)
ORDINALS = {**ENGLISH, **HINDI, **SANSKRIT}

# Singular only: "196 sutras" is a count, not a request
SHLOKA = {normalise(w) for w in ("shloka", "sloka", "श्लोक")}
SUTRA = {normalise(w) for w in ("sutra", "सूत्र")}
VERSE = {"verse"}
CHAPTER = {normalise(w) for w in ("chapter", "pada", "अध्याय", "पाद")}
NUMBER_WORDS = {normalise(w) for w in ("number", "no", "संख्या", "क्रमांक", "नंबर")}
# What may follow "shloka 30"; anything else ("sutra 8 limbs") is not a verse number
AFTER_NUMBER = {
    normalise(w) for w in (
        "of in from please says explain meaning क्या का की के में बताइए बताओ बताएं सुनाइए सुनाओ समझाइए कहता"
    ).split()
}
TOKEN = re.compile(r"\d+\.\d+|[0-9A-Za-zऀ-ॣ०-ॿ]+(?:-[A-Za-z]+)*")


def ordinal(tokens: list[str], end: int) -> int | None:
    """The ordinal that ends just before tokens[end]: "30th", "30वें", "thirty first", "बारहवें"."""
    if end == 0:
        return None
    word = tokens[end - 1]
    if match := re.fullmatch(rf"(\d+)(?:st|nd|rd|th|{normalise('वाँ')}|{normalise('वें')}|वे|वा)", word):
        return int(match[1])
    if end > 1 and (compound := f"{tokens[end - 2]}-{word}") in ENGLISH:
        return ENGLISH[compound]
    # वें, वीं and similar forms of the same ordinal
    base = re.sub(rf"(?:{normalise('वें')}|वे|{normalise('वीं')}|वी)$", normalise("वाँ"), word)
    base = {"पहले": "पहला", "पहली": "पहला", "दूसरे": "दूसरा", "दूसरी": "दूसरा",
            "तीसरे": "तीसरा", "तीसरी": "तीसरा", "चौथे": "चौथा", "चौथी": "चौथा",
            "छठे": "छठा", "छठी": "छठा"}.get(base, base)
    return ORDINALS.get(base)


def number_after(tokens: list[str], start: int) -> str | None:
    """The number in "shloka 30", "sutra number 1.12"."""
    said_number = start < len(tokens) and tokens[start] in NUMBER_WORDS
    if said_number:
        start += 1
    if start >= len(tokens) or not re.fullmatch(r"\d+(\.\d+)?", tokens[start]):
        return None
    if not said_number and start + 1 < len(tokens) and tokens[start + 1] not in AFTER_NUMBER:
        return None
    return ".".join(str(int(part)) for part in tokens[start].split("."))


def chapter_of(tokens: list[str]) -> int | None:
    for i, token in enumerate(tokens):
        if token in CHAPTER:
            if number := ordinal(tokens, i):
                return number
            after = number_after(tokens, i + 1) if i + 1 < len(tokens) else None
            if after and "." not in after:
                return int(after)
            if i + 1 < len(tokens) and tokens[i + 1].isdigit():
                return int(tokens[i + 1])
    return None


def parse_verse_request(text: str) -> tuple[str, str] | None:
    """(book code, verse as stored: "30" or "1.12"), or None if no numbered verse is asked for."""
    tokens = TOKEN.findall(normalise(text))
    joined = " ".join(tokens)
    named = None
    if "patanjali" in joined or "पतंजलि" in joined:
        named = "patanjali"
    elif "hatha" in joined or "pradipika" in joined or "हठ" in joined:
        named = "hatha"

    for i, token in enumerate(tokens):
        if token not in SHLOKA | SUTRA | VERSE:
            continue
        number = ordinal(tokens, i)
        verse = str(number) if number else number_after(tokens, i + 1)
        if not verse:
            continue
        book = named or ("hatha" if token in SHLOKA else "patanjali" if token in SUTRA else None)
        if not book:
            continue
        if "." not in verse:
            chapter = chapter_of(tokens)
            # Patanjali verses are stored as chapter.verse; the Haṭha ones are all from chapter 1
            if book == "patanjali":
                verse = f"{chapter or 1}.{verse}"
            elif chapter and chapter != 1:
                verse = f"{chapter}.{verse}"
        return book, verse
    return None
