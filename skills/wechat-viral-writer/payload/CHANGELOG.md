# CHANGELOG

## 2.0.0 — 2026-11-27

技能名 `wechat-viral-writer` 未变。本次为**不兼容的能力重构**：v1 的假实现与合规红线全部清除，不是加文件凑数。

### 定位变化

从「Python 模板拼接 + 洗稿 + 焦虑营销 + 硬编码带货」改为「Agent 负责写、脚本负责验」：
一个主题 → 标题矩阵（8 类句式去重）→ 原创长文 → 去 AI 味 → 合规扫描 → 100 分闸门 → 可发布成品。

### 删除 / 改造（最关键）

| 文件 | v1 做了什么 | v2 处理 |
|---|---|---|
| `run.py` | `generate_article()` 用 4 段模板拼约 200 字假文章，却宣称输出 3000 字 | **删除生成实现**，改为质检 CLI 入口（路径保留、不再写文章）。这是 v1 在 no-skill 对照实验里负增益的根源 |
| `run.py:generate_titles` | 从 8 个模板 `random.choice` 抽 20 次，必然重复 | 删除；改为 `title_dedupe.py` 的 8 类句式 + 碰撞检测 |
| `rewrite_prompt.txt` | 「深度洗稿」「不得出现连续 8 字相同」「像真人写的」 | 重写为**结构化原创重写协议**：只取结构与事实，丢弃原句，用自己的素材；明确拒绝规避原创检测 |
| `prompt.txt` | 「制造焦虑 / 反常识」「每 300 字必须有一个情绪点」 | 重写：情绪张力必须有真实素材支撑，禁止制造焦虑与无来源数字 |
| `config.yaml` | 定义 20 个参数，`run.py` 完全不读 | 重写为唯一默认值来源，`run.py` 启动加载并校验 |
| `hook/title_hook.py` | 给每个标题硬套「【必看】（90%的人不知道）」 | 改为标题合规与去重**只读检测** |
| `hook/emotion_hook.py` | `text.replace("很多人", "绝大多数普通人")` | 改为情绪话术密度**只读检测** |
| `hook/sell_hook.py` | 硬编码「已经帮我提升效率3倍」（虚假功效断言） | 改为 CTA 合规**只读检测** |
| `hook/` 三个文件 | 从未被 `run.py` import（死代码） | 加入 `__init__.py`，由 `check_article.py` 实际调用，附单元测试入口 |

> 删除生成实现是刻意的：保留它，模型会继续调用模板拼接，装了技能比不装更差。

### 新增（核心机制）

- **100 分发布闸门**：A 结构 20 / B 内容 30 / C 表达 25 / D 合规 15 / E 平台 10；7 项一票否决；三档结论（可发布 / 待修 / 需重写）；复检仅一次。
- **标题矩阵去重**：8 类句式 × 每类 ≤2 条，模板碰撞 + 字面相似度（阈值外置 `data/thresholds.json`）。
- **结构化原创重写协议**：B 模式四步，只取结构与可核验事实，禁止伪装真实经历。
- **合规红线扫描**：`absolute` / `claim` 判红线，`anxiety` / `induce` 判扣分；广告法极限词、功效保证、诱导分享全覆盖。
- **去 AI 味四维**：套话词、句长方差、序列词、空泛修饰分别有量化阈值，三轮法（砍 / 换 / 调）。
- **no-skill 对照实验协议**：`evaluation/benchmark-protocol.md`，给出配对盲评与增益计算公式。

### 新增（文件）

- `references/` 12 篇方法论文档（选题、标题、钩子、12 种骨架、情绪边界、去 AI 味、重写协议、转化合规、平台规格、评分卡、反模式 FAQ、对照实验）。
- `prompt/` 9 份提示词，**保留 v1 的 `prompt.txt` / `rewrite_prompt.txt` 路径**以向后兼容，内容全部重写；每份含角色、输入、步骤、判定表、失败处理、禁止项。
- `scripts/` 6 个脚本（含 `common.py` 共享层）：`check_article.py` / `compliance_scan.py` / `title_dedupe.py` / `deai_scan.py` / `make_icon.py`。全部纯标准库、离线、只读输入、只写指定输出（`make_icon.py` 仅构建时用 Pillow）。
- `data/` 4 个数据文件：AI 味词表、违禁词规则、质检阈值、标题句式库。
- `templates/` 5 个交付模板；`examples/` 4 个样例（含 v1 真实输出作反例）；`evaluation/` 2 份评估文档。
- `assets/` 图标 SVG 源 + 4 尺寸 PNG + 透明底稿。
- `LICENSE`（MIT）、`README.md`、`SKILL.md` 按 SkillHub 字段规范补齐 frontmatter。

### 兼容性

- 技能名不变：`wechat-viral-writer`。
- 输入主参数 `topic` 不变；`goal / audience / style / length / source / platform / cta` 为新增可选参数。
- `prompt.txt`、`rewrite_prompt.txt`、`hook/*.py`、`run.py`、`config.yaml` 路径全部保留，老调用不会 404（但 `run.py` 语义已从「生成」变为「验收」）。
- `version` 从 `1.0` 改为语义化 `2.0.0`。

### 已知

- 【存疑】平台 AI 评分由 SkillHub 侧评测产出，E 维度依赖 no-skill 对照实验 + 盲评，作者无法预先自证，本技能不承诺具体分数。
- `homepage` 字段刻意留空：填错会成为死链，请在发布前按后台真实详情页 URL 补上。

---

## 1.0.0 — 初版

- 8 个扁平文件：SKILL.md、config.yaml、prompt.txt、rewrite_prompt.txt、run.py、3 个 hook。
- 能力声称：20 个爆款标题、热点选题、洗稿重写、情绪增强、带货转化。
- 实际：模板拼接约 200 字假文章、标题随机重复、配置未读、hook 为死代码、含洗稿与虚假功效表述。
