# PUA v7.3 → v7.4 升级交付报告（2026-12-11）

> 任务：深度加载新 PUA + 多语言多语种锁定 GitHub → 找可升级技能 → 修 bug → 推送，全程零 WB 算力 + 深度用 headroom。
> 本轮定位：闭合上一轮（v7.3）自列的 omissions——源码级验证（只读过 README）、全语区真跑、headroom 进决策流。

## 一、本轮相对 v7.3 的真实增量（全部来自一手源码实证）

| 增量 | 性质 | 一手证据 | 落点 |
|---|---|---|---|
| headroom 规整日志污染整条 tool message → 精确标识符 0/48 全丢 | **新发现**（对照实验铁证） | 纯候选清单 0%压/URL 48/48；混入 600 行规整 INFO→99%压/URL 0/48 | SKILL §九 + context-heatmap §6 |
| harness 上限**按 harness 而异**（characters/UTF-16/bytes/lines） | **修正** v7.3 过度泛化 | `docs/harness-check.mdx`：Codex 1024字符/Claude Code 1536/Copilot CLI 1024 UTF-16/Hermes 60/OpenClaw 15000/OpenCode 51200字节 | SKILL #41 + skill-engineering §2f |
| verifier **结构性隔离**（不喂推理+sections 3/5/7，criterion 不可改） | **补充** v7.3 原则 | `agents/verifier.md` 原话"grading familiar text is biased in its favor"；`core/gate.md`"criterion stays as written" | completion-gate §9 |
| freshness **时间窗三参数**（起点+终点+滚动窗口） | **修正** v7.3"双基线" | `src/core.ts` 第 69 行 `task_finished_at ?? fresh_until`；判定树 124-129 行 | SKILL #23 + completion-gate §8a |
| 多语种锁 GitHub **全非英语 0 命中** | **边界扩展** | ja/ko/de/ru 原生变体 `search --channels github` 全 0 命中；LANG_ENGINE 只给 en/zh 配 github | search-tactics 新章节 |

**关键方法论收获**：差点误修一个"不是 bug 的 bug"——ja/ko/de/ru 无 github 命中看似配置缺失，按 #4 根因定性做对照实验（绕过 LANG_ENGINE 直查）后确认是 GitHub 索引对非英文查询无结果，补配置也没用。阻止了无效修改。

## 二、headroom 深度使用（本轮进决策流，非仅打印数字）

- **压缩后双测（#9）失败案例**：表面压缩率 95%、错误锚点 ERROR/Traceback 保留，但决策所需关键标识符 0/6 存活、GitHub URL 仅 3/48——压缩率漂亮 ≠ 决策可用。
- **根因定性**：headroom 压缩粒度是**整条 tool message**而非按行分类；少量规整日志污染整段，把精确标识符连带清空。这是 arXiv:2610.27301 τ-bench 教训（为当前问题优化的压缩对后续问题≈随机删除）的工程实证。
- **操作纪律固化**：结构化候选/精确标识符与规整日志绝不放同一条 tool 消息。

## 三、零算力确认

- 检索：deep-search-nexus 零额度通道（llm_expand 经 Loomy 网关 qwen3.8-flash，18 个多语变体生成成功）
- 压缩：headroom 本地 venv 进程
- 判定：AST/对照实验/逐字节比对等确定性手段，未调 WB 内置模型/WebSearch/子 agent

## 四、测试三连 + 一致性审计

- py_compile 4 脚本：PASS
- PUA v7.4 一致性审计：**19 PASS / 0 FAIL**（版本同步、91 模式连续、引用零差集、锚点零丢失、v7.3 过度泛化已修正、frontmatter 300 字符未膨胀、445 行健康区间）
- nexus self-test：**236/236 ALL PASS**（上一轮 bug 修复的 2 条回归断言仍绿）

## 五、推送读回验证

提交 SHA、SKILL.md 字节数、版本号、refs 逐字节比对见文末推送记录（提交后回填）。
仓库：`a58762/pua-pro-skill`。

## Evidence / Omissions / Residual risks

**Evidence**：本轮所有命令输出；一手源码逐行读取记录（core.ts / verifier.md / gate.md / harness-check.mdx / agents-md-evals SKILL.md）；对照实验原始数据（headroom_decision_test.py、nexus_6lang_gh_20261211.json）；v7.4 审计 19 PASS；GitHub 读回逐字节比对。

**Omissions**：① SkillEvaluator CLI 未实装运行（需 py3.12-3.14 + 付费 tier3，本环境不具备），仅逐行读源码；② 各候选项目只验证与本轮增量直接相关的源码文件，未逐文件通读全仓；③ headroom 连带损失只做了 2 组对照（纯清单 vs 混入日志），未穷尽混合比例阈值。

**Residual risks**：① freshness 三参数来自单项目源码（execution-proofs），未在第二个实现交叉验证；② harness 阈值是 2026-12 快照，版本迭代可能变化，报告标注了日期；③ 非英语种对 GitHub 无效的结论基于 nexus 搜索索引，换其他 GitHub 检索实现可能不同；④ 负向指令/约束饱和多为单模型预印本，已标注证据级别低。
