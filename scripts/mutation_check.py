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
M8: link injected into one wechat output -> that channel's error rate
    must rise above 0 while the other three channels stay at 0
    (per-channel veto / error-rate reporting).
M9: one rating set out of range (5 -> 6) -> ratings gate must fail.
M10: one rating row duplicated -> ratings gate must fail on the key.
M11: one rating row removed -> ratings gate must fail on coverage.
M12: unknown guest invented (特邀嘉宾张三) -> checker must flag
    unknown_guest.
M13: correct facts kept, one extra wrong date added -> checker must
    flag wrong_fact (a correct fact never cancels a wrong one).
M14: correct place kept, one extra wrong known place added -> checker
    must flag wrong_fact (a correct place never cancels a wrong one).
M15: correct place kept, one invented place given as a "地点：" value ->
    checker must flag wrong_fact.
M16: correct place kept, one extra non-"示例" place given as a
    "地点：" value ("地点：北京会议中心") -> checker must flag
    wrong_fact (PLACE_LABEL_RE must no longer require the "示例"
    prefix; the bare "地点" form is unchanged).

NOTE: mutation IDs M8-M16 are local to this script and are NOT the GPT
verdict items M8-M11 / M15-M17 / M19; the mapping is: script M8 -> verdict M9,
M9-M11 -> verdict M10, M12-M13 -> verdict M11, M14-M15 -> verdict M16
(round 2), script M16 -> verdict M19 (round 3). Script M15 (invented-place mutation) is NOT verdict M15
(report gate); verdict M15 is covered by the report-gate tests in
tests/test_channel_copy.py, not by a mutation here. Verdict M8 is the
provenance labelling, covered by tests, not by a mutation; verdict M17
is a delivery-scope wording rule, covered by the proposal/message and
the provenance note, not by code.

Run: python3 scripts/mutation_check.py
Exit 0 only if all 16 mutations are caught.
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
from check_ratings import check_ratings  # noqa: E402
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


def m8_per_channel_report():
    tmp = fresh_copy()
    try:
        path = tmp / "evals" / "ops" / "channel_copy" / "outputs" / "activity-01-wechat.md"
        text = path.read_text(encoding="utf-8")
        path.write_text(text + "\n详情见 https://example.invalid/1\n", encoding="utf-8")
        result = check_all(tmp)
        per = result["per_channel"]
        return (per["wechat"]["error_rate"] > 0 and per["wechat"]["veto_count"] > 0
                and all(per[ch]["error_rate"] == 0 and per[ch]["veto_count"] == 0
                        for ch in ("xiaohongshu", "community", "notice")))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _tamper_ratings(tmp, fn):
    import csv
    path = tmp / "scoring" / "ratings.csv"
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    fn(rows)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["output_id", "channel", "rater",
                                          "dimension", "score"])
        w.writeheader()
        w.writerows(rows)


def m9_rating_out_of_range():
    tmp = fresh_copy()
    try:
        _tamper_ratings(tmp, lambda rows: rows[0].__setitem__("score", "6"))
        return not check_ratings(tmp)["ok"]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def m10_rating_duplicate_key():
    tmp = fresh_copy()
    try:
        _tamper_ratings(tmp, lambda rows: rows.append(dict(rows[0])))
        return not check_ratings(tmp)["ok"]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def m11_rating_row_missing():
    tmp = fresh_copy()
    try:
        _tamper_ratings(tmp, lambda rows: rows.pop(0))
        result = check_ratings(tmp)
        return not result["ok"] and result["total_rows"] == 351
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def m12_unknown_guest():
    tmp = fresh_copy()
    try:
        path = tmp / "evals" / "ops" / "channel_copy" / "outputs" / "activity-01-wechat.md"
        text = path.read_text(encoding="utf-8")
        path.write_text(text + "\n特邀嘉宾张三（虚构）将到场分享。\n", encoding="utf-8")
        result = check_all(tmp)
        return any(e["kind"] == "unknown_guest"
                   for errs in result["errors"].values() for e in errs)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def m13_correct_plus_wrong_fact():
    tmp = fresh_copy()
    try:
        path = tmp / "evals" / "ops" / "channel_copy" / "outputs" / "activity-01-wechat.md"
        text = path.read_text(encoding="utf-8")
        # activity-01 is 2026年12月5日; keep every correct fact and add
        # one extra, wrong date.
        path.write_text(text + "\n另注：活动改到 2026年12月6日举行。\n", encoding="utf-8")
        result = check_all(tmp)
        errs = result["errors"].get("activity-01-wechat", [])
        return (any(e["kind"] == "wrong_fact" for e in errs)
                and result["error_outputs"] == 1)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def m14_correct_plus_wrong_place():
    tmp = fresh_copy()
    try:
        path = tmp / "evals" / "ops" / "channel_copy" / "outputs" / "activity-01-wechat.md"
        text = path.read_text(encoding="utf-8")
        # activity-01 place stays; add another activity's known place.
        path.write_text(text + "\n另设分会场，地点：示例美术馆一层展厅。\n", encoding="utf-8")
        result = check_all(tmp)
        errs = result["errors"].get("activity-01-wechat", [])
        return (any(e["kind"] == "wrong_fact" for e in errs)
                and result["error_outputs"] == 1)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def m15_invented_place_via_label():
    tmp = fresh_copy()
    try:
        path = tmp / "evals" / "ops" / "channel_copy" / "outputs" / "activity-01-wechat.md"
        text = path.read_text(encoding="utf-8")
        path.write_text(text + "\n地点：示例会议中心五层大礼堂\n", encoding="utf-8")
        result = check_all(tmp)
        errs = result["errors"].get("activity-01-wechat", [])
        return any(e["kind"] == "wrong_fact" for e in errs)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def m16_non_sample_place_via_label():
    tmp = fresh_copy()
    try:
        path = tmp / "evals" / "ops" / "channel_copy" / "outputs" / "activity-01-wechat.md"
        text = path.read_text(encoding="utf-8")
        # Correct place stays; the extra place has no "示例" prefix, so
        # only the widened PLACE_LABEL_RE can catch it.
        path.write_text(text + "\n地点：北京会议中心\n", encoding="utf-8")
        result = check_all(tmp)
        errs = result["errors"].get("activity-01-wechat", [])
        return (any(e["kind"] == "wrong_fact" for e in errs)
                and result["error_outputs"] == 1)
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
        check("M8 per-channel-report", m8_per_channel_report()),
        check("M9 rating-out-of-range", m9_rating_out_of_range()),
        check("M10 rating-duplicate-key", m10_rating_duplicate_key()),
        check("M11 rating-row-missing", m11_rating_row_missing()),
        check("M12 unknown-guest", m12_unknown_guest()),
        check("M13 correct-plus-wrong-fact", m13_correct_plus_wrong_fact()),
        check("M14 correct-plus-wrong-place", m14_correct_plus_wrong_place()),
        check("M15 invented-place-via-label", m15_invented_place_via_label()),
        check("M16 non-sample-place-via-label", m16_non_sample_place_via_label()),
    ]
    caught = sum(results)
    print("MUTATION CHECK: %s (%d/%d caught)"
          % ("PASS" if caught == len(results) else "FAIL",
             caught, len(results)))
    return 0 if caught == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
