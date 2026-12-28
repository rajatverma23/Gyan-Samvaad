"""Compare the embedding models on questions whose right answer is known.

    python -m tools.compare_embeddings

Import with each model first (python -m app.importer --models ...). The questions are in
compare_questions.csv: `expected` holds the entries that count as right, separated by spaces,
and is empty for questions the site should not answer. Add your own rows and run it again.
"""

import argparse
import csv
import statistics
import time
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_engine
from app.embeddings import SPECS, Embedder
from app.models import Embedding, Entry

QUESTIONS = Path(__file__).with_name("compare_questions.csv")


def read_questions(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return [{**row, "expected": set(row["expected"].split())} for row in csv.DictReader(f)]


def nearest(session: Session, model: str, vector: list[float], k: int = 3) -> list[tuple[str, float]]:
    """The k closest entries as (external id, similarity), searching both languages."""
    distance = func.min(Embedding.embedding.cosine_distance(vector))
    rows = session.execute(
        select(Entry.external_id, distance)
        .join(Embedding, Embedding.entry_id == Entry.id)
        .where(Embedding.model == model, Entry.active)
        .group_by(Entry.id)
        .order_by(distance, Entry.id)
        .limit(k)
    )
    return [(external_id, 1 - d) for external_id, d in rows]


def best_threshold(results: list[tuple[float, bool]]) -> tuple[float, int]:
    """The threshold with most right decisions: answer when the top match is right, else stay silent.

    `results` holds (top score, is the top match right). Returns (threshold, right decisions).
    """
    scores = sorted({score for score, _ in results})
    between = [(a + b) / 2 for a, b in zip(scores, scores[1:])]
    candidates = [scores[0] - 0.01, *between, scores[-1] + 0.01]
    right = {t: sum((score >= t) == good for score, good in results) for t in candidates}
    best = max(right.values())
    tied = [t for t in candidates if right[t] == best]
    return tied[len(tied) // 2], best


def compare(session: Session, embedder: Embedder, questions: list[dict]) -> dict:
    embedder.embed_queries([questions[0]["question"]])  # load the model before timing
    found, seconds = [], []
    for q in questions:
        start = time.perf_counter()
        [vector] = embedder.embed_queries([q["question"]])
        seconds.append(time.perf_counter() - start)
        top = nearest(session, embedder.name, vector)
        if not top:
            raise SystemExit(f"No vectors for {embedder.name}. Run: python -m app.importer --models {embedder.name}")
        found.append({**q, "top": top})
    return {"found": found, "seconds": statistics.median(seconds)}


def report(name: str, result: dict, threshold: float) -> None:
    found = result["found"]
    known = [q for q in found if q["expected"]]
    unknown = [q for q in found if not q["expected"]]
    print(f"\n=== {name}  (one question takes {result['seconds'] * 1000:.0f} ms)")
    for language in ("en", "hi"):
        rows = [q for q in known if q["language"] == language]
        first = sum(q["top"][0][0] in q["expected"] for q in rows)
        three = sum(any(i in q["expected"] for i, _ in q["top"]) for q in rows)
        print(f"  {language}: right entry first {first}/{len(rows)}, in top three {three}/{len(rows)}")

    right = [q["top"][0][1] for q in known if q["top"][0][0] in q["expected"]]
    other = [q["top"][0][1] for q in unknown]
    if right:
        print(f"  scores of right matches:     lowest {min(right):.2f}, middle {statistics.median(right):.2f}")
    if other:
        print(f"  scores of unrelated matches: highest {max(other):.2f}, middle {statistics.median(other):.2f}")
    results = [(q["top"][0][1], q["top"][0][0] in q["expected"]) for q in found]
    best, count = best_threshold(results)
    at_now = sum((score >= threshold) == good for score, good in results)
    print(f"  right decisions: {at_now}/{len(found)} at {threshold:.2f}, {count}/{len(found)} at {best:.2f} (best)")
    for q in found:
        entry, score = q["top"][0]
        if q["expected"] and entry not in q["expected"]:
            print(f"    missed: {q['question']}  ->  {entry} ({score:.2f})")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--models", nargs="+", default=list(SPECS))
    parser.add_argument("--questions", type=Path, default=QUESTIONS)
    args = parser.parse_args()

    questions = read_questions(args.questions)
    threshold = get_settings().similarity_threshold
    with Session(get_engine()) as session:
        for name in args.models:
            report(name, compare(session, Embedder(name), questions), threshold)


if __name__ == "__main__":
    main()
