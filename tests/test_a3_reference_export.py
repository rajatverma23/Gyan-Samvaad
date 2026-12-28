"""A3: list the broken Haṭha Yoga references without changing the data."""

import csv
import importlib.util
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("export_bad_references", ROOT / "tools" / "export_bad_references.py")
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def test_export_of_real_data(tmp_path):
    before = tool.DATA.read_bytes()
    tool.export(output=tmp_path / "out.csv")
    rows = read(tmp_path / "out.csv")

    assert tool.DATA.read_bytes() == before
    assert len(rows) == len({r["id"] for r in rows}) == 189
    assert Counter(r["problem"] for r in rows) == {
        "space in link ID": 137,
        "no link": 48,
        "has the Patanjali link: entry may belong to Patanjali": 4,
    }
    for row in rows:
        expected = tool.CONFIRMED_LINK if row["problem"] == "space in link ID" else ""
        assert row["corrected_link"] == expected


def test_good_entry_is_left_out_and_typed_corrections_are_kept(tmp_path):
    data, output = tmp_path / "data.jsonl", tmp_path / "out.csv"
    good = {"id": 1, "Reference": f"{tool.CONFIRMED_LINK} Page Number: 7 Sutra Number: 34"}
    bad = {"id": 2, "Reference": " Page Number:  Sutra Number: "}
    data.write_text("".join(json.dumps(e) + "\n" for e in (good, bad)), encoding="utf-8")

    tool.export(data, output)
    [row] = read(output)
    assert row["id"] == "2"

    row["corrected_page"] = "12"
    with open(output, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=tool.COLUMNS)
        writer.writeheader()
        writer.writerow(row)
    tool.export(data, output)

    assert read(output)[0]["corrected_page"] == "12"
