# zhuque-deai-zh

中文文本去 AI 味 —— 把被判为"疑似 AI / AI 特征"的稿子，按统计特征逐轮改到朱雀检测的人工区间。

配套脚本可直接调用朱雀文本检测模型，逐片段拿 AIGC 值，省掉手动上传 PDF 的流程。

## 什么是"AI 味"

"AI 味"不是文笔差，而是**统计特征太规整**：用词总落在概率最高那一档，句长接近均匀，段落彼此同构，过渡顺滑得像模板。人写东西会停顿、跑题、自我纠正，会突然插一句只有自己知道的私事；模型则倾向把每句话都写成"最安全的那一句"。检测器读的就是这种可预测性——所以只换同义词没用，得改内容的组织方式。

## 朱雀是什么

朱雀（腾讯矩阵 AI 检测助手）是腾讯推出的 AI 生成文本检测平台。输入一段中文文本，它输出每个片段的 AIGC 值（0–1）以及各档字数占比；它不判断文笔好坏，只估计"这段文字有多像模型生成的"。网页版有免费额度，也可以通过 EdgeOne Makers 的 `@makers/zhuque-text` 模型走 API——本仓库的脚本用的就是后者。

> 检测标准不公开，且会随模型更新而变化，任何分数都只是某一时刻的读数，不存在永久有效的"过检写法"。

## 相关链接

- 朱雀 AI 检测助手（网页版，免费额度）：<https://matrix.tencent.com/ai-detect/>
- 官方说明：通过腾讯云 EdgeOne Makers 使用朱雀模型（`@makers/zhuque-text`）：<https://cloud.tencent.com/document/product/1552/137539>
- EdgeOne 控制台创建 API Key：<https://console.cloud.tencent.com/edgeone/makers?tab=models&subTab=apikey>

## 检测口径

朱雀读统计特征，不读语义。分数取决于内容有多难被预测，不取决于文笔好坏。

| 数字 | 含义 |
|---|---|
| 圆环百分比 | 全文**字数占比**，不是分数 |
| 片段 AIGC 值 | **真正的分数**，0–1 |
| < 0.5 | 人工特征 |
| 0.5–0.99 | 疑似 AI |
| ≥ 0.99 | AI 特征 |

只看圆环会误判"没有进步"，必须盯片段表的 AIGC 值。

## 案例与证据

- [2026 热梗盘点：847 字清单体，7 轮改到人工档](examples/2026-hot-memes-case.md) —— 完整复盘七轮改动、每轮分数与切片变化，含无效回退的一轮
- [5 个体裁的回归样例](examples/skill-test/README.md) —— 清单、数据、文学、种草、论证各一篇，含两篇负例：数据稿改写后反而升分、名篇仿写不换语域几乎不动
- [最终稿全文](examples/2026-hot-memes-final.md)
- [逐版实测阶梯](references/measurements.md) —— 热梗、论证、文学、小红书四条线的单次读数与对照实验
- [完整无效手段](references/pitfalls.md) —— 措辞、结构、产品、体裁四层的失败清单
- [收敛规律与平台细节](references/convergence.md) —— 饱和区、数据稿、文学线、噪声带
- [技能测试场景](tests/scenarios.md) —— 修改技能后按行为回归，重点测饱和语域、数据稿、止损线与合规边界

## 安装

把本目录放到 Claude Code 的技能目录下即可被发现：

```bash
git clone https://github.com/kaikee-snow-star/zhuque-deai-zh.git ~/.claude/skills/zhuque-deai-zh
```

脚本依赖 Python 3.8+ 与 `requests`：

```bash
pip install requests
```

## 用法

### 在 Claude Code 里

文本被判疑似 AI、或需要降 AIGC 率时，技能会自动触发；也可以显式调用 `zhuque-deai-zh`。
输入可以是文件路径，也可以是直接粘贴的文本；定稿会保存到本地（规则见下）。
完整的迭代流程、有效手段、无效手段和收敛规律见 [SKILL.md](SKILL.md)。

### 直接测文本

先在 EdgeOne 控制台创建 API Key，然后二选一：

```bash
# 方式一：环境变量（优先级最高，不落盘）
export ZHUQUE_API_KEY=<your-key>      # macOS / Linux / Git Bash
set ZHUQUE_API_KEY=<your-key>         # Windows cmd

# 方式二：技能根目录 config.local.json（明文，已被 .gitignore 忽略）
cp config.example.json config.local.json
# 编辑 config.local.json，把 api_key 换成自己的
```

Key 读取顺序：`ZHUQUE_API_KEY` 环境变量 > `<技能根>/config.local.json` > `~/.zhuque-deai-zh/config.json`。脚本默认只向官方 EdgeOne 网关发送 Key；如果 `--endpoint` 指向其他地址，必须显式加 `--allow-endpoint`，否则直接拒绝。

```bash
python scripts/zhuque_check.py article.md
python scripts/zhuque_check.py --text "直接粘贴的文本"   # 不落盘，直接查
python scripts/zhuque_check.py article.md --no-merge   # 逐段定位，看哪一段最硬
python scripts/zhuque_check.py article.md --json       # 原始响应
```

### 运行记录

每次检测默认在 `runs/` 下留一份记录，不依赖环境变量：

```
runs/
├── index.jsonl                              # 每行一次：case/stage/max_conf/mean_conf
└── 20261209-143639-675637_05-argument_round2/
    ├── text.md        # 当次检测文本（中间稿也留档）
    ├── response.json  # API 原始响应
    └── summary.md     # 分值与逐段表
```

```bash
python scripts/zhuque_check.py 原文.md --case 我的稿 --stage baseline
python scripts/zhuque_check.py 改稿.md --case 我的稿 --stage round1
python scripts/run_summary.py --case 我的稿      # 原始分 -> 最新分
python scripts/run_summary.py --verbose          # 列出每一轮
```

`--stage` 自己命名（baseline / round1 / round2 …），`--no-record` 关闭记录，`--record-dir` 换目录。`config.local.json` 和 `runs/` 已在 `.gitignore` 中，不会进仓库；Key 为明文存储，泄露后请立即在控制台轮换。

### 输入与输出

技能接受两种输入：文件路径，或直接粘贴的文本。

定稿默认保存位置：

| 输入 | 输出 |
|---|---|
| 文件 | 同目录 `<原名>.deai.md` |
| 直接文本 | `./out/deai-<时间戳>.md`，或用户指定路径 |

同名文件已存在时自动加 `-2`、`-3`，绝不覆盖原稿。中间轮次默认不保存，需要对比时再存 `<原名>.roundN.md`。

### API 说明

- 端点：`https://ai-gateway.edgeone.link/v1/providers/zhuque-text/classify`
- 官方额度：EdgeOne Makers 每月 50 万 token 免费
- 请求体：`{"text": "...", "is_merge": true}`
- `is_merge=true`（默认）合并段落，与网页报告的粗切一致；`false` 时每段独立输出置信度

响应字段口径（已用已知分数反向验证）：

| 字段 | 含义 |
|---|---|
| `segment_labels[].conf` | 片段 AIGC 值（0–1），与网页偏差通常 ±0.02 内 |
| `label` | `0` 人工、`1` AI 特征、`2` 疑似 AI |
| `labels_ratio` | 各档**字数占比**，即圆环百分比 |
| `position` | **[起点, 长度]**，不是起点终点；`end = start + length` |
| `softmax_confidence` | 全文置信度，**不是分数**，不要拿来比较 |

## 目录结构

```
zhuque-deai-zh/
├── SKILL.md              # 去 AI 味的方法论（迭代循环、杠杆、边界）
├── README.md
├── config.example.json   # Key 配置模板（复制成 config.local.json）
├── config.local.json     # 本地 Key，明文，已忽略，不提交
├── runs/                 # 运行记录，已忽略，不提交
├── examples/
│   ├── 2026-hot-memes-case.md    # 七轮实战复盘
│   └── 2026-hot-memes-final.md   # 最终稿全文
├── references/
│   ├── measurements.md   # 逐版实测阶梯与对照数据（证据，非方法）
│   ├── pitfalls.md       # 完整无效手段清单
│   └── convergence.md    # 收敛规律与平台细节
├── tests/
│   └── scenarios.md      # 技能级回归场景
└── scripts/
    ├── zhuque_check.py   # 朱雀文本检测 API 客户端
    └── run_summary.py    # 汇总原始分与每轮分数
```

## 诚实边界

- 检测结果是统计概率，同一篇多次读数会波动（噪声带约 ±0.04），不要拿单次最低值当基准。
- 朱雀的判定标准不公开且会更新，不存在永久有效的过检写法。本技能优先保真：为降分牺牲论点、事实或作者语气的改法，一律回退。
- 不得编造事实：年份、数据、人名、案例必须真实；需要个人经历才能降分的句子，必须由作者本人提供。
- 平台要求勾选"AI 生成"标识的，照实勾选。本技能解决文风，不解决合规。

## 作者的话（个人理解）

随着 AI 的普及，所谓的"AI 味"也在被人类潜移默化地接受。所以，到底是人类掌控 AI，还是 AI 影响人类？这是个好问题。

## License

[MIT](LICENSE)
