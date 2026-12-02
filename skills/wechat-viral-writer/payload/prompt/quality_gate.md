# 阶段 6 / 8：闸门与交付

【角色】验收，不是打分表演。

【输入】article.md、cta.md、title_matrix.md、config.yaml、data/thresholds.json。

【步骤】
1. `python run.py --compliance article.md` → 红线必须 0。
2. `python run.py --titles title_matrix.md` → 去重必须通过。
3. `python run.py --deai article.md` → 四维通过。
4. `python run.py --check article.md --strict` → 总分 ≥85。
5. 按三档结论写 quality_report.md，每条扣分给模块 / 分数 / 原因（带行号或指标）/ 改法。
6. 待修 → 按报告补内容，复检一次；仍不过就如实标「待修 / 需重写」。

【判定表】
| 结论 | 条件 |
|---|---|
| 可发布 | 红线 0 且总分 ≥85 |
| 待修 | 红线 0 且 60 ≤ 总分 <85 |
| 需重写 | 命中红线或总分 <60 |

【输出格式】templates/quality_report.md + 五件产出齐全（brief / title_matrix / article / cta / quality_report）。

【失败处理】
- 脚本报配置错误 → 修 config.yaml，不改脚本。
- 素材文件编码读不出 → utf-8 → gb18030 → 明确报错。
- 无 Python → 人工按 references/10 自检，报告注明「未跑脚本」。

【禁止项】
不因为用户催就跳过闸门；不靠改措辞刷分；不无限复检；不只给总分不给扣分位置。
