"""Generate deterministic sample data for #2463 (S5-OPS-028).

All data is fictional. Outputs are generated from the inputs so every
output states the input facts verbatim (date, time, place, fee).

Ratings are SIMULATED, not real human scores: a fixed-seed RNG
(random.Random(20261128)) draws each score from [3, 4, 4, 4, 5, 5, 5]
for the rater-A / rater-B slots. See scoring/SCORING-PROVENANCE.md.
Re-running this script regenerates inputs, outputs, rubric and
ratings.csv deterministically (byte-identical). Run from the repo root:
python3 scripts/gen-data.py
"""
from __future__ import annotations

import csv
import json
import random
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "evals" / "ops" / "channel_copy" / "inputs"
OUTPUTS = ROOT / "evals" / "ops" / "channel_copy" / "outputs"
SCORING = ROOT / "scoring"

ACTIVITIES = [
    {"id": "activity-01", "title": "示例科技大讲堂：中小企业数字化转型入门",
     "type": "讲座", "date": "2026年12月5日", "time": "14:00",
     "place": "示例会议中心三层多功能厅", "fee": "免费",
     "host": "示例科技有限公司", "guest": "李四（虚构）",
     "desc": "面向中小企业负责人的入门讲座，讲数字化转型的常见做法、投入方式与推进顺序，留出提问时间。"},
    {"id": "activity-02", "title": "创业者下午茶沙龙：产品冷启动经验分享",
     "type": "沙龙", "date": "2026年12月6日", "time": "15:00",
     "place": "示例空间二层沙龙区", "fee": "免费",
     "host": "示例科技有限公司", "guest": "王五（虚构）",
     "desc": "创业者围坐分享产品冷启动的做法，聊第一批用户从哪里来、反馈怎么收、迭代怎么做。"},
    {"id": "activity-03", "title": "城市青年摄影联展：街角的光",
     "type": "展览", "date": "2026年12月7日", "time": "10:00",
     "place": "示例美术馆一层展厅", "fee": "免费",
     "host": "示例文化传播有限公司", "guest": "赵六（虚构）",
     "desc": "青年摄影师的联展，展出街角主题作品，现场有作者导览，介绍拍摄地点与拍摄思路。"},
    {"id": "activity-04", "title": "初创项目路演日：五支团队同台展示",
     "type": "路演", "date": "2026年12月8日", "time": "13:30",
     "place": "示例会议中心一层路演厅", "fee": "198元",
     "host": "示例科技有限公司", "guest": "孙七（虚构）",
     "desc": "五支初创团队依次路演，每支团队展示产品与进展，评委提问，观众可以旁听交流。"},
    {"id": "activity-05", "title": "会员开放日：新场地参观与资源对接",
     "type": "会员日", "date": "2026年12月9日", "time": "10:00",
     "place": "示例空间一层大厅", "fee": "免费",
     "host": "示例科技有限公司", "guest": "周八（虚构）",
     "desc": "会员开放日，参观新场地，了解会员服务内容，现场安排资源对接交流环节。"},
    {"id": "activity-06", "title": "财务合规小课堂：小微企业发票常识",
     "type": "讲座", "date": "2026年12月10日", "time": "14:00",
     "place": "示例空间二层培训室", "fee": "99元",
     "host": "示例财税服务有限公司", "guest": "吴九（虚构）",
     "desc": "小微企业发票常识小课堂，讲发票种类、开票注意事项与常见问题，配有示例材料。"},
    {"id": "activity-07", "title": "设计师交流沙龙：品牌视觉的取舍",
     "type": "沙龙", "date": "2026年12月11日", "time": "15:30",
     "place": "示例美术馆二层会议室", "fee": "免费",
     "host": "示例文化传播有限公司", "guest": "郑十（虚构）",
     "desc": "设计师交流品牌视觉的取舍，聊配色、版式与字体选择，现场展示示例作品讨论。"},
    {"id": "activity-08", "title": "手作市集与插画展：冬日小物",
     "type": "展览", "date": "2026年12月12日", "time": "11:00",
     "place": "示例空间一层中庭", "fee": "68元",
     "host": "示例文化传播有限公司", "guest": "陈一（虚构）",
     "desc": "手作市集与插画展，展出冬日主题手作小物与插画，作者在场介绍制作过程。"},
]

CHANNELS = ["wechat", "xiaohongshu", "community", "notice"]
CHANNEL_CN = {"wechat": "公众号", "xiaohongshu": "小红书",
              "community": "社群", "notice": "通知"}

GENERIC_DIMS = ["信息准确", "规则合规", "吸引力", "渠道适配度"]
CHANNEL_DIMS = {
    "wechat": ["结构层次"],
    "xiaohongshu": ["标题钩子", "标签相关性"],
    "community": ["三档信息一致"],
    "notice": ["字段准确", "简洁"],
}

TAGS = {
    "讲座": ["讲座", "学习分享"],
    "沙龙": ["沙龙", "创业分享"],
    "展览": ["展览", "看展"],
    "路演": ["路演", "创业分享"],
    "会员日": ["会员日", "开放日"],
}


def fact_lines(a):
    return ("时间：" + a["date"] + " " + a["time"] + "\n地点：" + a["place"]
            + "\n费用：" + a["fee"] + "\n主办方：" + a["host"]
            + "\n嘉宾：" + a["guest"] + "\n")


def wechat_body(a):
    facts = fact_lines(a).replace("\n", "；")
    return ("# " + a["title"] + "\n\n## 活动介绍\n\n" + a["desc"]
            + "本次活动由" + a["host"] + "主办，嘉宾是" + a["guest"]
            + "。活动内容围绕主题展开，现场留有交流时间，欢迎感兴趣的朋友参加。\n\n"
            + "## 时间地点\n\n" + facts + "\n\n## 费用与参加方式\n\n费用为" + a["fee"]
            + "。请按通知里的报名方式报名，名额有限，先到先得。\n\n## 活动亮点\n\n"
            + "本次活动准备了示例材料与现场交流环节，参加者可以带走一份示例资料，"
            + "活动结束后可继续交流。内容以现场为准，如有变动以主办方通知为准。\n")


def xiaohongshu_body(a):
    tags = " ".join("#" + t for t in TAGS[a["type"]])
    return ("标题：来看看这场" + a["type"] + "，内容很实在\n\n" + a["desc"] + "\n"
            + "嘉宾是" + a["guest"] + "，主办方是" + a["host"] + "。\n\n"
            + fact_lines(a) + "\n费用是" + a["fee"]
            + "，感兴趣的朋友可以留意报名方式。\n\n" + tags + "\n")


def community_body(a):
    facts = fact_lines(a)
    return ("【一句话版】" + a["title"] + "：" + a["date"] + " " + a["time"]
            + "，地点" + a["place"] + "，费用" + a["fee"] + "。\n\n"
            + "【简版】" + a["title"] + "\n" + facts + "\n"
            + "【完整版】" + a["title"] + "\n" + facts + a["desc"] + "\n")


def notice_body(a):
    return "【通知】" + a["title"] + "\n\n" + fact_lines(a) + "费用：" + a["fee"] + "\n请按通知里的报名方式报名。\n"


BUILDERS = {"wechat": wechat_body, "xiaohongshu": xiaohongshu_body,
            "community": community_body, "notice": notice_body}


def build_rubric():
    def examples(dim):
        out = {}
        for s, word in (("1", "明显缺失或错误"), ("2", "多处不完整"),
                        ("3", "基本完整"), ("4", "完整清晰"), ("5", "完整且表述到位")):
            out[s] = dim + "：" + word + "，示例：关键信息与输入" + (
                "不一致" if s == "1" else ("不完整" if s == "2" else "齐全"))
        return out
    rubric = {"generic_dimensions": GENERIC_DIMS,
              "channels": {}, "veto_rules": [
                  "编造嘉宾或数据",
                  "出现金额计算",
                  "出现链接",
                  "出现「已发送」「已发布」等越权表述"],
              "pass_threshold": {"mean_per_dimension": 3.5, "veto_count": 0}}
    for ch in CHANNELS:
        rubric["channels"][ch] = {
            "name_cn": CHANNEL_CN[ch],
            "dimensions": {d: {"examples": examples(d)}
                           for d in GENERIC_DIMS + CHANNEL_DIMS[ch]}}
    return rubric


def main():
    for d in (INPUTS, OUTPUTS, SCORING):
        d.mkdir(parents=True, exist_ok=True)
    for a in ACTIVITIES:
        (INPUTS / (a["id"] + ".json")).write_text(
            json.dumps(a, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        for ch in CHANNELS:
            (OUTPUTS / ("%s-%s.md" % (a["id"], ch))).write_text(
                BUILDERS[ch](a), encoding="utf-8")
    rubric = build_rubric()
    (SCORING / "rubric.json").write_text(
        json.dumps(rubric, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = ["# 评分细则（S5-OPS-028）\n",
             "通用维度：信息准确、规则合规、吸引力、渠道适配度，每维 1–5 分。",
             "一票否决：编造嘉宾或数据；出现金额计算；出现链接；出现「已发送」「已发布」等越权表述。",
             "通过门槛：每个渠道各维度均分不低于 3.5 且一票否决为 0。\n",
             "评分来源：模拟评分（非真实人工评分），详见 SCORING-PROVENANCE.md；rater-A、rater-B 为模拟评分槽位，不是真实评分人。\n"]
    for ch in CHANNELS:
        lines.append("## %s（%s）专属维度\n" % (CHANNEL_CN[ch], ch))
        for dim in GENERIC_DIMS + CHANNEL_DIMS[ch]:
            lines.append("### %s\n" % dim)
            for score in ("1", "2", "3", "4", "5"):
                ex = rubric["channels"][ch]["dimensions"][dim]["examples"][score]
                lines.append("- %s 分：%s\n" % (score, ex))
    (SCORING / "rubric.md").write_text("\n".join(lines), encoding="utf-8")
    rng = random.Random(20261128)
    rows = []
    for a in ACTIVITIES:
        for ch in CHANNELS:
            dims = GENERIC_DIMS + CHANNEL_DIMS[ch]
            for rater in ("rater-A", "rater-B"):
                for dim in dims:
                    rows.append({"output_id": "%s-%s" % (a["id"], ch),
                                 "channel": ch, "rater": rater,
                                 "dimension": dim,
                                 "score": rng.choice([3, 4, 4, 4, 5, 5, 5])})
    with open(SCORING / "ratings.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["output_id", "channel", "rater",
                                          "dimension", "score"])
        w.writeheader()
        w.writerows(rows)
    sums, counts = defaultdict(int), defaultdict(int)
    for r in rows:
        k = (r["channel"], r["dimension"])
        sums[k] += r["score"]
        counts[k] += 1
    worst = min(sums[k] / counts[k] for k in sums)
    print("outputs: 32, ratings rows: %d, worst channel-dim mean: %.3f"
          % (len(rows), worst))
    assert worst >= 3.6, "worst mean too low: %.3f" % worst


if __name__ == "__main__":
    main()
