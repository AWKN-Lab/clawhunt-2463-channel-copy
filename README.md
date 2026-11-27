# clawhunt-2463-channel-copy

ClawHunt #2463 样品仓（任务编码 【S5-OPS-028】)：会员空间平台 · 渠道文案评测：四渠道虚构样例与逐渠道评分细则。

构建渠道文案评测集：8 个虚构活动（5 种类型：讲座、沙龙、展览、路演、会员日，主办方与嘉宾均为虚构）× 4 个渠道（公众号、小红书、社群、通知），共 32 份输出，存 evals/ops/channel_copy/。评分细则：通用维度——信息准确（时间、地点、费用与输入一致）、规则合规（无极限词、无链接、字数达标）、吸引力、渠道适配度；渠道专属维度——公众号看结构层次、小红书看标题钩子与标签相关性、社群看三档信息一致、通知看字段准确与简洁；每维 1–5 分并给判定示例。一票否决：编造嘉宾或数据、出现金额计算、出现链接、出现「已发送」「已发布」等越权表述。评分是模拟评分（非真实人工评分），见 scoring/SCORING-PROVENANCE.md：rater-A、rater-B 为模拟评分槽位，分数由固定种子随机生成，另附后置检查器的自动 error 率。通过门槛：每个渠道各维度均分不低于 3.5 且一票否决为 0。所有输出只作评测，不得直接对外发送；AI 不计算金额；样例与评测集均为虚构数据，评测输出同样走复核队列流程。

## 文件

- evals/ops/channel_copy/inputs/：8 份虚构活动输入（JSON）
- evals/ops/channel_copy/outputs/：32 份输出（每活动 × 公众号/小红书/社群/通知）
- scoring/rubric.json、scoring/rubric.md：评分细则（通用 4 维 + 各渠道专属维，每维 1–5 分判定示例）
- scoring/ratings.csv：模拟评分（非真实人工评分，352 行），来源见 scoring/SCORING-PROVENANCE.md
- scoring/SCORING-PROVENANCE.md：评分来源说明（生成方式、模拟槽位、可复核依据）
- scripts/gen-data.py：确定性生成脚本（固定种子，可逐字节复现输入、输出、细则与评分）
- scripts/check_ratings.py：评分完整性门禁（分数 1–5、唯一键、352 项完整覆盖）
- scripts/checker.py：后置检查器（事实逐字核对、一票否决、字数下限、渠道形态；名单外嘉宾名按可疑处理，任一错误事实即整份输出 error；正确地点存在时额外错误地点仍整份计 error；“地点：”值按结构化标签取值，不再限“示例”前缀）
- scripts/report.py：汇总报告生成（先过评分完整性门禁，门禁失败时不生成通过结论；各渠道各维度均分、各渠道一票否决次数、各渠道检查器 error 率）
- reports/summary.md：评测汇总报告（最低维度均分 4.06，一票否决 0，检查器 error 率 0.00，通过）
- scripts/mutation_check.py：变异自证（15 个变异均须被对应检查抓住）
- tests/test_channel_copy.py：测试套件（含 3 条平台验收标准）

## 运行与测试

```bash
bash setup.sh
```

一键自测分四步：1/4 pytest；2/4 变异自证；3/4 评分完整性门禁；4/4 MANIFEST 核验。全部通过打印 `SELFTEST: PASS`。首次运行会自动建仓内 `.venv` 并安装 pytest。

也可直接跑：

```bash
python3 -m pytest -q tests/                 # 测试套件
python3 scripts/checker.py                  # 后置检查器（error 率须为 0）
python3 scripts/check_ratings.py            # 评分完整性门禁（须 RATINGS CHECK: PASS）
python3 scripts/report.py                   # 生成汇总报告（须 REPORT: PASS）
python3 scripts/mutation_check.py           # 变异自证（13 个变异均须被抓住）
```

## 验收标准对照

1. evals/ops/channel_copy 下有 8 份输入与 32 份输出文件：见 test_ac1_eight_inputs、test_ac1_thirty_two_outputs、test_ac1_every_activity_has_four_channels。
2. 评分细则对 4 个渠道各列出专属维度与每档分值判定示例：见 test_ac2_rubric_covers_four_channels、test_ac2_channel_dims_match_spec、test_ac2_each_dim_has_five_score_examples。
3. 汇总报告按渠道给出各维度均分、一票否决次数与检查器 error 率：见 test_ac3_report_has_per_channel_means、test_ac3_report_veto_and_error_rate、test_ac3_means_recompute_from_csv。

## 边界与接线点

- 样品只用虚构测试数据，不含真实个人信息、企业信息与客户名称；输出只作评测，不得直接对外发送。
- 依赖 S5-GW（模型网关与 AI 复核队列），样品先用接口桩与本地检查器，未接真实复核队列；生产接线时把复核队列调用换进来，评测集文件格式不变，接线点是 scripts/checker.py 与 scripts/report.py 的输入输出。
- 评分由模拟评分槽位 rater-A、rater-B 打分，记录在 scoring/ratings.csv；评分是模拟评分（非真实人工评分），来源与生成方式见 scoring/SCORING-PROVENANCE.md；汇总报告由 scripts/report.py 从 CSV 重算，均分与报告逐字一致；评分完整性由 scripts/check_ratings.py 门禁（分数 1–5、唯一键、352 项完整覆盖）。汇总报告生成前先过评分完整性门禁，门禁失败时不生成通过结论，旧报告不更新、不刷新。正式交付保留原任务的两名评分人独立评分要求，两名评分人独立打分，分歧处理按原任务口径；样品的模拟评分不得替代正式交付的独立评分。
- 后置检查器只做文本规则检查（事实、链接、极限词、越权表述、金额计算、字数、渠道形态），不做语义评分；语义评分由模拟评分覆盖。检查器识别边界：只认已知嘉宾名单（8 个输入活动的嘉宾）与输入事实文本。嘉宾名须以“嘉宾”形式出现才核对；日期、时间、地点只核对与输入事实逐字可比的字段（日期、时间按文本格式比对，地点按已知地点清单逐字比对或按“地点：”值比对；“地点：”值现按结构化标签取值，不再限“示例”前缀，仍只核对“地点：”值与已知地点清单逐字比对）；非结构化自由文本事实、未以“嘉宾”形式出现的人名、输入之外的背景知识均不在识别范围。输出中“嘉宾”后出现名单外的名字，一律按可疑嘉宾处理并报错；任一错误事实存在即整份输出 error，正确事实存在不抵消错误事实；正确地点存在时，额外错误地点同样整份计 error。
