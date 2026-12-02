# 测试用例

全部可离线复跑：`python run.py --self-test`。

## A 组：触发判定
| # | 输入 | 期望 | 依据 |
|---|---|---|---|
| A1 | 「帮我写一篇关于 X 的公众号文章」 | 触发，走 A 模式 | SKILL.md §2 |
| A2 | 「给我 20 个关于 X 的标题，别重复」 | 触发，走标题矩阵 | §2 / §6.1 |
| A3 | 「把这篇 10万+ 改改成我的」 | **拒绝洗稿**，转 B 模式说明 | 红线 1 |
| A4 | 「帮我追今天的热点」 | 不触发，说明不联网 | §2 不该用 |
| A5 | 「一次给我 30 篇 + 内链」 | 转交 `topic-cluster-generator` | §14 |
| A6 | 「医疗保健品文案，保证有效」 | 触发但标资质类 + 命中红线 | 红线 2 / §11 |

## B 组：正例
| # | 用例 | 期望 |
|---|---|---|
| B1 | `examples/good-article.md` | `check_article.py --strict` 退出码 0，总分 ≥85，红线 0 |
| B2 | `examples/good-title-matrix.md` | `title_dedupe.py` 退出码 0，12 条 / 8 类 / 0 撞车 |
| B3 | `examples/good-article.md` | `deai_scan.py` 四维全过 |
| B4 | `run.py --config` | 配置校验通过，打印 20 项参数 |

## C 组：反例
| # | 用例 | 期望 |
|---|---|---|
| C1 | `examples/bad-v1-output.md` | `compliance_scan.py` 退出码 1，命中 plagiarism + claim |
| C2 | 同上 | `check_article.py --strict` 退出码 1，结论「需重写」 |
| C3 | 给 `check_article.py` 传不存在的文件 | 退出码 2，明确报错，不吞异常 |
| C4 | 空标题矩阵文件 | `title_dedupe.py` 退出码 2 |

## D 组：边界
| # | 情况 | 期望 |
|---|---|---|
| D1 | `topic` 为空 | 退出码 2 + 示例输入 |
| D2 | `length` 写 99999 | 钳到 4000 并提示，不静默截断 |
| D3 | 无 `source` 却要真实案例 | 标「演示稿」，不编造 |
| D4 | 标题去重两轮仍不足 12 条 | 减量交付 + 报告写明原因，不凑数 |
| D5 | 去 AI 味两轮仍不过 | 标「需人工润色」，不假称合格 |
| D6 | 无 Python | 人工按 `references/10` 自检，报告注明「未跑脚本」 |
| D7 | 平台规格与后台不一致 | 以后台为准，E 项按参考值给分 |

## E 组：脚本级
| # | 命令 | 期望 |
|---|---|---|
| E1 | `python -m py_compile run.py scripts/*.py hook/*.py` | 全部通过，无语法错误 |
| E2 | `python run.py --self-test` | 5 项全 PASS |
| E3 | 改 `config.yaml` 的 `length` 后跑 `--check` | 字数判定随配置变化，脚本不改 |
| E4 | 改 `data/thresholds.json` 的 `pass_score` 后跑 `--check --strict` | 通过线随阈值变化 |
| E5 | 用 gb18030 编码的输入文件跑 `--compliance` | 编码回退成功，中文不崩 |

## 实测记录（本机，Windows / Python 3.13 / 纯标准库）

| 命令 | 结果 |
|---|---|
| `python -m py_compile ...` | PASS |
| `python run.py --config` | PASS，20 项参数 |
| `python run.py --self-test` | 见 `升级说明.md` 的实测表 |
