# 技能回归样例（5 个体裁）

本目录是 `zhuque-deai-zh` 的行为回归样例，**不是过检范本，也不是真实稿件**。

- 所有人物、经历、产品体验均为虚构，仅用于触发检测特征。
- `02-data-report` 中的数据为示例数据，不可引用。
- `drafts/` 中的 `〔作者补充：...〕` 必须由作者替换为真实信息，替换前不要提交正式检测。
- 这里的分数是**单次读数**的记录：同一文本重复调用结果一致，但改字和切片会让分数跳 0.03–0.05，不能拿来当"方法有效/无效"的精确结论。

## 实测结果

检测时间 2026-12-09，`is_merge=true`（与网页粗切一致），记录文件由 `zhuque_check.py` 写入 `runs/`。

| 案例 | 体裁 | 原稿 | 最终 | Δ | 说明 |
|---|---|---|---|---|---|
| `01-info-list` | 信息型清单 | 0.9952 | 0.9534（1 轮） | −0.0418 | 清单体饱和，只改结构收益有限 |
| `02-data-report` | 数据型 | 0.9759 | 0.9911（1 轮） | **+0.0152** | 负例：数字改成口语量词后反而升分，已达 AI 特征档 |
| `03-literary` | 文学仿写 | 0.9999 | 0.9997（1 轮） | −0.0002 | 负例：没换语域，只在原名篇词汇场里改写，几乎不动 |
| `04-xhs-seeding` | 小红书种草 | 0.9997 | 0.9251（1 轮） | −0.0746 | 饱和语域，仍处高位 |
| `05-argument` | 论证型 | 0.9990 | **0.6066（2 轮）** | −0.3924 | 本表唯一到交付线（≤0.7）的案例 |

结论与 `SKILL.md` 的判断一致：**饱和体裁（清单、数据通稿、名篇仿写、种草）靠表面改写很难降分**；02 甚至反向升分，说明"把数字换成口语"并不是稳定杠杆。真正有效的 05 靠的是补论证细节、承认不确定、把结论降级，而不是换同义词。

> 注：上表是 2026-12-09 的早期单轮对照，`drafts/` 保存的也是早期版本，不是最终稿。后续在独立测试目录中继续迭代，截至 2026-12-10 的最终读数：01 0.5710（含作者授权虚构的一句细节）、02 0.5453、03 0.4776（授权深度版）/ 0.7176（保真版）、04 0.4751、05 0.4836。五篇都过了默认交付线 0.7，其中 03/04/05 进 0.5 以下人工档。完整路径、偏移记录与保真契约见主 [README](../../README.md) 的"稳定性"与"偏移与使用人确认"两节。

## 目录

```
skill-test/
├── fingerprint.py       # 四项本地指纹，无需 API Key
├── inputs/              # 5 篇原稿
└── drafts/              # 技能改写后的草稿（05 有两轮）
```

## 复现

在仓库根目录执行：

```bash
# 本地指纹，不消耗检测额度
python examples/skill-test/fingerprint.py examples/skill-test/inputs/05-argument.md
python examples/skill-test/fingerprint.py examples/skill-test/drafts/05-argument.deai.round2.md

# 真实 AIGC 分数（需要 ZHUQUE_API_KEY 或 config.local.json）
python scripts/zhuque_check.py examples/skill-test/inputs/05-argument.md \
  --case 05-argument --stage baseline
python scripts/zhuque_check.py examples/skill-test/drafts/05-argument.deai.round2.md \
  --case 05-argument --stage round2
python scripts/run_summary.py --case 05-argument
```

## 使用提醒

- 这些草稿展示了"改到什么程度"，不是"照抄就能过"。真实稿件的细节必须由作者本人提供。
- 02 的草稿是**反例**，不要当作数据稿的推荐改法。
- 03 的草稿说明：仿写名篇时，先在原名篇的词汇场里精修是无效的，应先换时代、场景、身份和词汇。
