"""Turn an answer into the text that is read aloud: no links or symbols, numbers as words."""

import re
import unicodedata

HINDI = """शून्य एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस
बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस
सैंतीस अड़तीस उनतालीस चालीस इकतालीस बयालीस तैंतालीस चवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास
इक्यावन बावन तिरेपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ इकसठ बासठ तिरेसठ चौंसठ पैंसठ छियासठ सड़सठ
अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उनासी अस्सी इक्यासी बयासी
तिरासी चौरासी पचासी छियासी सत्तासी अठासी नवासी नब्बे इक्यानवे बानवे तिरानवे चौरानवे पचानवे छियानवे सत्तानवे
अट्ठानवे निन्यानवे""".split()
ONES = """zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen
sixteen seventeen eighteen nineteen""".split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
ORDINALS = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth",
            "nine": "ninth", "twelve": "twelfth"}
NUMBER = re.compile(r"(\d+(?:\.\d+)*)(st\b|nd\b|rd\b|th\b)?")  # 7, 1.12, 30th; a Hindi ending such as वाँ stays on
# Romanised Sanskrit, as English speakers would read it
ROMAN = str.maketrans({"ś": "sh", "ṣ": "sh", "Ś": "Sh", "Ṣ": "Sh", "ṛ": "ri", "Ṛ": "Ri"})


def _english(n: int) -> str:
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + (f" {ONES[n % 10]}" if n % 10 else "")
    for size, name in ((1000, "thousand"), (100, "hundred")):
        if n >= size:
            return f"{_english(n // size)} {name}" + (f" {_english(n % size)}" if n % size else "")


def _hindi(n: int) -> str:
    if n < 100:
        return HINDI[n]
    for size, name in ((1000, "हज़ार"), (100, "सौ")):
        if n >= size:
            return f"{_hindi(n // size)} {name}" + (f" {_hindi(n % size)}" if n % size else "")


def _ordinal(words: str) -> str:
    head, _, last = words.rpartition(" ")
    last = ORDINALS.get(last) or (f"{last[:-1]}ieth" if last.endswith("y") else f"{last}th")
    return f"{head} {last}".strip()


def number_words(text: str, language: str) -> str:
    say, point = (_hindi, "दशमलव") if language == "hi" else (_english, "point")

    def one(digits: str) -> str:
        n = int(digits)  # reads Devanagari digits too
        return say(n) if n < 100_000 else " ".join(say(int(d)) for d in digits)

    def replace(match):
        words = f" {point} ".join(one(part) for part in match[1].split("."))
        return _ordinal(words) if match[2] else words

    return NUMBER.sub(replace, text)


def clean(text: str, language: str) -> str:
    text = re.sub(r"\(?(https?://|www\.)\S+", " ", text)
    text = re.sub(r"(?m)^\s*(#+|[-*•]|\d+[.)])\s+", "", text)  # headings and list marks
    text = "".join(" " if unicodedata.category(c) in ("So", "Sk") or c in '*_`#|~<>[]{}()"“”' else c for c in text)
    if language == "en":
        decomposed = unicodedata.normalize("NFD", text.translate(ROMAN))
        # Drop accents from Latin letters only: Devanagari vowel signs are marks too
        text = unicodedata.normalize("NFC", re.sub(r"(?<=[A-Za-z])[\u0300-\u036f]+", "", decomposed))
    text = re.sub(r"[।॥]+", ".", text)  # the model splits long text at full stops
    text = re.sub(r"(?<=\d)\s*[-–]\s*(?=\d)", " से " if language == "hi" else " to ", text)
    text = re.sub(r"[-–—]", " ", number_words(text, language))
    return re.sub(r"\s+([.,;:!?])", r"\1", " ".join(text.split()))


def spoken_text(answer: str, sanskrit: str | None, language: str) -> str:
    """The answer, then the verse it quotes."""
    parts = [clean(answer, language)]
    if sanskrit:
        verse = clean(sanskrit, "hi")
        parts[0] = parts[0].rstrip(".") + "."
        parts.append(verse)
    return " ".join(p for p in parts if p)
