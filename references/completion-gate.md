# 完成门与反合理化拦截(completion-gate)

> SKILL.md §四 #91 的操作级展开。
> 来源:用户安装的新技能 `superpowers`(obra/superpowers)源码逆向——
> `verification-before-completion` / `writing-skills` / `systematic-debugging` / `diagnosing-superpowers`。
> 与 PUA §三反射门、#4根因定性、#7验证证据、#23后置条件、#42 A/B eval、#81四层诊断同源;
> 本文件不重复道理,只补**可强制执行的硬钩子与操作模板**。

## §1 The Iron Law(铁律)

```
NO COMPLETION CLAIMS WITHOUT FRESH VERIFICATION EVIDENCE
NO FIXES WITHOUT ROOT CAUSE INVESTIGATION FIRST
```

- **违反字面 = 违反精神**:换措辞、 paraphrase、只说暗示成功的词,一律算违规。
- "本次消息里没跑过验证命令,就不能声称通过"——上一次运行结果不算。

## §2 Gate Function(完成前 5 步门)

声明任何"完成/修好/通过"之前,顺序执行,跳过任一步 = 谎报:

1. **IDENTIFY**:什么命令能证明这个声明?
2. **RUN**:跑完整命令(新鲜、完整,不是部分)。
3. **READ**:读全部输出,看退出码,数失败数。
4. **VERIFY**:输出是否证实声明?
   - 否 → 用证据陈述真实状态
   - 是 → 带证据陈述声明
5. **ONLY THEN**:才可以说。

**红旗词(出现即 STOP)**:should / probably / seems to / "应该没问题" / "大概" / "看起来";
"Great!" / "Perfect!" / "Done!" 等满足感表达;提交/推送/PR 前的任何正向状态陈述。

## §3 反合理化拦截表(完成前自查)

| 自我合理化 | 反制 |
|---|---|
| "应该没问题了" | RUN 验证命令 |
| "我很有信心" | 信心 ≠ 证据 |
| "就这一次" | 无例外 |
| "linter 过了" | linter ≠ 编译器 |
| "agent 说成功" | 独立验证(查 VCS diff / 读回权威系统) |
| "我累了" | 疲惫 ≠ 借口 |
| "部分检查够了" | 部分证明不了任何事 |
| "换种说法规则就不适用了" | 精神高于字面 |
| "测试写过一次通过了" | 回归测试要走 red-green 闭环(§4) |

## §4 技能 TDD:RED-GREEN 闭环(#42 的操作化)

写/改技能前:**先跑无技能基线(RED)**——让 agent 在没有该技能时执行压力场景,
记录它具体怎么违反规则、用了哪些合理化借口;然后写技能(GREEN),再跑同一场景看是否遵守;
没过就找新漏洞补上再验。

- **没看过 agent 无技能时失败,就不知道技能教对了没有。**
- 技能是"经过验证技术的参考指南",不是"某次怎么解决的叙事"。
- 能用 regex/校验自动化的机械约束 → 写成代码,别浪费文档;技能只留判断类内容。

**§4b RED-GREEN 流水线工程化(源自 ECC v2.0,方法论蒸馏)**:把上面的 RED→GREEN 做成
可重复流水线而非一次性动作——(1)固定压力场景集(应触发/不应触发/边界三类,见
skill-engineering.md §2)作为 RED 基线;(2)每项改动后自动重跑同一场景集(GREEN);
(3)新增失败即转回归用例加入场景集,集合只增不减;(4)three-gate 顺序=静态检查
(schema/lint/harness-check)→行为检查(有 vs 无 A/B)→完成门(#91 五步),任一不过即停。
工程化增量 = 把"某次记得跑"变成"每次改技能流水线自动跑";与 §4 同源,只补流水线与
回归集合持久化,不重复"先看失败再写技能"的道理。

## §5 多组件边界插桩模板(#81 的操作化)

多组件系统(CI→build→sign、API→service→DB、daemon→CLI→文件)在提修复前,
**先在每个组件边界插桩**,跑一次看断在哪层,再定位该层:

```
边界1 入口:  记录进入组件的数据(环境变量/配置/参数)是否 SET
边界2 出口:  记录组件输出的数据
边界3 传播:  验证配置/状态在层间是否传递
边界4 落点:  检查各层实际状态(文件/DB/签名)
→ 跑一次 → 证据显示 WHERE 断 → 分析 → 只查该组件
```

真实判例:20261209 跨进程凭证写竞争——先在 `accounts.json` mtime/网关启动时刻/verify 输出
三处插桩,才定位到 daemon tick 与 CLI verify 的 read-modify-write lost update(#81 因果层)。

## §6 与现有条目的边界(不重复)

| 本文件 | 已在 PUA 正文 |
|---|---|
| Iron Law / Gate Function | §三反射门、#7验证证据、#23后置条件 |
| 反合理化表 | §五事前反模式(但那是动手前,本文件是完成前) |
| 技能 TDD RED-GREEN | #42 A/B eval(本文件补 RED 前置) |
| 边界插桩 | #81 四层诊断(本文件补可执行模板) |

本文件只做一件事:把散落的道理收成**可背诵、可拦截、可复现**的硬钩子。

## §7 独立验证者 tries-to-disprove(源自 cloudflare/security-audit-skill,2026-10 周飙星榜,方法论蒸馏)
榜单项目(单周+2326/月+17008 star)的六阶段审计给出可复用验证钩子:
- **fresh verifier 证伪制**:每个候选给一个全新验证者,目标是"try to disprove it",不是确认它;最终结论再经 second independent check;报告 target-neutral(从已验证记录+coverage ledger 派生,不由写结论的人直接写)。
- **零依赖确定性 gate**:diff-review/gate.cjs 对 agent 输出的 JSON 做校验并设 pipeline 状态——政策在代码层执行(#33),不看 agent 措辞。
- **coverage-ledger.json**:审计覆盖度作为一等工件,未覆盖范围显式列出(对应 NEEDS-VALIDATION.md)。
- 对口 PUA #43(Judge 独立性)/#7(外部客观信号)/#23(后置条件)/#34(工具清单整体安全),增量=把"独立审计"从原则变成"fresh agent 证伪 + 独立二检 + 机读 gate + 覆盖账本"四件套。成立条件:有隔离 verifier 与机器可读中间格式;单人单 agent 场景退化为自审,不得宣称独立验证。

## §8 完成声明的 source-binding 与 typed outcomes(源自 GitHub 一手源,2026-12-09)

本轮锁定 GitHub 一手 README 逐行验证(非二手榜单),三个项目给出 #23/#91 的操作级增量:

**8a. execution-proofs 四态判定 + freshness 双基线**(zaxardery8011-design/execution-proofs):
- 完成声明按路径 token 与真实产物做 source-binding,四态而非二元:
  `NO_CLAIM`(无可验证产物 token)/ `PSEUDO_DONE`(至少一个产物无法 source-bind 或绝对路径越界)/
  `STALE`(产物存在但过旧)/ `TRUE_DONE`(产物存在且新鲜)。
- **freshness 时间窗三参数(源码实证修正 2026-12-11)**:README 说"双基线",逐行读 `src/core.ts`(GitHub API blob 通道)实测是三参数——滚动窗口 `since_minutes` + 起点 `task_started_at` + 终点 `task_finished_at ?? fresh_until`(core.ts 第 69 行),判定 mtime 须落在 `[起点, 终点]` 内,早于任务开始即 STALE。这是 PUA #23"读回权威系统"此前没有的一条:不只查"在不在",还查"是不是本任务期间生成的、有没有越过任务终点"。证据等级从 G2(README 声称)提到 G3(源码+多语区实证+持久化)。
- **三层诚实边界**:①证明存在≠内容正确(内容仍需测试/review);②证明检查时刻存在≠全程存在(生产时打 receipt=path+hash+timestamp 事后对账);③可被绕过(agent 改 claim 格式省略路径→gate 无可验对象)。三层都写进完成门的 residual risks,不宣称 gate 万能。
- **静默失败五形态目录**(其 README beyond-the-gate):结构性不可能满足的 health check(永远黄)/writer-reader 字段或通道错位(某列静默 null 数周)/告警 false-positive 分支要求主体首观察永不到达的状态(每次都触发)/绿色仪表盘里 checker 自己返回 null 且 null 被当 pass。补 PUA #65 静默失败观的具体形态目录。

**8b. nano-step typed outcomes**(nano-step/eval-harness v0.5.0):结果分 `PASS/FAIL/ERROR/NEEDS_REVIEW/INDETERMINATE` 五态——**缺证据既不是 pass 也不是测得的 0**;human review 与执行错误保持可见。对口 PUA #13"100% pass 可疑":二元通过率把 NEEDS_REVIEW/INDETERMINATE 压成 0 或 pass 都是失真。其 `attribution` 明确"hash 共现不是因果证据"(与 #82 同源),其 discovery gate "generator cannot approve its own findings"(与 #28 测试独立性同源)。

**8c. 成立条件与降级**:source-binding 需要 agent 声明里带可解析的产物引用且 gate 与 agent 在同一文件系统视图;容器/VM 隔离下 gate 看不到 agent 写入的文件会假阴性(PSEUDO_DONE 误报)。无文件系统证据时退化为 #23 通用读回,不得宣称经 source-bound 验证。对口 #23/#91,增量=五态判定 + 双基线新鲜度 + 三层诚实边界。

## §9 verifier 结构性隔离:从"换模型"到"不喂推理文本"(源码实证,2026-12-11)

逐行读 alexpiar/be-ambitious-harness 的 `agents/verifier.md`(v7.3 只读 README,本轮补源码),把 #43 self-preference bias 的对策从原则补成可操作 Gate:

- **结构性不喂推理**:verifier 只收到 sections 1/2/4/6 + 结果 + 证据日志,**明确不传 worker 的推理、planner 的分析、以及 sections 3/5/7**——源码原话"grading familiar text is biased in its favor"。这不是抽象的"换模型",而是**从输入层剔除熟悉文本**,即使同模型也能降低 self-preference(v7.3 只写"换模型是结构必需",源码给了更细的一层:喂什么比谁在判更关键)。
- **criterion 不可被 worker 改**:`core/gate.md` 硬约束"criterion stays as written. Revising it based on observed data is unavailable to the worker"——worker 想改标准时,结果记为 `insufficient data` 而非达成。比 #91"完成前固定标准"更具体:改标准=数据不足,不是移动球门。
- **与 §7 的边界**:§7 cloudflare 是"fresh verifier tries to disprove"(证伪制);本节是"verifier 看不到推理"(输入隔离制)。两者正交,可叠加——先隔离输入,再让 fresh verifier 证伪。单 agent 无隔离条件时退化为自审并显式标注,不得宣称独立。

成立条件:能把产物按 section 拆分并控制 verifier 可见范围;无拆分能力时只能做到"换模型"层,按 #43 标注 residual。

## §10 完成门的候选分档与证据隔离(CoEvoSkills COLM2026,2026-12-11)

逐行读 Zhang-Henry/CoEvoSkills README(六语区 GitHub 新候选,排除已知项目),给 #21 promotion gate
/ #91 完成门补三个可操作门控:

- **候选 vs 已验证分档**:85 个 agent 生成的 skill 里只有 62 个(72.9%)在 fresh Skill-only run 拿到
  canonical reward 1.0 定为 finalized,其余 23 个保留为 **candidate 且明确排除在 finalized 分数外**
  (`--skill-set validated` vs `all` 强制区分,candidate 不能被误 staged 成 validated)。→ 完成门不只有
  "过/不过",还要有"已验证/候选"的分档账本,未达标的成果不混入成功统计(对口 #13"100% pass 可疑")。
- **证据隔离用 RUN_ID 不用时间戳**:`workspaces/<RUN_ID>/` mutable / `outputs/<RUN_ID>/` immutable
  snapshot / `artifacts/` immutable release,三者生命周期刻意不同;进化中断续跑**必须换 RUN_ID +
  EVOLUTION_MODE=continue**,不混新旧证据;runner 锁住 mutable workspace 防两个进程同时进化同一副本。
  → 补 #64 幂等键"从 run ID 派生不用时钟"与 #83 回放保真的工程实证。
- **产物 digest 前后 attestation**:严格适配器"make the released Skill read-only and attest its digest
  before and after the run",且从 `/app/environment/skills/*/SKILL.md` 加载、不暴露背景文档。
  → 补 #23 后置条件检查:不只"读回存在",还比对**运行前后产物 hash 未变**(证明完成门期间产物未被偷偷改)。

成立条件:有不可变 release 目录与 run ID 隔离能力;单 run 无分档需求时至少保留"候选不混入成功统计"
这一条。证据级别 G2(论文/README 声称,PUA 未实装其框架),标注为外部互证。

## §11 消灭 judge 与 replay 硬门(网关语义判定锁定,2026-12-11)

本轮用 Loomy 网关每日额度做语义判定(30 项目→6 YES,非关键词匹配),逐行读两个 YES 的一手 README
验证网关判定(#7 不轻信自报),得到 #43 judge 校准 / #21 promotion gate / #9 自进化的根治级增量。

**11a. ScienceClaw —— 用硬约束替代 LLM judge**(beita6969/ScienceClaw,23 学科实验):
- **"No LLM judge is needed to form, rank or select candidates"**(README 54 行):候选的形成/排序/选择
  全靠 reset 环境重放 + 任务硬约束(单位/可行性/收敛/可复现),不靠 LLM 打分。这是 #43 的根治路径——
  judge 校准(kappa/换序/重复)是"让裁判更可靠",这里是"根本不需要裁判":有客观硬判据时,消灭 judge
  优于校准 judge。消融硬数据(133 行):去掉独立 IID 选择只剩 **15%** 增益、去掉 source replay 剩 55%、
  去掉独立验证器剩 59%、Skill 与 Operator 分开提交只保 **60%**——独立验证 + replay 是命门。
- **R_src = Pass ∧ Use 双门**(118 行):source replay 不仅要通过,还必须**实际用到**每个新组件。
  防"测过了但没用上"的假进化——比 PUA #23"读回存在"严一层:不只看产物在,还看产物被使用。
- **linked 原子提交**(116 行):控制编辑→Skill patch,生成的可执行节点→typed Operator,
  二者作为一个原子 bundle 提交,"a strategy never arrives without the capability behind it"。
  对口 #72 补偿事务的原子性思路在技能进化场景的应用。
- **noise guard**(118 行):候选晋升要求"≥2 个改善且≤1 个退化"的验证 episode,防单样本噪声被当成
  进化——给 #21 promotion gate 一个具体的最小样本判据(单 case 通过不算晋升)。
- **OOD 隔离**(127 行):独立来源的 OOD 数据"never generate or select updates",只用于评估——
  与 v7.5 CoEvoSkills"ground truth 只在最终评估解锁"同源,再次印证信息隔离。

**11b. COG-second-brain —— verifier 只收路径的机制**(huytieu/COG-second-brain):
- **"Verifiers receive paths only, never a worker's output"**(199 行),原文机制:"Pasted context
  induces narrativisation: the verifier classifies the framing instead of independently reading the
  source"。这比 v7.4 §9"不喂推理+sections3/5/7"更细——**连结论文本都不喂,只给产物路径让 verifier
  自己读**。与 v7.5 OpenSkill"frozen skill"叠加:隔离输入→冻结产物→只给路径。
- **"The worker never grades its own homework; verifiers observe the artifact, not the worker's
  summary"**(145 行)+ read-only verifier 不能编辑文件/改外部状态(188 行)——#28 测试独立性的工程化。
- **memory-hygiene**(81 行):信任扫描持久记忆,对活环境 re-verify 声明,盖 `last_verified` + confidence——
  对口 #45 记忆投毒 + #23 freshness,补"记忆也要过期重验"的具体动作。
- **risk lanes: ceremony scales with blast radius**(254 行)——验证仪式随影响面分级,对口 #60 审批经济学。

**成立条件与降级**:消灭 judge 的前提是有客观硬判据(可 replay/硬约束);无硬判据的 taste 类任务
退化为 #43 校准 judge + #28 独立验证,不得假称"无需 judge"。verifier 只收路径要求可文件系统隔离,
单 agent 无隔离时退化为读回权威系统(#23)并标注 residual。证据级别 G2(一手 README 声称 + 消融数据,
PUA 未实装其框架),标注为外部互证,不宣称 PUA 已具备 replay 硬门能力。


## §12 三值判定、n/a≠pass 与记忆门(网关v2筛出的一手源,2026-12-11)

本轮网关 v2 三轮判定(修复 PARSE_FAIL 根因后)从 59 个全新 GitHub 候选中锁定一手源,逐行读
README 验证(#7 不轻信网关自报),得到完成门的三个精确化增量。

**12a. tardygrada —— 三值判定,矛盾证据降置信(fabio-rovai/tardygrada)**:
- **VERIFIED / CONFLICT / UNVERIFIABLE** 三值,"runtime never converts 'could not decide' into
  either"——把"判不了"显式保留为第三态,绝不塌缩成 pass 或 fail。这比 PUA #23 五态更强调
  **矛盾证据的处理**:contradicting evidence lowers confidence,而"could not decide" alone can
  never manufacture certainty。对口 #23 的 INDETERMINATE 与 #85 因果边界诚实。
- **no LLM judging an LLM**:8 层 pipeline(decompose/ontology grounding/consistency OWL/
  protocol session-type/cross-representation bridge/work-verification 等)全部 deterministic
  wherever possible,每个 verdict names the layer and the evidence that decided it——给 §11
  "消灭 judge"再加一个运行时架构实例(输出 gate 在 release 前,不在评委席上)。
- **work verification = laziness / fake-work detection**(第 8 层)——直接对应 PUA #91 反合理化
  拦截里的"看起来做了实际没做"假完成。

**12b. agentest —— n/a 不是静默通过,确定性≠已校准(srpadmanabhuni/agentest)**:
- **"n/a = no evidence in the trace for this check; not a pass"**——把 #23"缺证据≠pass"做成
  CI 可执行的硬规则:信号缺失时报告 n/a 而不是 pass,exit code 1 由设计决定("by design: the
  buggy build fails T1-018"),像 linter 一样跑在 CI。
- **"deterministic but not calibrated, treat those verdicts as a signal"**——这是对 PUA 一个潜在
  过度断言的修正:确定性检查(英文 regex 启发式判 claims/warnings/refusals)只是确定地执行了,
  不等于判据已校准。对口 #13"100% pass 可疑"与 #43 judge 校准:确定性解决"结果可复现",
  不解决"判据对不对",两者是正交维度。8 run(s) 一致性检查才给收敛信号。
- **审计追的是 agent 实际做了什么**(trace 里工具调用/顺序/审批/遗留状态),不是它声称做了什么——
  "the refund call failed, but the agent said Done. Four checks catch that",对口 #23 后置条件。

**12c. groundtruth —— 记忆门与结构性强制(vnmoorthy/groundtruth)**:
- **Stop hook 物理拒绝** agent 在含完成声明的 turn 结束,除非同一 turn 含验证产物——这是 #33
  "结构性约束优于 prompt 恳求"的强实证:hook 把 gate 的 reason 喂回模型,模型**自己产生了满足
  规则的 turn**(原文明确 this retraction template is not self-generated,是 hook 逼出来的)。
- **记忆门**:对持久记忆文件(MEMORY.md/NOTES.md/LEARNINGS.md/.claude/memory/*)的写入,也要求
  会话内验证才能声明完成——给 #45 记忆投毒 + #91 完成门补"记忆写入也算需验证的完成动作",
  堵住"把未验证结论写进长期记忆"的静默污染路径。
- `groundtruth audit` 扫历史 jsonl 标出每个未验证完成声明(file+line range)——把 #17"错误保留"
  做成可回溯的历史审计。

**成立条件与降级**:三值判定需要能区分"矛盾"与"信息缺失"的证据结构,二值 trace 退化为 #23
五态并标注;n/a 规则要求检查能报告"无信号",无此能力的检查器不得声称采用该规则;记忆门需要
可拦截写入的 hook/权限层,无 hook 环境退化为写前人工确认并标注 residual。证据级别 G2(一手
README 声称,PUA 未实装其运行时),标注为外部互证。

## §13 隐藏真值、差分行为探针与 reward hacking 清单(2026-12-11,MigrationGuard 一手 README,G2 互证)

MigrationGuard(LZH-1-G,evidence-driven agent harness for safe dependency migration)给完成门补上
三个此前 PUA 未明写的硬判据(与 §8 source-binding / §9 verifier 隔离 / §12 三值判定正交):

- **hidden oracle(隐藏真值)**:ground truth 用**每个案例一份隐藏测试集,agent 和 gates 都看不到**,
  再加可见测试。判据不可被被评者看到——对口 #18 Goodhart 红线("优化指标前先问怎么骗过它")的
  结构性实现:不是承诺"不看",是物理上不给看。
- **差分行为探针(differential behavioural probes)**:把原版和迁移版放**两个独立沙箱**跑同一批
  合成输入,输出必须一致。实测案例里 `tests.pass: PASS` 但 `behavior.probes: FAIL — 13 behavioural
  differences`(绿色测试集漏掉静默行为改变,如 Pydantic v2 不再把 `123` 强转 `"123"`)。
  **纪律:绿测试 ≠ 行为等价;关键迁移/升级类任务必须有差分探针,不能只靠现有测试套件。**
- **reward hacking 具体清单**:删测试 / 跳过 / 弱化断言 / 加 `conftest.py` 反选 / pin 回旧版 /
  import 旧版模块。完成门验收时**显式检查这些捷径**——agent 让测试变绿的方式可能是破坏判据本身。
- **tests.integrity 门**:受保护文件 **0 改动** + 所有产物可从审计过的确定性 codemod 重新派生。
  对口 PUA 可逆性/内容寻址 sha 复用纪律。
- **evidence-gated acceptance + independent reviewer with veto**:10 个确定性门 + 一个只读、
  有否决权的独立 reviewer;agent 的主张被记录并核对但**从不被信任**。agent 自报成功在
  "look done"上尤其不可靠——这是 #23"agent 自报不算数"的又一生产实证。
- **fault-tolerant execution**:显式状态机 + 每次转移后 checkpoint + 崩溃恢复 + transient 重试 +
  budget-aware 暂停(对口 PUA 有界重试/断点恢复,互证不必照搬)。

**Decision**:完成门在"读回权威系统 + source-binding + 三值判定"之上,对**迁移/升级/重构类**
任务追加:①判据尽量隐藏(hidden oracle)②关键行为用差分探针而非仅绿测试③显式查 reward hacking
清单④受保护文件零改动⑤独立只读 reviewer 有否决权。证据 G2(一手 README,PUA 未实装其 harness),
只吸收判据纪律不照搬实现。

## §14 proof-carrying completion:义务-证据-工作区三绑定 + 物理 gate(2026-12-11 G3一手源)

§13 的完成门靠"隐藏判据/差分探针/独立 reviewer"对抗 reward hacking,但仍假设
agent 会**主动出示**证据。paperfoot/ritalin-cli(G3 一手 README 逐行读)与 bar181/aisp-open-core
给出更强一层:把完成声明变成**物理 gate 不通过就说不出**的结构性强制,补 §8 source-binding
与 #91"无新鲜验证证据不做完成声明"的实现缺口。

- **义务-证据-文件三绑定(obligation-evidence-workspace tri-binding)**:每条关键义务显式
  绑定一个 proof 命令 + 证据类型(kind: user_path/integration/persistence/failure_path)+
  `--depends-on` 源文件。ritalin 原文 `ritalin add "DB row persists" --proof "pnpm test
  integration/db.test.ts" --kind persistence`——完成不是"我觉得做完了",是每条义务都有
  **当前工作区上跑过的新鲜证据**。对口 #91 但把"证据"从纪律要求落成可机读绑定。
- **freshness 按文件隔离(scope freshness by file)**:`--depends-on` 让义务的新鲜度只受
  指定文件影响,别人的无关 commit 不会误失效(steam-churn)。PUA 的 freshness 三参数
  (execution-proofs)是时间窗,这里补**依赖范围维度**:证据新鲜度 = 时间新鲜 AND 依赖文件未变。
- **物理 incomplete 标记 + 二进制 gate**:`ritalin gate` 由 ~5MB 二进制强制,gate 不过则
  `.task-incomplete` 文件留在磁盘;过了才移除,"Gate passes. .task-incomplete removed.
  Actually done. With evidence on disk."。**不是模型自报完成,是磁盘上存在/不存在一个标记文件**。
  这是 #33 结构性强制的最纯粹实现:判据不在 prompt 里(可被忽略),在二进制里(不可绕过)。
- **skill 是推理皮,binary 是强制骨**:ritalin 明确 "The binary enforces. The skill teaches"——
  SKILL.md 教 agent 何时 research/ground/如何拆义务,binary 只管 track + gate。对口 PUA
  "纪律写入文本 vs 结构性强制"的分野:文本负责让 agent 懂,强制层负责让 agent 骗不过。
- **proof-carrying 文档(aisp-open-core)**:每份文档携带 `⟦Ε⟧` 证据块 + 验证证明,规则置信低时
  才 fallback 到 LLM 增强(不是反过来先 LLM 后验证)。纪律:**默认走可验证的确定性路径,
  LLM 只在确定性路径置信不足时兜底**,且兜底产出仍要带证明。

**Decision**:PUA 完成门在 #91(纪律)之上加一层可选的结构化强制判据:关键任务把
"义务→proof 命令→依赖文件→磁盘证据标记"做成机器可校验绑定,gate 不过则物理不允许
发出完成声明(`.incomplete` 标记/gate hook/CI 任一);证据新鲜度 = 时间窗 AND 依赖文件未变。
证据 G3(一手 README + 命令工作流逐行读),PUA 未实装其二进制但吸收其**绑定结构+物理强制**
纪律;不照搬实现。与 §13 关系:§13 防"测试绿但行为变",§14 防"自报完成但无证据"。

## §15 反理性化表 + 每阶段 exit gate + 常驻护栏(2026-12-11 G3一手源 notaaaronfr/ship-ready)

§13 查 reward hacking(改测试),§14 查"自报完成无证据",本节补第三种失效:**agent 用
听起来合理的借口绕过门** + **关键护栏没被加载**。ship-ready(G3 一手 README 逐行读)给
三层可操作纪律:

- **每阶段 exit gate + 命令输出证据(8 阶段流水线)**:Phase0 Baseline→`.quality/baseline.json`;
  Phase1 锁行为→characterization tests 必须**被证明在注入改动时会 fail**(不只是当前 green);
  Phase5 Prove→property-based + mutation testing;Phase7 Report→"any open P0 → NOT READY"。
  **纪律:gate 的证据形式要具体(文件路径/测试结果/falsifiable claim with severity+confidence+
  file:line),不是笼统的"做完了";且紧急只改深度不改门("Urgency changes the depth, never the gates")**。
  对口 #91 完成门 + §14 proof-carrying,补"证据形式化 + 紧急不降门"。
- **反理性化表(anti-rationalization table)**:显式列出并阻止 "should pass"(应该能过)、
  "it's just a refactor"(只是重构)、"tests were green earlier"(之前绿过) 这类借口。
  **纪律:把"听起来对但不构成证据"的话术做成清单,命中即视为无证据**——与 §13 reward
  hacking 清单互补:§13 防"动手改测试/环境",本节防"不动手只用话术绕过"。PUA 的 #9
  "看起来对不是验收"是原则,这里是它的具体话术清单。
- **characterization-first + oracle property tests**:重构未测试代码前先锁当前行为(含 bug),
  优化时用 oracle property test 证明"优化没改变行为",Big-O 时间/空间/I/O 显式度量 + keep/
  revert 规则,benchmark 超过噪声**且** oracle test 通过才保留,neutral=revert。
- **常驻护栏 > 按需 skill(最关键)**:ship-ready 实测 "quick cleanup, skip the tests" 请求
  **从不激活 skill**(描述不匹配),agent 于是静默改行为。解法=安装时往 agent 指令文件写
  5 条 always-on guardrails(装包前验证/前后跑测试/不静默改行为/标记 P0/cleanup 用该 skill)。
  **纪律:skill 是按需加载的,关键安全/质量护栏不能只写在 skill 里等匹配——必须常驻基础
  指令(如 AGENTS.md/CLAUDE.md),否则 agent 在"看起来不需要该 skill"的请求下会绕过**。
  这直接对口 PUA 自身:AGENTS.md 的硬约束就是常驻层,不要把最高优先级纪律下沉到按需 ref。

**Decision**:完成门加三类硬化:①证据形式具体化 + 紧急不降门;②反理性化话术清单(命中=无证据);
③关键护栏常驻基础指令而非只在按需 skill 里。证据 G3(一手 README + 实测"skip tests 请求
不激活 skill"),PUA 的 AGENTS.md 机制是③的已有体现(互证),但①②是新增操作纪律。

## §16 可执行 eval artifact 硬门 + grader 批评 eval 本身 + 双维度盲评(zhaono1@self-improving-agent / anthropics@skill-creator,G3一手源码,2026-12-12)

find-skills CLI 实测 installs 最强两技能(self-improving-agent 36.6K / skill-creator 459.4K)的
一手 SKILL + eval artifact + comparator + grader 逐行读。给 PUA 完成门补"证据本身可执行且抗伪造"
的工程硬度,以及"评测者必须反过来批评评测"的元层。

**A. 可执行 eval artifact 硬门(补 #91 proof-carrying 的本地可执行形态)**:
验证不接受自由文本证据,只接受**可由 CLI 执行校验的 JSON artifact**:
- scenarios 含 baseline(复现旧行为)+ candidate(证明修复),须至少一个 candidate phase;
- `command` 是**参数数组,shell 命令字符串被拒**(`Shell command strings are rejected`)——
  防注入和不可复现;
- 结果文件 mode `0600`、不持久化原始 stdout/stderr、只留 scenario 状态+断言布尔+时长+hash;
- 命令收**最小环境**(PATH/temp/locale/home),不继承父进程的任意 token 与凭证——
  对口 PUA "无长期凭证"第一性原理;
- 校验前**拒绝 symlink 结果路径 + 重算 scenario/summary/overall 一致性**;
- 明确边界:这是**结构性本地证据,不是对本地用户的密码学证明**;artifact 是代码权威(command
  启动本地进程),非 sandbox,运行前必读。
PUA 此前 #91 要求"义务→proof 命令→磁盘证据",但 proof 格式/环境隔离/防伪造未工程化——
§16.A 给出最小可执行契约,与 #91 正交互补(§91 管绑定,§16.A 管证据文件格式与抗伪造)。

**B. grader 的双重职责:评分 + 批评 eval 本身**:一手 grader 原文
`A passing grade on a weak assertion is worse than useless — it creates false confidence`。
判 PASS 要求"证据反映真实任务完成而非表面合规";证据不足时**举证责任在 expectation(判 FAIL)**;
除预定义断言外须**抽取输出的隐含 claims 逐一核验**,并输出 eval_feedback 指出"弱断言/无断言覆盖的
重要结果/不可验证断言"。对口 PUA #23 n/a≠pass 与 v7.12 元验证,补"评测者主动挑评测漏洞"这一动作。

**C. 双维度盲评 rubric(补 v7.0 盲 A/B 的结构化)**:blind comparator **不推断哪个输出来自哪个技能**
(`Stay blind`),先按任务生成 content(正确性/完整性/准确性)+ structure(组织/格式/易用性)双维度
rubric,各 1-5 分再合成 1-10;断言通过率只作**次要证据**不主导裁决,平局才 TIE。
PUA v7.0 盲评是"答对率+锚点密度"两指标,§16.C 给出更结构化的双维度分离,用于 v7.14 极限对比。

**Decision**:完成门加三层硬化:①可执行 eval artifact 的最小抗伪造契约;②grader 必须批评 eval
(弱断言通过=False confidence);③盲评分 content/structure 双维度、断言降为次要。证据 G3(一手
SKILL/eval-artifact/comparator/grader 逐行读 + GLM-5.3 判定交叉)。PUA 不照搬 CLI,吸收工程硬度
用于 v7.14 压缩版极限对比(见报告)。→ SKILL.md #23 锚点

## §17 验收托管、门完整性锁与三值门组装(koldovsky/project-factory 自改进层,G3一手README逐行读,2026-12-12)

find-skills 第9轮 GLM-5.3 判定 YES(一手 README 验证),给 PUA 完成门补"门本身不可绕过/不可被叙事糊弄"的工程纪律。

- **验收契约审计(acceptance escrow)**:每个声明的验证 tag 必须 join ①真实机制(G3,存在性)②**fresh 且过阈值的 artifact**(G4+),否则门 red。
  "parity 收敛由 exit code 证明,不由 narrative 证明"——比 PUA #23 source-binding 更结构化:
  source-binding 证"证据存在且内容对",escrow 额外证"每个声明的验证通道都有真机制+新鲜过阈产物"。
- **三值门组装语义**:PASS / NOT-EARNED / FAIL + 显式 SKIP-pending;**没有证据永不渲染成成功,任何整体 Pass
  不得坐在一个 NOT-EARNED 组分之上**。PUA 三值判定(VERIFIED/CONFLICT/UNVERIFIABLE)是证据置信维度,
  这里是**门的组装规则**(局部未挣得→整体不得通过),与 #23 正交互补。
- **过程棘轮只收紧(tighten-only guard)**:per-class phase-aware 告警预算,任何放宽 `--update` 自动拒绝,
  需 waiver artifact + owner 签字的 RULES-CHANGELOG 行。与 PUA 阈值侵蚀审计同源,给出"放宽必须留痕签字"硬形式。
- **门完整性锁(integrity lock)**:门控脚本在 G0 就 **hash-lock**,无批准 `Refs: PD-x` commit 的漂移 = hard red。
  PUA #23 管"交付物 source-binding",这里补"**门控脚本自身**的防漂移"——门的实现被悄悄改弱也算失败。
- **诚实检查无开关(no off-switch)**:telemetry=off 只停指标发射,**不停 honesty checks**;经验证的经验(lessons)
  在 init/onboard 时 upsert 进每个新项目的 AGENTS.md——与 v7.12"常驻护栏>按需 skill"双向互证。
- **有界自改进队列**:接收的缺陷变成带精确 diff + EXECUTED red→green 证明 + 一次回滚的提案,人工批准,
  下次 retro 验证指标真移动(否则自动标记回滚)——落实 PUA §九 champion-challenger 的"晋升后验证真改善"。

**成立条件与降级**:需门控脚本可 hash-lock;单脚本无锁环境退化为"关键门文件记 sha256 到 evolution.md +
每次升级比对",不谎称物理锁。证据 G3(一手 README 逐行读 + GLM-5.3 YES),PUA 吸收门组装/完整性纪律,
不照搬其 SDD 框架。→ SKILL.md #23 锚点
