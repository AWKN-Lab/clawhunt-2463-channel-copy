"""Ratings completeness gate for S5-OPS-028.

Enforces, for scoring/ratings.csv against scoring/rubric.json and the
8 activity inputs:
  - every score is an integer in 1..5;
  - the key (output_id x channel x dimension x rater) is unique;
  - coverage is complete: 352 rows, and the key set equals exactly the
    expected set (8 activities x 4 channels x rubric dimensions x
    rater-A/rater-B) -- no missing rows, no extra rows.

Run: python3 scripts/check_ratings.py [--root .]
Exit 0 only when all three checks pass; prints RATINGS CHECK: PASS/FAIL.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

RATERS = ("rater-A", "rater-B")
CHANNELS = ("wechat", "xiaohongshu", "community", "notice")
# Fixed coverage requirement (verdict round 2, M15): the ratings file must
# always contain exactly 352 rows. This constant is NOT derived from the
# input row count; a file with fewer or more rows fails even if its key
# set happens to match the rubric-derived expectation.
EXPECTED_ROWS = 352


def expected_keys(root):
    root = Path(root)
    rubric = json.loads((root / "scoring" / "rubric.json").read_text(encoding="utf-8"))
    inputs_dir = root / "evals" / "ops" / "channel_copy" / "inputs"
    expected = set()
    for path in sorted(inputs_dir.glob("*.json")):
        activity = json.loads(path.read_text(encoding="utf-8"))
        for channel in CHANNELS:
            for dim in rubric["channels"][channel]["dimensions"]:
                for rater in RATERS:
                    expected.add(("%s-%s" % (activity["id"], channel),
                                  channel, dim, rater))
    return expected


def check_ratings(root):
    """Return {ok, errors, total_rows, expected_rows}."""
    root = Path(root)
    errors = []
    expected = expected_keys(root)
    rows = []
    with open(root / "scoring" / "ratings.csv", encoding="utf-8") as f:
        for i, row in enumerate(csv.DictReader(f), start=2):
            rows.append(row)
            try:
                score = int(row["score"])
            except (ValueError, TypeError):
                errors.append("line %d: score not an integer: %r"
                              % (i, row.get("score")))
                continue
            if not 1 <= score <= 5:
                errors.append("line %d: score out of range 1-5: %d"
                              % (i, score))
    seen = {}
    for row in rows:
        key = (row["output_id"], row["channel"], row["dimension"], row["rater"])
        if key in seen:
            errors.append("duplicate key: %s" % (key,))
        else:
            seen[key] = True
    actual = set(seen)
    missing = expected - actual
    extra = actual - expected
    if missing:
        errors.append("missing %d rating rows, e.g. %s"
                      % (len(missing), sorted(missing)[:3]))
    if extra:
        errors.append("extra %d rating rows, e.g. %s"
                      % (len(extra), sorted(extra)[:3]))
    if len(expected) != EXPECTED_ROWS:
        errors.append("expected rows %d != fixed requirement %d"
                      % (len(expected), EXPECTED_ROWS))
    if len(rows) != EXPECTED_ROWS:
        errors.append("rows %d != fixed requirement %d"
                      % (len(rows), EXPECTED_ROWS))
    return {"ok": not errors, "errors": errors,
            "total_rows": len(rows), "expected_rows": len(expected)}


def main(argv):
    root = Path(argv[1]) if len(argv) > 1 else Path(".")
    result = check_ratings(root)
    print("rows: %d (expected %d)"
          % (result["total_rows"], result["expected_rows"]))
    for err in result["errors"]:
        print("FAIL: %s" % err)
    print("RATINGS CHECK: %s" % ("PASS" if result["ok"] else "FAIL"))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
