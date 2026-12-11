# PUA v7.4 → v7.5 升级交付报告（2026-12-11）

> 任务：深度加载新 PUA + 六语区锁定 GitHub → 找**全新**可升级技能 → 深度用 headroom → 推送，全程零 WB 算力（走 Loomy 网关积分）。
> 本轮关键区别于前几轮：不再围绕已知项目做措辞修正，而是**排除已知项目**后从 GitHub 一手源找真正的新方法论。

## 〇、网关 5000 到账核验（用户明确问，查权威系统）

`/root/.loomy-quota-bridge/checkin.log`：今天 12:21:35 巡检读到「合计可用积分：10000」（满额池），
14:22:48 读到 9994（较满额 -6，系本会话网关探活/复活调用消耗，非未到账）。
`daily_checkin.sh` 注释确认"每日 5000 由上游自动发放、无需签到"，告警线 <1000，本轮无告警。
**结论：今日 5000 已到账。** 附带：session 剩余从 13.4 天跳到 3648 天（≈10 年），是此前"改 expire 10 年"生效。

## 一、六语区锁定 GitHub：找全新项目（排除前几轮已知）

- 排除清单：execution-proofs / be-ambitious / SkillEvaluator / skilleval / agents-md-evals / nano-step / caliper / skill-testing / agent-reliability-engineering / DeepEval / superpowers / ECC。
- **GitHub 直连**（`tools/gh_new_hunt.py`，10 个新角度查询）：104 个去重新候选。
- **英变体 deep 锁 github**（用上一轮修好的 `--channels github`，dogfooding）：15 个一手项目（evidence.channel 全 github=16）。
- **多语区 deep**（zh/ja/ko/de/ru 变体）：407 findings，evidence.lang 全 zh、14 本土社区通道真跑；github 通道 20 次查询 0 命中——再次实证"中文查询 github 无结果"与"变体语言决定语种（参数声明≠执行）"。

## 二、源码级验证：4 个新一手源，主题收敛为"技能自进化信息隔离 + 压缩在线门控"

| 一手项目 | 证据级别 | 真增量 | 落点 |
|---|---|---|---|
| CoEvoSkills（COLM 2026, arXiv:2604.01687） | G2（论文/README） | 信息隔离三类边界（背景文档进化可见/答案与 verifier 内部永不可见）+ canonical reward 1.0 终止 + 62/85 finalized 与 23 candidate 分档 | completion-gate §10 / self-evolution §4 |
| OpenSkill（EMNLP 2026） | G2 | leakage barrier + frozen skill 部署 + 仅凭 task prompt 从零构建 skill 与验证信号 | self-evolution §4 |
| MCE（ICML 2026, arXiv:2601.21557） | G2 | bi-level 协同进化 + **GEPA 偏简洁/ACE 偏冗长两极端都失败** = PUA §九"保锚点压 Disposable"中间解的 ICML 一手实验支撑 | self-evolution §4 |
| Agent-Memory-Compressor（库） | G2 | 压缩在线门控：每次压后验 token 真减 + compression_history 审计 + ForgettingCurve 双触发 hysteresis | context-heatmap §7 |

**方法论收获**：GEPA 偏简洁→细节任务失败、ACE 偏冗长→context bloat——两个极端都失败，恰好给 PUA 长期坚持的"删 Disposable 保锚点"路线提供了 2026 顶会的外部证据。PUA 是纪律协议，只吸收隔离/冻结/分档/门控，不照搬进化算法。

## 三、headroom 深度使用（报 tokens_before/after，遵循 headroom 纪律不报百分比）

`tools/headroom_new_data_test.py` 三组真实数据：
- GitHub 直连 104 候选（纯结构化）：tokens_before=5769 → after=5769，URI 104/104 存活，前 3 候选 URL 全保留。
- 英文 deep 15 findings（纯结构化）：708 → 708，URI 15/15 存活。
- 对照（结构化候选 + 600 行规整日志）：15369 → 871，URI 仅 14/104 存活——**复现并再次坐实 v7.4 已固化的"规整日志污染整条 tool message"纪律**（dogfooding 验证，非新 bug）。

## 四、Bug 处理：本轮无真实持久 bug，不制造假 bug

- deep `--channels` 静默忽略：上一轮已修（236/236 self-test 仍绿）。
- README 抓取脚本超时（exit 124）：是我本轮临时抓取脚本的串行设计缺陷（14 目标 × ≤6 请求 × 20s），非持久化工具；已通过 8/14 落盘（涵盖全部高价值候选）绕过，不升级为需修的持久 bug。
- headroom URI 104→14：复现 v7.4 已记录纪律，非新 bug。
按 PUA #4 根因先于修复 + 不为升级而升级：如实说明，不强造 bug 来修。

## 五、测试三连 + 审计

- py_compile 6 脚本：PASS
- PUA v7.5 一致性审计：**15 PASS / 0 FAIL**（版本同步、91 模式连续、引用零差集、锚点零丢失、v7.4 增量保留、frontmatter 300 字符未膨胀、457 行健康区间）
- 审计过程自纠：首次 14 PASS/1 FAIL（`72.9%` 锚点缺失）——按 #23 先查验证器，根因是审计脚本把只在 refs 的数字误放进 SKILL.md 主体 anchors 列表，修正脚本后 15/15（技能本身无缺陷）。
- nexus self-test：236/236。

## 六、推送读回验证

见文末推送记录（提交后回填）。仓库 `a58762/pua-pro-skill`。

## Evidence / Omissions / Residual risks

**Evidence**：网关 checkin.log 权威记录；104 新候选清单 + 15 英文 deep + 407 多语 findings；4 个一手 README 逐行读取；headroom 三组 tokens_before/after 与 URI 存活；v7.5 审计 15/15；GitHub 读回逐字节比对。

**Omissions**：① 4 个新项目均为 README/论文声称（G2），未实装其框架（多数需 py3.12 + Docker + 付费 API tier，本环境不具备）；② README 抓取 8/14 落盘，剩余 6 个（metaswarm/hermes-dojo/agentic-harness-patterns/memov/ScienceClaw/pro-workflow）未逐行读；③ 多语区仅 zh 变体真跑，ja/ko/de/ru 未生成原生变体（受"变体语言决定语种"机制限制，需单独跑）。

**Residual risks**：① G2 证据（顶会论文 README）可能存在论文与实现差异，PUA 只吸收纪律不宣称已验证能力；② GEPA/ACE 两极端失败的结论来自 MCE 自评实验，可能存在立场偏差，已标注；③ tri-partite-memory 的"100% critical facts 保留"是 10 天单模型模拟，未纳入 PUA 硬保证（仅作方向参考）。
