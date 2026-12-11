# PUA v7.2 → v7.3 升级交付报告（2026-12-09）

> 任务：深度加载 PUA + 多语种锁定 GitHub 找可升级技能 + 修 bug + 推送 + 零算力 + 深度用 headroom。
> 全程零 WB 算力：检索走 deep-search-nexus 零额度通道，headroom 本地进程内压缩，判定为确定性手段。

## 一、完成清单（PUA #11，逐项过门）

| # | 项 | 状态 | 证据 |
|---|---|---|---|
| 1 | 多语区 GitHub 一手源搜索 | ✅ | GitHub 直连 50 命中/48 唯一；英文 deep 266 findings/45 github 一手；中文 deep 320 findings |
| 2 | headroom 压缩真实数据记录边界 | ✅ | 规整 JSON 49.8%/52.8%，散文 README 0% |
| 3 | 逐行读一手 SKILL/README 验证蒸馏 | ✅ | 12 个 README 全文落盘 candidate_readmes/，逐行读 6 个关键项目 |
| 4 | 根因定性并修 bug | ✅ | deep `--channels` 被静默忽略：对照实验+AST 定性→3 处补丁→236/236 |
| 5 | 测试三连 + v7.3 一致性审计 | ✅ | 语法 PASS / 审计 13 PASS 0 FAIL / self-test 236/236 |
| 6 | 推送 GitHub 并读回验证 | ⏳ | 见文末推送记录 |

## 二、语区真实性核验（PUA #3 铁律：参数≠执行，回读 evidence.lang）

| 检索 | 传入 --langs | 实际 evidence.lang | github 通道命中 | 结论 |
|---|---|---|---|---|
| 英文 deep | en,zh,ja,ko,de,ru | **全部 en** | 45 | 变体全英文→detect_variant_lang 路由到 en；多语种参数未生效 |
| 中文 deep | zh,en | **全部 zh** | **0** | 中文变体触发 zh，14 本土社区通道真跑；github 中文查询 0 命中 |
| GitHub 直连 | en + `--channels github` | en | 48 | search 模式 channels 生效，锁 github 一手源 |

**根因**：deep_hunt 用 `detect_variant_lang(v)` 按变体语言路由（源码 1415-1416 行），语种由变体语言决定，不由 `--langs` 参数决定。
**诚实边界**：GitHub 仓库名/描述以英文为主，锁定 GitHub 一手源必须用英文查询；中文查询只能覆盖本土社区（juejin/csdn/segmentfault/gitee/sov2ex），github 通道 0 命中。两者互补，非替代。

## 三、可升级 PUA 的一手源增量（逐行读 README 验证后蒸馏）

| 一手项目 | 增量 | 落入位置 |
|---|---|---|
| zaxardery8011-design/execution-proofs | 完成声明四态判定 + freshness 双基线 + 三层诚实边界 + 静默失败五形态 | completion-gate.md §8，#23 锚点 |
| nano-step/eval-harness | 五态 result（缺证据≠pass≠0）+ hash 共现≠因果 + generator 不自批 | completion-gate.md §8b，#23 锚点 |
| alexpiar/be-ambitious-harness | 约束饱和 5-6 硬数字（k=8 时 41%/5.7%）+ self-preference bias + gate 三结果 + 诚实 eval 边界 | eval-calibration.md，#43 锚点 |
| NVIDIA/SkillEvaluator | harness description 按 UTF-16 单位计数 + 加载矩阵 + 三层 tier | skill-engineering.md §2f，#41 锚点 |
| perron/skilleval | 六种确定性 check 无 LLM judge 的 A/B | skill-engineering.md §2f，#41 锚点 |
| vltansky/agents-md-evals | Keep Test 六准则 + 25/26 断言 A/B 无差异（外部互证 v6.0-lean 结论） | skill-engineering.md §2f，#41 锚点 |

**外部互证亮点**：agents-md-evals 的"25/26 断言在有/无 755 行指令文件下同样通过"与 PUA v6.0-lean 的 A/B 盲评"知识已内化基座"结论独立吻合——技能的价值在可复核锚点密度而非让模型答对，再获一手外部证据。

## 四、修复的 bug

**deep-search-nexus `--channels` 被静默忽略**
- 根因：`deep_hunt` 函数签名无 channels 参数，CLI 在 deep 分支调用时未传；`--channels` 只作用于 search 分支。对照实验：加/不加 `--channels github` 返回完全相同的 13 个通道。
- 修复：deep_hunt 加 channels 参数 + 矩阵构建时按 LANG_ENGINE 顺序取交集 + CLI 传参 + 2 条回归断言（inspect.signature 结构性检查）。
- 三连：py_compile PASS / self-test 236/236（原 234）/ 对照实验加参数后仅剩 `['github']`，行为差异可观测。
- 备份：`scripts/nexus.py.bak_20261209`（可逆性 #71）。

## 五、headroom 边界证据（深度使用）

| 内容 | tokens before→after | 压缩率 | 定性 |
|---|---|---|---|
| GitHub 直连 JSON | 759→592 | 22.0% | 规整结构可压 |
| google 噪音 JSON | 6524→3875 | 40.6% | 规整结构可压 |
| 英文 deep 134KB JSON | 37994→19078 | 49.8% | 规整结构可压 |
| 中文 deep 166KB JSON | 49939→23568 | 52.8% | 规整结构可压（语言无关） |
| be-ambitious README（散文） | 6458→6458 | 0% | 散文不可压，预期行为 |

再次坐实：headroom 压缩由**行结构规整度**决定，与语言无关；中文规整 JSON 同样可压 52.8%，散文 README 0%。

## 六、验收证据包（PUA #36）

- **Evidence**：GitHub API 50/48、英文 deep 45 github 一手、中文 deep 14 本土通道、12 README 落盘、6 处 SKILL/refs 精确编辑、审计 13/13、self-test 236/236。
- **Omissions**：SkillEvaluator CLI 未实际安装运行（Python 3.12-3.14 要求 + 付费 tier3，本环境不具备）；仅逐行读 README + 引用的一手研究，未逐行读各项目 SKILL.md 源码全文。
- **Residual risks**：①中文 github 0 命中是 GitHub 索引语言特性，非检索失败，但意味着中文一手项目覆盖不足；②负向指令/约束饱和证据多为单模型预印本，证据级别低，已标注；③be-ambitious 自身 eval 只跑 2/8 任务且换序后出现 position effect，其方法论按"纪律而非深度"采信。

## 七、推送记录

见下方推送读回验证结果（提交 SHA、SKILL.md 字节数、版本号、关键 refs）。
