"""Build the eval summary report for S5-OPS-028.

Reads scoring/ratings.csv (simulated scores, see
scoring/SCORING-PROVENANCE.md), scoring/rubric.json, and the
post-checker result; writes reports/summary.md with per-channel
per-dimension means, per-channel veto counts and per-channel checker
error rates, plus the global totals.

Run: python3 scripts/report.py [--root .]
Exit 0 only when every channel-dimension mean is >= 3.5, veto count is 0
and the checker error rate is 0.

Ratings gate (verdict round 2, M15): the report is built ONLY after
scripts/check_ratings.py passes -- scores 1-5 integers, unique keys and
exactly EXPECTED_ROWS (352) rows. When the gate fails, build_report
returns 1 WITHOUT writing reports/summary.md: no new report is produced,
and an existing report is left untouched (never refreshed), so a stale
PASS report cannot pass itself off as the new result.
"""
from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_ratings import EXPECTED_ROWS, check_ratings  # noqa: E402
from checker import check_all  # noqa: E402

CHANNEL_CN = {"wechat": "公众号", "xiaohongshu": "小红书",
              "community": "社群", "notice": "通知"}
MEAN_THRESHOLD = 3.5


def compute_means(root):
    sums, counts = defaultdict(float), defaultdict(int)
    with open(root / "scoring" / "ratings.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            key = (row["channel"], row["dimension"])
            sums[key] += int(row["score"])
            counts[key] += 1
    return {k: sums[k] / counts[k] for k in sums}, {k: counts[k] for k in sums}


def build_report(root):
    root = Path(root)
    gate = check_ratings(root)
    print("rows: %d (expected %d)"
          % (gate["total_rows"], EXPECTED_ROWS))
    if not gate["ok"]:
        for err in gate["errors"]:
            print("RATINGS GATE FAIL: %s" % err)
        print("RATINGS CHECK: FAIL")
        print("REPORT: BLOCKED (ratings gate failed; "
              "reports/summary.md was not written or refreshed -- "
              "an existing report, if any, is stale and must not be "
              "used as the new result)")
        return 1
    print("RATINGS CHECK: PASS")
    rubric = json.loads((root / "scoring" / "rubric.json").read_text(encoding="utf-8"))
    means, counts = compute_means(root)
    checker = check_all(root)
    lines = ["# 渠道文案评测汇总报告（S5-OPS-028）\n",
             "评测集：8 个虚构活动（5 种类型：讲座、沙龙、展览、路演、会员日）× 4 个渠道（公众号、小红书、社群、通知），共 32 份输出。",
             "评分来源：模拟评分（非真实人工评分），见 scoring/SCORING-PROVENANCE.md；rater-A、rater-B 为模拟评分槽位，每维 1–5 分。",
             "通过门槛：每个渠道各维度均分不低于 3.5 且一票否决为 0。\n",
             "## 各渠道各维度均分\n"]
    worst = min(means.values())
    for channel in ("wechat", "xiaohongshu", "community", "notice"):
        lines.append("### %s\n" % CHANNEL_CN[channel])
        dims = list(rubric["channels"][channel]["dimensions"].keys())
        for dim in dims:
            mean = means[(channel, dim)]
            lines.append("- %s：均分 %.2f（n=%d）\n" % (dim, mean, counts[(channel, dim)]))
        per = checker["per_channel"][channel]
        lines.append("- 一票否决次数：%d\n" % per["veto_count"])
        lines.append("- 检查器 error 率：%.2f（%d / %d 份输出有错）\n"
                     % (per["error_rate"], per["error_outputs"], per["total"]))
    lines.append("## 一票否决与检查器\n")
    lines.append("- 一票否决次数：%d\n" % checker["veto_count"])
    lines.append("- 后置检查器 error 率：%.2f（%d / %d 份输出有错）\n"
                 % (checker["error_rate"], checker["error_outputs"],
                    checker["total_outputs"]))
    lines.append("- 检查器错误明细：%s\n"
                 % ("无" if not checker["errors"] else json.dumps(
                     checker["errors"], ensure_ascii=False)))
    ok = worst >= MEAN_THRESHOLD and checker["veto_count"] == 0 \
        and checker["error_rate"] == 0
    lines.append("## 结论\n")
    lines.append("- 最低维度均分：%.2f（门槛 3.5）\n" % worst)
    lines.append("- 结论：%s\n" % ("通过" if ok else "未通过"))
    report_path = root / "reports" / "summary.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines), encoding="utf-8")
    print("worst mean: %.2f | veto: %d | checker error rate: %.2f"
          % (worst, checker["veto_count"], checker["error_rate"]))
    print("REPORT: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
    raise SystemExit(build_report(root))
