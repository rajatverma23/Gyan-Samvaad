"""List the Haṭha Yoga entries with broken references, for correction by hand.

    python3 app/tools/export_bad_references.py

Run it again after the data is corrected: it lists only what is still broken,
and keeps anything already typed into the corrected_ columns.
"""

import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
DATA = APP / "yoga_models" / "yoga_rag_app_no_mongo_ii_eng_hin_latest" / "data" / "HathaYogaPradipika.jsonl"
# The website imports its own copy, website/data/hatha_references_to_fix.csv
OUTPUT = Path(__file__).resolve().parent / "hatha_references_to_fix.csv"

UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
PATANJALI_ID = "2d6a454c-ee2c-4ee8-8093-e98e392ccb2e"
# Opened in a browser and seen to be the Haṭha Yoga book (28 December 2026).
CONFIRMED_LINK = "https://gyanbharatam.com/manuscript/view?id=9f06fbc7-3682-4966-8d7c-8fb86aaa0275"

CORRECTED = ["corrected_link", "corrected_page", "corrected_shloka"]
COLUMNS = ["id", "problem", "question", "hindi_question", "answer", "sanskrit", "current_reference", *CORRECTED]


def find_problem(reference):
    """Return (problem, suggested link), or None if the reference is usable."""
    if "http" not in reference:
        return "no link", ""
    spaced = re.search(r"(https?://\S*id=[0-9a-f]{8}-[0-9a-f]{4}) ([0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", reference)
    if spaced:
        repaired = f"{spaced[1]}-{spaced[2]}"
        return "space in link ID", repaired if repaired == CONFIRMED_LINK else ""
    if PATANJALI_ID in reference:
        return "has the Patanjali link: entry may belong to Patanjali", ""
    if not re.search(rf"id={UUID}(?![0-9a-f-])", reference):
        return "incomplete link ID", ""
    if not re.search(r"Page Number:\s*\d", reference):
        return "no page number", ""
    return None


def read_typed(output):
    """Corrections already entered in an earlier export, by id."""
    if not output.exists():
        return {}
    with open(output, encoding="utf-8-sig", newline="") as f:
        return {row["id"]: {c: row[c] for c in CORRECTED if row.get(c)} for row in csv.DictReader(f)}


def export(data=DATA, output=OUTPUT):
    typed = read_typed(output)
    rows = []
    with open(data, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            entry = json.loads(line)
            reference = entry.get("Reference", "")
            found = find_problem(reference)
            if not found:
                continue
            problem, suggested = found
            rows.append({
                "id": str(entry.get("id")),
                "problem": problem,
                "question": entry.get("Question", ""),
                "hindi_question": entry.get("Hindi_Question", ""),
                "answer": entry.get("Answer", ""),
                "sanskrit": entry.get("Sanskrit", ""),
                "current_reference": reference.strip(),
                "corrected_link": suggested,
                "corrected_page": "",
                "corrected_shloka": "",
                **typed.get(str(entry.get("id")), {}),
            })

    # utf-8-sig so that Excel shows Devanagari correctly
    with open(output, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    rows = export(args.data, args.output)
    print(f"{len(rows)} entries written to {args.output}")
    for problem, count in Counter(r["problem"] for r in rows).most_common():
        print(f"  {count:4d}  {problem}")
