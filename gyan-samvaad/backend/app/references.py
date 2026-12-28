"""Split a reference string into its link, page and verse, and say if the link is usable.

A reference looks like
"https://gyanbharatam.com/manuscript/view?id=<uuid> Page Number: 7 Sutra Number: 34".
"""

import re
from dataclasses import dataclass

UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
URL = re.compile(r"https?://\S+")
NUMBER = r"(\d+(?:[.-]\d+)*)"  # 7, 1.12 or 28-29; a lone "-" means none
PAGE = re.compile(rf"Page Number:\s*{NUMBER}")
VERSE = re.compile(rf"(?:Sutra|Shloka) Number:\s*{NUMBER}")


@dataclass(frozen=True)
class Reference:
    url: str | None
    page: str | None
    verse: str | None
    problem: str | None  # none when the link is usable


def link_problem(link: str) -> str | None:
    if not link:
        return "no link"
    if not URL.fullmatch(link) or ("id=" in link and not re.search(rf"id={UUID}(?![0-9a-f-])", link)):
        return "broken link"
    return None


def parse_reference(text: str, link: str = "", page: str = "", verse: str = "") -> Reference:
    """`link`, `page` and `verse` are corrections; each one given replaces what `text` says."""
    found_link = URL.search(text)
    found_page = PAGE.search(text)
    found_verse = VERSE.search(text)
    url = link.strip() or (found_link[0] if found_link else "")
    problem = link_problem(url)
    return Reference(
        url=None if problem else url,
        page=page.strip() or (found_page[1] if found_page else None),
        verse=verse.strip() or (found_verse[1] if found_verse else None),
        problem=problem,
    )
