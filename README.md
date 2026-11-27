# clawhunt-2463-channel-copy

ClawHunt #2463 样品仓（任务编码 【S5-OPS-028】)：会员空间平台 · 渠道文案评测：四渠道虚构样例与逐渠道评分细则。

构建渠道文案评测集：8 个虚构活动（5 种类型：讲座、沙龙、展览、路演、会员日，主办方与嘉宾均为虚构）× 4 个渠道（公众号、小红书、社群、通知），共 32 份输出，存 evals/ops/channel_copy/。评分细则：通用维度——信息准确（时间、地点、费用与输入一致）、规则合规（无极限词、无链接、字数达标）、吸引力、渠道适配度；渠道专属维度——公众号看结构层次、小红书看标题钩子与标签相关性、社群看三档信息一致、通知看字段准确与简洁；每维 1–5 分并给判定示例。一票否决：编造嘉宾或数据、出现金额计算、出现链接、出现「已发送」「已发布」等越权表述。2 名评分人独立打分，另附后置检查器的自动 error 率。通过门槛：每个渠道各维度均分不低于 3.5 且一票否决为 0。所有输出只作评测，不得直接对外发送；AI 不计算金额；样例与评测集均为虚构数据，评测输出同样走复核队列流程。

## 文件

- evals/ops/channel_copy/inputs/：8 份虚构活动输入（JSON）
- evals/ops/channel_copy/outputs/：32 份输出（每活动 × 公众号/小红书/社群/通知）
- scoring/rubric.json、scoring/rubric.md：评分细则（通用 4 维 + 各渠道专属维，每维 1–5 分判定示例）
- scoring/ratings.csv：2 名评分人独立打分（352 行）
- scripts/checker.py：后置检查器（事实逐字核对、一票否决、字数下限、渠道形态）
- scripts/report.py：汇总报告生成（各渠道各维度均分、一票否决次数、检查器 error 率）
- reports/summary.md：评测汇总报告（最低维度均分 4.06，一票否决 0，检查器 error 率 0.00，通过）
- scripts/mutation_check.py：变异自证（7 个变异均须被对应检查抓住）
- tests/test_channel_copy.py：测试套件（含 3 条平台验收标准）

## 运行与测试

```bash
bash setup.sh
```

一键自测分三步：1/3 pytest；2/3 变异自证；3/3 MANIFEST 核验。全部通过打印 `SELFTEST: PASS`。首次运行会自动建仓内 `.venv` 并安装 pytest。

也可直接跑：

```bash
python3 -m pytest -q tests/                 # 测试套件
python3 scripts/checker.py                  # 后置检查器（error 率须为 0）
python3 scripts/report.py                   # 生成汇总报告（须 REPORT: PASS）
python3 scripts/mutation_check.py           # 变异自证（7 个变异均须被抓住）
```

## 验收标准对照

1. evals/ops/channel_copy 下有 8 份输入与 32 份输出文件：见 test_ac1_eight_inputs、test_ac1_thirty_two_outputs、test_ac1_every_activity_has_four_channels。
2. 评分细则对 4 个渠道各列出专属维度与每档分值判定示例：见 test_ac2_rubric_covers_four_channels、test_ac2_channel_dims_match_spec、test_ac2_each_dim_has_five_score_examples。
3. 汇总报告按渠道给出各维度均分、一票否决次数与检查器 error 率：见 test_ac3_report_has_per_channel_means、test_ac3_report_veto_and_error_rate、test_ac3_means_recompute_from_csv。

## 边界与接线点

- 样品只用虚构测试数据，不含真实个人信息、企业信息与客户名称；输出只作评测，不得直接对外发送。
- 依赖 S5-GW（模型网关与 AI 复核队列），样品先用接口桩与本地检查器，未接真实复核队列；生产接线时把复核队列调用换进来，评测集文件格式不变，接线点是 scripts/checker.py 与 scripts/report.py 的输入输出。
- 评分由 2 名评分人独立打分记录在 scoring/ratings.csv；汇总报告由 scripts/report.py 从 CSV 重算，均分与报告逐字一致。
- 后置检查器只做文本规则检查（事实、链接、极限词、越权表述、金额计算、字数、渠道形态），不做语义评分；语义评分由评分人打分覆盖。
