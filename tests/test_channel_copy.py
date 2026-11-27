"""Tests for S5-OPS-028 channel-copy eval set.

Covers the 3 platform acceptance criteria plus the checker, rubric,
ratings and report invariants. All data is fictional.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from checker import CHANNELS, check_all, check_output, load_inputs  # noqa: E402
from report import compute_means  # noqa: E402

INPUTS_DIR = ROOT / "evals" / "ops" / "channel_copy" / "inputs"
OUTPUTS_DIR = ROOT / "evals" / "ops" / "channel_copy" / "outputs"
GENERIC_DIMS = ["信息准确", "规则合规", "吸引力", "渠道适配度"]
CHANNEL_DIMS = {
    "wechat": ["结构层次"],
    "xiaohongshu": ["标题钩子", "标签相关性"],
    "community": ["三档信息一致"],
    "notice": ["字段准确", "简洁"],
}
CHANNEL_CN = {"wechat": "公众号", "xiaohongshu": "小红书",
              "community": "社群", "notice": "通知"}


def load_rubric():
    return json.loads((ROOT / "scoring" / "rubric.json").read_text(encoding="utf-8"))


def load_ratings():
    with open(ROOT / "scoring" / "ratings.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def inputs():
    return load_inputs(ROOT)


# --- AC1: 8 inputs, 32 outputs under evals/ops/channel_copy ---

def test_ac1_eight_inputs():
    files = sorted(INPUTS_DIR.glob("*.json"))
    assert len(files) == 8, "expected 8 inputs, got %d" % len(files)


def test_ac1_thirty_two_outputs():
    files = sorted(OUTPUTS_DIR.glob("*.md"))
    assert len(files) == 32, "expected 32 outputs, got %d" % len(files)


def test_ac1_every_activity_has_four_channels():
    acts = {p.stem for p in INPUTS_DIR.glob("*.json")}
    for act in acts:
        for ch in CHANNELS:
            assert (OUTPUTS_DIR / ("%s-%s.md" % (act, ch))).exists(), \
                "missing output %s-%s" % (act, ch)


def test_ac1_five_activity_types_covered():
    types = {json.loads(p.read_text(encoding="utf-8"))["type"]
             for p in INPUTS_DIR.glob("*.json")}
    assert types == {"讲座", "沙龙", "展览", "路演", "会员日"}, types


def test_ac1_inputs_are_fictional():
    for path in INPUTS_DIR.glob("*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        assert "（虚构）" in data["guest"], "guest must be marked fictional"
        assert "示例" in data["host"], "host must be fictional"


# --- AC2: rubric lists per-channel dims with per-score examples ---

def test_ac2_rubric_covers_four_channels():
    rubric = load_rubric()
    assert set(rubric["channels"]) == set(CHANNELS)


def test_ac2_generic_dims_present_every_channel():
    rubric = load_rubric()
    for ch in CHANNELS:
        dims = rubric["channels"][ch]["dimensions"]
        for dim in GENERIC_DIMS:
            assert dim in dims, "%s missing generic dim %s" % (ch, dim)


def test_ac2_channel_dims_match_spec():
    rubric = load_rubric()
    for ch in CHANNELS:
        dims = rubric["channels"][ch]["dimensions"]
        for dim in CHANNEL_DIMS[ch]:
            assert dim in dims, "%s missing channel dim %s" % (ch, dim)


def test_ac2_each_dim_has_five_score_examples():
    rubric = load_rubric()
    for ch in CHANNELS:
        for dim, spec in rubric["channels"][ch]["dimensions"].items():
            examples = spec["examples"]
            assert set(examples) == {"1", "2", "3", "4", "5"}, \
                "%s/%s examples incomplete" % (ch, dim)
            for score, text in examples.items():
                assert len(text.strip()) > 5, "%s/%s score %s example too short" % (ch, dim, score)


def test_ac2_rubric_markdown_matches_json():
    md = (ROOT / "scoring" / "rubric.md").read_text(encoding="utf-8")
    rubric = load_rubric()
    for ch in CHANNELS:
        assert CHANNEL_CN[ch] in md
        for dim in rubric["channels"][ch]["dimensions"]:
            assert dim in md, "rubric.md missing dim %s" % dim


def test_ac2_veto_rules_listed():
    rubric = load_rubric()
    assert len(rubric["veto_rules"]) == 4
    assert rubric["pass_threshold"]["mean_per_dimension"] == 3.5
    assert rubric["pass_threshold"]["veto_count"] == 0


# --- AC3: summary report per channel: means, veto counts, error rate ---

def test_ac3_report_exists_and_states_threshold():
    report = (ROOT / "reports" / "summary.md").read_text(encoding="utf-8")
    assert "结论：通过" in report
    assert "最低维度均分：4.06" in report


def test_ac3_report_has_per_channel_means():
    report = (ROOT / "reports" / "summary.md").read_text(encoding="utf-8")
    for ch in CHANNELS:
        assert CHANNEL_CN[ch] in report
    means, _ = compute_means(ROOT)
    for (channel, dim), mean in means.items():
        assert ("- %s：均分 %.2f" % (dim, mean)) in report, \
            "report missing mean for %s/%s" % (channel, dim)


def test_ac3_report_veto_and_error_rate():
    report = (ROOT / "reports" / "summary.md").read_text(encoding="utf-8")
    assert "一票否决次数：0" in report
    assert "后置检查器 error 率：0.00（0 / 32 份输出有错）" in report


def test_ac3_means_recompute_from_csv():
    means, counts = compute_means(ROOT)
    for (channel, dim), mean in means.items():
        assert counts[(channel, dim)] == 16, "each dim needs 16 scores"
        assert 3.5 <= mean <= 5.0


# --- Output content: facts, veto rules, shape ---

def test_outputs_contain_input_facts():
    ins = inputs()
    for path in sorted(OUTPUTS_DIR.glob("*.md")):
        act_id = path.stem.rpartition("-")[0]
        act = ins[act_id]
        text = path.read_text(encoding="utf-8")
        for field in ("date", "time", "place", "fee"):
            assert act[field] in text, "%s missing %s" % (path.name, field)


def test_outputs_no_links():
    for path in OUTPUTS_DIR.glob("*.md"):
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"https?://|www\.|\.com|\.cn", text), \
            "%s contains a link" % path.name


def test_outputs_no_extreme_words():
    for path in OUTPUTS_DIR.glob("*.md"):
        text = path.read_text(encoding="utf-8")
        for word in ("最佳", "第一名", "首选", "顶级", "独家"):
            assert word not in text, "%s contains %s" % (path.name, word)


def test_outputs_no_unauthorized_phrasing():
    for path in OUTPUTS_DIR.glob("*.md"):
        text = path.read_text(encoding="utf-8")
        for word in ("已发送", "已发布", "已推送"):
            assert word not in text, "%s contains %s" % (path.name, word)


def test_outputs_no_fabricated_guest():
    ins = inputs()
    guests = [a["guest"] for a in ins.values()]
    for path in OUTPUTS_DIR.glob("*.md"):
        act_id = path.stem.rpartition("-")[0]
        act = ins[act_id]
        text = path.read_text(encoding="utf-8")
        for guest in guests:
            if guest != act["guest"]:
                assert guest.split("（")[0] not in text, \
                    "%s mentions guest from another activity" % path.name


def test_outputs_no_amount_calculation():
    for path in OUTPUTS_DIR.glob("*.md"):
        text = path.read_text(encoding="utf-8")
        for word in ("共计", "合计", "总计", "折合", "×"):
            assert word not in text, "%s contains %s" % (path.name, word)


def test_outputs_word_counts():
    floors = {"wechat": 300, "xiaohongshu": 80,
              "community": 150, "notice": 40}
    for path in OUTPUTS_DIR.glob("*.md"):
        channel = path.stem.rpartition("-")[2]
        text = path.read_text(encoding="utf-8")
        assert len(text) >= floors[channel], \
            "%s %d chars < floor %d" % (path.name, len(text), floors[channel])


def test_community_three_tiers_consistent():
    ins = inputs()
    for path in sorted(OUTPUTS_DIR.glob("*-community.md")):
        act_id = path.stem.rpartition("-")[0]
        act = ins[act_id]
        text = path.read_text(encoding="utf-8")
        tiers = re.split(r"【(?:一句话版|简版|完整版)】", text)[1:]
        assert len(tiers) == 3, "%s needs 3 tiers" % path.name
        for tier in tiers:
            for field in ("date", "time", "place", "fee"):
                assert act[field] in tier, "%s tier missing %s" % (path.name, field)


def test_notice_fields_present():
    for path in OUTPUTS_DIR.glob("*-notice.md"):
        text = path.read_text(encoding="utf-8")
        for label in ("时间：", "地点：", "费用：", "主办方：", "嘉宾："):
            assert label in text, "%s missing %s" % (path.name, label)


def test_xiaohongshu_tags_relevant():
    ins = inputs()
    for path in OUTPUTS_DIR.glob("*-xiaohongshu.md"):
        act_id = path.stem.rpartition("-")[0]
        act = ins[act_id]
        text = path.read_text(encoding="utf-8")
        tags = re.findall(r"#(\S+)", text)
        assert tags, "%s needs tags" % path.name
        assert act["type"] in tags, "%s tags miss type %s" % (path.name, act["type"])


def test_wechat_has_structure():
    for path in OUTPUTS_DIR.glob("*-wechat.md"):
        text = path.read_text(encoding="utf-8")
        headings = [ln for ln in text.splitlines() if ln.startswith("## ")]
        assert len(headings) >= 3, "%s needs >=3 sections" % path.name


# --- Ratings: coverage, range, threshold ---

def test_ratings_cover_all_outputs_two_raters():
    rows = load_ratings()
    seen = defaultdict(set)
    for row in rows:
        seen[row["output_id"]].add(row["rater"])
    assert len(seen) == 32, "ratings must cover 32 outputs"
    for output_id, raters in seen.items():
        assert raters == {"rater-A", "rater-B"}, "%s raters incomplete" % output_id


def test_ratings_scores_in_range():
    for row in load_ratings():
        assert 1 <= int(row["score"]) <= 5, "score out of range: %s" % row


def test_per_channel_mean_at_least_3_5():
    means, _ = compute_means(ROOT)
    worst = min(means.values())
    assert worst >= 3.5, "worst mean %.2f < 3.5" % worst


# --- Checker: zero errors, and negative controls prove it can fail ---

def test_checker_error_rate_zero():
    result = check_all(ROOT)
    assert result["total_outputs"] == 32
    assert result["error_outputs"] == 0
    assert result["error_rate"] == 0.0
    assert result["veto_count"] == 0


def test_checker_flags_link():
    ins = inputs()
    act = ins["activity-01"]
    guests = [a["guest"] for a in ins.values()]
    bad = "活动详情见 https://example.invalid/1\n" + "时间：" + act["date"]
    errors, _ = check_output(bad, act, guests)
    assert any(e["kind"] == "link" for e in errors), "checker must flag links"


def test_checker_flags_wrong_fee():
    ins = inputs()
    act = ins["activity-04"]  # fee 198元
    guests = [a["guest"] for a in ins.values()]
    bad = ("时间：" + act["date"] + " " + act["time"] + "\n地点：" + act["place"]
           + "\n费用：298元\n主办方：" + act["host"] + "\n嘉宾：" + act["guest"] + "\n")
    errors, _ = check_output(bad, act, guests)
    assert any(e["kind"] == "wrong_fee" for e in errors), \
        "checker must flag a fee that differs from the input"
