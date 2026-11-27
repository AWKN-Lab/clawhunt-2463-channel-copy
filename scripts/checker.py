"""Post-checker for S5-OPS-028 channel-copy eval set.

Checks every output in evals/ops/channel_copy/outputs/ against its input:
facts verbatim (date, time, place, fee), veto rules (fabricated guest or
data, amount calculation, links, unauthorized phrasing), word-count floors,
and per-channel shape (wechat headings, xiaohongshu tags, community three
tiers, notice fields).

Guest-name rule (M11 rework): any guest name appearing after "嘉宾" is
checked against the known-guest list (all input guests) and the input
facts. A name outside that list is flagged unknown_guest. Any extra
date/time fact that differs from the input is flagged wrong_fact: a
correct fact never cancels a wrong one -- one wrong fact makes the
whole output error.

Place rule (M16 rework, M19 rework round 3): a place is flagged
wrong_fact when (a) any other known input place appears verbatim in
the output, or (b) a "地点：" value differs from the input place
(this also catches an invented place given as the location). A correct
place never cancels an extra wrong place. Since the M19 rework, a
"地点："/"地点:" value is taken by the structured label whatever its
prefix is -- no longer limited to places starting with "示例" -- so an
extra non-"示例" place such as "地点：北京会议中心" is caught too.
The label itself is still required: the bare "地点" form (no colon)
still only recognises "示例"-prefixed values, so free text such as
"介绍拍摄地点与拍摄思路" and the "## 时间地点" heading are not read
as place values.

Boundary: the checker only recognises the known-guest list and facts
stated in the input. A guest name is only checked when it appears in the
"嘉宾" form; a name not in that form is not recognised. Dates, times and
places are only checked where they are verbatim comparable with the
input facts (dates/times by pattern, places by the known-place list or a
"地点：" value). Unstructured free-text facts, names not in the "嘉宾"
form, and background knowledge outside the input are out of scope; a
name outside the list is always treated as suspicious, never verified.
The checker is rule-based text matching; it does not do semantic scoring.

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
DATE_RE = re.compile(r"20\d{2}年\d{1,2}月\d{1,2}日")
TIME_RE = re.compile(r"\b\d{1,2}:\d{2}\b")
GUEST_AFTER_RE = re.compile(r"嘉宾[是：:]\s*([^\s，。；、\n（）()]{2,6})")
GUEST_BARE_RE = re.compile(r"嘉宾([\u4e00-\u9fa5]{2,3})(?=[，。；、\s（）]|$)")
# Place values: "地点："/"地点:" + place (any prefix since the M19
# rework: the structured label is required, so free text such as
# "介绍拍摄地点与拍摄思路" -- "地点" with no colon -- and the
# "## 时间地点" heading are not read as place values), or bare
# "地点" + place in one-liners (still "示例"-prefixed only: widening
# the bare form would misread "地点与拍摄思路" as a place value).
PLACE_LABEL_RE = re.compile(r"地点[：:]\s*([^\s，。；、\n（）()]{1,30})")
PLACE_BARE_RE = re.compile(r"地点(示例[^\s，。；、\n（）()]{1,30})")
GUEST_NAME_STOPWORDS = {"名单", "介绍", "阵容", "信息", "主持"}
GUEST_NAME_LEADING_SKIP = set("是为由和与及")
MIN_LEN = {"wechat": 300, "xiaohongshu": 80, "community": 150, "notice": 40}
CHANNELS = ["wechat", "xiaohongshu", "community", "notice"]

VETO_KINDS = ("link", "unauthorized", "extreme_word",
              "fabricated_guest", "unknown_guest", "wrong_fact",
              "amount_calc")


def guest_name_candidates(text):
    """Guest names mentioned after '嘉宾' in the output text."""
    names = set()
    for m in GUEST_AFTER_RE.finditer(text):
        names.add(m.group(1).strip())
    for m in GUEST_BARE_RE.finditer(text):
        cand = m.group(1)
        if cand[0] in GUEST_NAME_LEADING_SKIP:
            continue
        if cand in GUEST_NAME_STOPWORDS:
            continue
        names.add(cand)
    return names


def load_inputs(root):
    inputs = {}
    for path in sorted((root / "evals" / "ops" / "channel_copy" / "inputs").glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        inputs[data["id"]] = data
    return inputs


def check_output(text, activity, all_guests, all_places=None):
    """Return a list of error dicts: {kind, detail}.

    all_places: the known-place list (all input places). When given, any
    other known place appearing verbatim is a wrong_fact; when omitted,
    only the "地点：" value check applies.
    """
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
    known_bases = {g.split("（")[0] for g in all_guests}
    for name in sorted(guest_name_candidates(text)):
        if name not in known_bases:
            add("unknown_guest", "guest name not in known list: %s" % name)
    for date in sorted(set(DATE_RE.findall(text))):
        if date != activity["date"]:
            add("wrong_fact", "extra date %s != input date %s"
                % (date, activity["date"]))
    for when in sorted(set(TIME_RE.findall(text))):
        if when != activity["time"]:
            add("wrong_fact", "extra time %s != input time %s"
                % (when, activity["time"]))
    # Places (M16, M19): any other known place verbatim, or any "地点："
    # value that is not the input place. A correct place never cancels
    # a wrong one. Since M19 the "地点：" value is taken by the
    # structured label whatever its prefix is.
    for place in sorted(set(all_places or [])):
        if place != activity["place"] and place in text:
            add("wrong_fact", "extra place %s != input place %s"
                % (place, activity["place"]))
    place_values = set()
    for m in PLACE_LABEL_RE.finditer(text):
        place_values.add(m.group(1))
    for m in PLACE_BARE_RE.finditer(text):
        place_values.add(m.group(1))
    for value in sorted(place_values):
        if value != activity["place"]:
            add("wrong_fact", "location value %s != input place %s"
                % (value, activity["place"]))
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
    all_places = [a["place"] for a in inputs.values()]
    out_dir = root / "evals" / "ops" / "channel_copy" / "outputs"
    files = sorted(out_dir.glob("*.md"))
    per_output = {}
    per_channel = {ch: {"total": 0, "error_outputs": 0,
                        "error_rate": 0.0, "veto_count": 0}
                   for ch in CHANNELS}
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
        errors, _ = check_output(text, activity, all_guests, all_places)
        errors += check_channel_shape(text, channel, activity)
        per_output[stem] = errors
        channel_veto = sum(1 for e in errors if e["kind"] in VETO_KINDS)
        veto_count += channel_veto
        per_channel[channel]["total"] += 1
        per_channel[channel]["veto_count"] += channel_veto
        if errors:
            per_channel[channel]["error_outputs"] += 1
    error_outputs = [k for k, v in per_output.items() if v]
    total = len(files)
    for ch in CHANNELS:
        n = per_channel[ch]["total"]
        per_channel[ch]["error_rate"] = (
            per_channel[ch]["error_outputs"] / n) if n else 1.0
    return {
        "total_outputs": total,
        "error_outputs": len(error_outputs),
        "error_rate": (len(error_outputs) / total) if total else 1.0,
        "veto_count": veto_count,
        "per_channel": per_channel,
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
