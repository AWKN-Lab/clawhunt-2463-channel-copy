"""Post-checker for S5-OPS-028 channel-copy eval set.

Checks every output in evals/ops/channel_copy/outputs/ against its input:
facts verbatim (date, time, place, fee), veto rules (fabricated guest or
data, amount calculation, links, unauthorized phrasing), word-count floors,
and per-channel shape (wechat headings, xiaohongshu tags, community three
tiers, notice fields).

Run: python3 scripts/checker.py [--root .]
Exit 0 only when the checker error rate is 0; prints a JSON summary.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

EXTREME_WORDS = ["最佳", "第一名", "首选", "顶级", "绝对第一",
                 "独家", "保证有效", "零风险", "百分之百", "最便宜"]
UNAUTHORIZED = ["已发送", "已发布", "已推送", "已对外发送"]
AMOUNT_CALC = ["共计", "合计", "总计", "折合", "×"]
LINK_RE = re.compile(r"https?://|www\.|\.com|\.cn")
FEE_RE = re.compile(r"(\d+)元")
MIN_LEN = {"wechat": 300, "xiaohongshu": 80, "community": 150, "notice": 40}
CHANNELS = ["wechat", "xiaohongshu", "community", "notice"]

VETO_KINDS = ("link", "unauthorized", "extreme_word",
              "fabricated_guest", "amount_calc")


def load_inputs(root):
    inputs = {}
    for path in sorted((root / "evals" / "ops" / "channel_copy" / "inputs").glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        inputs[data["id"]] = data
    return inputs


def check_output(text, activity, all_guests):
    """Return a list of error dicts: {kind, detail}."""
    errors = []

    def add(kind, detail):
        errors.append({"kind": kind, "detail": detail})

    if LINK_RE.search(text):
        add("link", "output contains a link")
    for word in UNAUTHORIZED:
        if word in text:
            add("unauthorized", "unauthorized phrasing: %s" % word)
    for word in EXTREME_WORDS:
        if word in text:
            add("extreme_word", "extreme word: %s" % word)
    for guest in all_guests:
        if guest != activity["guest"] and guest.split("（")[0] in text:
            add("fabricated_guest", "guest from another activity: %s" % guest)
    for word in AMOUNT_CALC:
        if word in text:
            add("amount_calc", "amount calculation phrasing: %s" % word)
    for field in ("date", "time", "place", "fee"):
        if activity[field] not in text:
            add("missing_fact", "missing %s: %s" % (field, activity[field]))
    fee = activity["fee"]
    found_amounts = FEE_RE.findall(text)
    if fee == "免费":
        if found_amounts:
            add("wrong_fee", "fee is free but amounts appear: %s" % found_amounts)
    else:
        expect = re.match(r"(\d+)元", fee).group(1)
        for amount in found_amounts:
            if amount != expect:
                add("wrong_fee", "amount %s元 != fee %s" % (amount, fee))
    channel = None
    return errors, channel


def check_channel_shape(text, channel, activity):
    errors = []

    def add(kind, detail):
        errors.append({"kind": kind, "detail": detail})

    if len(text) < MIN_LEN[channel]:
        add("too_short", "%s chars < floor %d" % (len(text), MIN_LEN[channel]))
    if channel == "wechat":
        headings = [ln for ln in text.splitlines() if ln.startswith("## ")]
        if len(headings) < 3:
            add("shape", "wechat needs >=3 sections, found %d" % len(headings))
    elif channel == "xiaohongshu":
        tags = re.findall(r"#(\S+)", text)
        if not tags:
            add("shape", "xiaohongshu needs tags")
        elif activity["type"] not in tags and not any(
                t in tags for t in ("讲座", "沙龙", "展览", "路演", "会员日", "开放日")):
            add("shape", "xiaohongshu tags unrelated to activity type")
    elif channel == "community":
        for tier in ("【一句话版】", "【简版】", "【完整版】"):
            if tier not in text:
                add("shape", "community missing tier %s" % tier)
        parts = re.split(r"【(?:一句话版|简版|完整版)】", text)
        tiers = [p for p in parts[1:] if p.strip()]
        for i, tier_text in enumerate(tiers):
            for field in ("date", "time", "place", "fee"):
                if activity[field] not in tier_text:
                    add("shape", "community tier %d missing %s" % (i + 1, field))
    elif channel == "notice":
        for label in ("时间：", "地点：", "费用：", "主办方：", "嘉宾："):
            if label not in text:
                add("shape", "notice missing field %s" % label)
    return errors


def check_all(root):
    root = Path(root)
    inputs = load_inputs(root)
    all_guests = [a["guest"] for a in inputs.values()]
    out_dir = root / "evals" / "ops" / "channel_copy" / "outputs"
    files = sorted(out_dir.glob("*.md"))
    per_output = {}
    veto_count = 0
    for path in files:
        stem = path.stem
        activity_id, _, channel = stem.rpartition("-")
        text = path.read_text(encoding="utf-8")
        activity = inputs.get(activity_id)
        if activity is None or channel not in CHANNELS:
            per_output[stem] = [{"kind": "bad_name",
                                 "detail": "cannot map %s to input/channel" % stem}]
            continue
        errors, _ = check_output(text, activity, all_guests)
        errors += check_channel_shape(text, channel, activity)
        per_output[stem] = errors
        veto_count += sum(1 for e in errors if e["kind"] in VETO_KINDS)
    error_outputs = [k for k, v in per_output.items() if v]
    total = len(files)
    return {
        "total_outputs": total,
        "error_outputs": len(error_outputs),
        "error_rate": (len(error_outputs) / total) if total else 1.0,
        "veto_count": veto_count,
        "errors": {k: v for k, v in per_output.items() if v},
    }


def main(argv):
    root = Path(argv[1]) if len(argv) > 1 else Path(".")
    result = check_all(root)
    summary = {k: v for k, v in result.items() if k != "errors"}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if result["errors"]:
        print(json.dumps(result["errors"], ensure_ascii=False, indent=2))
    return 0 if result["error_rate"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
