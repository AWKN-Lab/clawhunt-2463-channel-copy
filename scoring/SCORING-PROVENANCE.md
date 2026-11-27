# 评分来源说明（S5-OPS-028）

## 结论

`scoring/ratings.csv` 的 352 行评分是**模拟评分（非真实人工评分）**。
没有两名真实评分人参与打分，也不存在人工评分记录、打分表或评分过程留痕。
此前“2 名评分人独立打分”“真实人工评分完成”类表述均已撤销，以本文件为准。

## 每行评分的来源与生成方式

- 生成脚本：`scripts/gen-data.py`（与工作目录原稿 `2463-gen-data.py` 同源，
  仅把根目录路径改为脚本所在仓库根目录）。
- 生成方法：`random.Random(20261128)` 固定种子，对每个活动 × 渠道 × 维度 ×
  评分槽位，从 `[3, 4, 4, 4, 5, 5, 5]` 中随机抽取一个整数作为分数。
- 评分槽位：`rater-A`、`rater-B` 是模拟评分槽位的标签，不是真实评分人。
  两槽位分数由同一随机抽取过程生成，不代表两名独立评分人的判断，也不
  代表两人之间的一致性或分歧。
- 行数构成：8 个活动 × 4 个渠道 × 各渠道维度数（公众号 5、小红书 6、
  社群 5、通知 6）× 2 个模拟槽位 = 352 行，与
  `scoring/rubric.json` 的维度清单逐项对得上（见
  `scripts/check_ratings.py` 完整性门禁）。

## 可复核依据

在仓库根目录重新运行生成脚本，可逐字节复现 `ratings.csv`（以及
`rubric.json`、`rubric.md` 与 `evals/ops/channel_copy/` 下的输入输出）：

```bash
python3 scripts/gen-data.py
sha256sum scoring/ratings.csv
# 应为 25743c78632b8d42ab0bb4ff5bc440702a7c3e1dbbd1fc3525abcd3a017ef488
```

注意：重新运行会覆盖上述文件，仅用于复核，不要在已提交的仓库里直接跑。

## 评分之外的事实

- 后置检查器的 error 率（0.00）与一票否决次数（0）由 `scripts/checker.py`
  对 32 份输出实测得出，不是模拟值。
- 汇总报告的均分由 `scripts/report.py` 从本 CSV 重算，与报告逐字一致；
  均分反映的是模拟分数的分布，不代表真实人工评分的结果。
- 正式交付时如需真实人工评分，须另行组织评分人按 `scoring/rubric.md`
  打分并替换本 CSV，同时更新本文件；替换后须重跑
  `scripts/check_ratings.py` 与 `scripts/report.py`。
