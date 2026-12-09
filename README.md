# zhuque-deai-zh

中文文本去 AI 味 —— 把被判为"疑似 AI / AI 特征"的稿子，按统计特征逐轮改到朱雀检测的人工区间。

配套脚本可直接调用朱雀文本检测模型，逐片段拿 AIGC 值，省掉手动上传 PDF 的流程。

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
完整的迭代流程、有效手段、无效手段和收敛规律见 [SKILL.md](SKILL.md)。

### 直接测文本

先在 EdgeOne 控制台创建 API Key，然后：

```bash
# Windows cmd
set ZHUQUE_API_KEY=<your-key>

# macOS / Linux
export ZHUQUE_API_KEY=<your-key>

python scripts/zhuque_check.py article.md
python scripts/zhuque_check.py article.md --no-merge   # 逐段定位，看哪一段最硬
python scripts/zhuque_check.py article.md --json       # 原始响应
```

Key 只从环境变量读取，不会写入任何文件。脚本默认只向官方 EdgeOne 网关发送 Key；如果 `--endpoint` 指向其他地址，必须显式加 `--allow-endpoint`，否则直接拒绝。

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
    └── zhuque_check.py   # 朱雀文本检测 API 客户端
```

## 诚实边界

- 检测结果是统计概率，同一篇多次读数会波动（噪声带约 ±0.04），不要拿单次最低值当基准。
- 不得编造事实：年份、数据、人名、案例必须真实；需要个人经历才能降分的句子，必须由作者本人提供。
- 平台要求勾选"AI 生成"标识的，照实勾选。本技能解决文风，不解决合规。

## License

[MIT](LICENSE)
