# wechat-viral-writer 2.0.0

公众号爆款写作引擎：一个主题 → 标题矩阵 + 原创长文 + 合规转化 + 100 分发布闸门。

- 技能名自 1.0 起未变：`wechat-viral-writer`
- 版本：2.0.0（不兼容重构，见 `CHANGELOG.md`）
- 许可：MIT
- 依赖：**运行时零第三方包、离线、无 API 密钥**（仅 `scripts/make_icon.py` 构建图标时需要 Pillow）

## 30 秒上手
```bash
python run.py --config                  # 校验配置
python run.py --self-test              # 正反例回归
python run.py --check article.md --strict
python run.py --compliance article.md
python run.py --titles title_matrix.md
python run.py --deai article.md
```

正文由 Agent 按 `prompt/` 生成；`run.py` **不写文章**，只负责验收。
v1 用 Python 模板拼接正文是效果负增益的根源，2.0 已删除该实现。

## 目录
| 目录 | 内容 |
|---|---|
| `references/` | 12 篇方法论 |
| `prompt/` | 7 份阶段提示词（根目录 `prompt.txt` / `rewrite_prompt.txt` 保留 v1 路径） |
| `hook/` | 3 个只读校验函数（v1 的改写型死代码已改造） |
| `scripts/` | 6 个脚本，纯标准库 |
| `data/` | 词表、阈值、违规规则、标题句式 |
| `templates/` | 5 个交付模板 |
| `examples/` | 正例、v1 反例、重写前后对照 |
| `evaluation/` | 测试用例与 no-skill 对照实验协议 |
| `assets/` | 图标 SVG + 多尺寸 PNG |

## 三条底线
1. 不洗稿、不帮用户规避原创检测。
2. 不制造焦虑、不承诺功效或收益、不编造数据或经历。
3. 闸门未过不得标「可发布」。

## 发布
见上级目录 `升级说明.md`。`homepage` 字段刻意留空，发布前按后台真实详情页 URL 补上。

【存疑】平台 AI 评分由 SkillHub 侧评测产出，本技能不承诺具体分数。
