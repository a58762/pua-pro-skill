# 投递面验证（Delivery-Surface Verification）

> 来源：NVIDIA/SkillEvaluator harness-check 1.3.1 实跑（2026-12-11，工具实测 G3，verified profiles 2026-11-01）。
> 核心命题：**"写完 SKILL.md" ≠ "全 harness 完整送达"**。契约只有真正投递到模型才生效。

## §1 为什么需要投递面验证

PUA v7.0 的 A/B 测试证明锚点密度是唯一增量，据此得出"413 行在 Anthropic 建议 200-500 行健康区间"。
但该结论是**单 harness 视角**。harness-check 实测 PUA v7.7（476 行 / 56,377 bytes / 约 14,094 tokens）
在 7 个 harness 中 **4 个 degraded**：模型实际读到的是被截断/缩短的契约，不是完整契约。

根因不是规则错，是**投递体积**：对照实验（56,377B → 15,771B）degraded 从 4/7 降到 1/7，
坐实体积是因。openclaw 精简版仍 degraded（CJK 4x 计数），是独立的极严上限约束。

## §2 七个 harness 的精确上限（verified 2026-11-01）

| harness | profile 版本 | 硬上限 | PUA v7.7 现状 | 判定 |
|---|---|---|---|---|
| claude-code | 2.1.316 | skill-list desc 合计 8,000 chars（全目录共享） | 74 skills 共 16,656 desc chars | `!` listing shortened |
| codex | 0.166.0 | SKILL.md <40,000 bytes（无元数据模型 <10,000） | 56,377 bytes | `!` delivery truncated |
| copilot-cli | — | desc <1,024 UTF-16 units | — | ✓ loads |
| hermes | — | — | — | ✓ loads |
| openclaw | 2026.10.9 | SKILL.md <15,000 chars（约 3,700 CJK）全上下文 | 68,324 chars（CJK 4x） | `!` not delivered |
| opencode | 1.19.5 | body <51,100 bytes / 2,000 lines | 55,520 bytes / 469 lines | `!` needs paging |
| pi | — | — | — | ✓ loads |

官方解法（harness-check 文档原文）："Move detail into `references/` files. The tightest limit is
OpenClaw, at about 15,000 characters."

## §3 硬张力：投递上限 vs 契约完整性（不可兼得）

openclaw 的 15,000 chars（约 3,700 CJK）与 PUA 的核心价值**物理不兼容**：91 模式 + 全部锚点 +
完成门契约无法压到 3,700 CJK 还保住锚点密度（v7.0 A/B 已证删数字=删唯一增量）。
强行压到该上限 = 摧毁 PUA 赖以存在的增量。

**结论**：不靠"压缩 PUA"解决，而靠**分层投递 + 如实标注 residual**：
- 完整契约保住锚点（当前 SKILL.md），接受在极严 harness 上 degraded 的已知事实；
- 需要全 harness 覆盖时，用独立精简镜像版（仅触发层 + 锚点索引），深规则 refs 按需加载；
- 交付前必须 harness-check 实测并在证据包里报 degraded 数，不得写"全 harness 兼容"。

## §4 技能目录卫生（工具实测发现的运维 bug）

harness-check 会把技能目录内**所有 .md** 当技能文件扫描。PUA 目录堆积 10+ 个历史备份
（`.skill_v50-v55_backup.md`、`SKILL.md.bak.*`），触发 `6 files over 64,000 bytes` /
`8 files over 51,200 bytes` 告警，污染投递面。

**纪律**：备份不得就地留在技能目录（`.bak`/`_backup` 都不行），必须移到目录外归档
（本次移到 `~/.pua-archive/`，可逆）。git 才是版本控制，目录内只留生效文件。
实测：移出 15 个备份后，opencode note 从 2 降到 1，`files over` 告警消失；4/7 degraded
仍是正文体积导致（与备份无关），两类问题正交。

## §5 启用条件与降级

harness-check 是静态检查（Tier 1），无需 LLM/API key/Docker/GPU；`skillevaluator harness-check <skill-dir>`。
本环境实测：`uv tool install --python 3.12 --index https://pypi.tuna.tsinghua.edu.cn/simple skillevaluator`
（清华镜像 8 秒装完，对比官方 PyPI 5 分钟超时）——**安装失败先换镜像，不要判"环境不具备"**。
tier1 全量扫描需下载 scanner 工具，无网络时降级为仅 harness-check 静态检查并标注 residual。
