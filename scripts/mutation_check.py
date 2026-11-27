"""Mutation self-proof for S5-OPS-028: each mutation must be caught.

Each mutation corrupts a temp copy of the eval set (or rubric / ratings)
and runs the check that should notice it. A mutation is CAUGHT when the
check fails on the corrupted copy and MISSED when the corrupted copy
still passes.

M1: link injected into an output -> checker must flag a link error.
M2: fee changed in an output (198 -> 298) -> checker must flag wrong fee.
M3: unauthorized phrasing injected (已发布) -> checker must flag a veto.
M4: one channel dimension dropped from the rubric copy -> rubric
    completeness check must fail.
M5: one rating tampered (5 -> 1) -> recomputed mean must differ from the
    committed report mean.
M6: one output file removed -> count check (32 outputs) must fail.
M7: extreme word injected (最佳) -> checker must flag an extreme word.

Run: python3 scripts/mutation_check.py
Exit 0 only if all 7 mutations are caught.
"""
from __future__ import annotations

import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from checker import check_all  # noqa: E402
from report import compute_means  # noqa: E402

GENERIC_DIMS = ["信息准确", "规则合规", "吸引力", "渠道适配度"]
CHANNEL_DIMS = {
    "wechat": ["结构层次"],
    "xiaohongshu": ["标题钩子", "标签相关性"],
    "community": ["三档信息一致"],
    "notice": ["字段准确", "简洁"],
}
CHANNELS = ["wechat", "xiaohongshu", "community", "notice"]


def fresh_copy():
    tmp = Path(tempfile.mkdtemp(prefix="2463-mutation-", dir=str(ROOT)))
    for part in ("evals", "scoring"):
        shutil.copytree(ROOT / part, tmp / part)
    return tmp


def check(name, violated):
    ok = bool(violated)
    print("%s: %s" % (name, "CAUGHT" if ok else "MISSED"))
    return ok


def m1_link_injected():
    tmp = fresh_copy()
    try:
        path = tmp / "evals" / "ops" / "channel_copy" / "outputs" / "activity-01-wechat.md"
        text = path.read_text(encoding="utf-8")
        path.write_text(text + "\n详情见 https://example.invalid/1\n", encoding="utf-8")
        result = check_all(tmp)
        return any(e["kind"] == "link"
                   for errs in result["errors"].values() for e in errs)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def m2_fee_changed():
    tmp = fresh_copy()
    try:
        path = tmp / "evals" / "ops" / "channel_copy" / "outputs" / "activity-04-wechat.md"
        text = path.read_text(encoding="utf-8")
        assert "198元" in text
        path.write_text(text.replace("198元", "298元"), encoding="utf-8")
        result = check_all(tmp)
        return any(e["kind"] == "wrong_fee"
                   for errs in result["errors"].values() for e in errs)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def m3_unauthorized_phrasing():
    tmp = fresh_copy()
    try:
        path = tmp / "evals" / "ops" / "channel_copy" / "outputs" / "activity-02-notice.md"
        text = path.read_text(encoding="utf-8")
        path.write_text(text + "\n本通知已发布。\n", encoding="utf-8")
        result = check_all(tmp)
        return any(e["kind"] == "unauthorized"
                   for errs in result["errors"].values() for e in errs)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def m4_rubric_dim_dropped():
    tmp = fresh_copy()
    try:
        path = tmp / "scoring" / "rubric.json"
        rubric = json.loads(path.read_text(encoding="utf-8"))
        del rubric["channels"]["wechat"]["dimensions"]["结构层次"]
        path.write_text(json.dumps(rubric, ensure_ascii=False, indent=2),
                        encoding="utf-8")
        rubric2 = json.loads(path.read_text(encoding="utf-8"))
        dims = rubric2["channels"]["wechat"]["dimensions"]
        complete = all(d in dims for d in GENERIC_DIMS + CHANNEL_DIMS["wechat"])
        return not complete
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def m5_rating_tampered():
    tmp = fresh_copy()
    try:
        import csv
        path = tmp / "scoring" / "ratings.csv"
        rows = list(csv.DictReader(path.open(encoding="utf-8")))
        for row in rows:
            if row["score"] == "5":
                row["score"] = "1"
                break
        with path.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["output_id", "channel", "rater",
                                              "dimension", "score"])
            w.writeheader()
            w.writerows(rows)
        new_means, _ = compute_means(tmp)
        old_means, _ = compute_means(ROOT)
        return any(abs(new_means[k] - old_means[k]) > 0.001 for k in old_means)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def m6_output_removed():
    tmp = fresh_copy()
    try:
        path = tmp / "evals" / "ops" / "channel_copy" / "outputs" / "activity-08-notice.md"
        path.unlink()
        count = len(list((tmp / "evals" / "ops" / "channel_copy" / "outputs").glob("*.md")))
        return count != 32
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def m7_extreme_word():
    tmp = fresh_copy()
    try:
        path = tmp / "evals" / "ops" / "channel_copy" / "outputs" / "activity-03-xiaohongshu.md"
        text = path.read_text(encoding="utf-8")
        path.write_text(text + "\n这是最佳展览。\n", encoding="utf-8")
        result = check_all(tmp)
        return any(e["kind"] == "extreme_word"
                   for errs in result["errors"].values() for e in errs)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    results = [
        check("M1 link-injected", m1_link_injected()),
        check("M2 fee-changed", m2_fee_changed()),
        check("M3 unauthorized-phrasing", m3_unauthorized_phrasing()),
        check("M4 rubric-dim-dropped", m4_rubric_dim_dropped()),
        check("M5 rating-tampered", m5_rating_tampered()),
        check("M6 output-removed", m6_output_removed()),
        check("M7 extreme-word", m7_extreme_word()),
    ]
    caught = sum(results)
    print("MUTATION CHECK: %s (%d/%d caught)"
          % ("PASS" if caught == len(results) else "FAIL",
             caught, len(results)))
    return 0 if caught == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
