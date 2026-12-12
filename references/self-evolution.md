# 自进化引擎方法论(self-evolution)

> SKILL.md §九 的操作级展开。来源:Voyager(NVIDIA GEAR,arXiv:2305.16291)
> + GEPA 反思提示进化(DSPy,arXiv:2507.19457,Databricks/Shopify 生产采用)
> + 技能测试评审社区实践(QASkills/sekin/laoujin 调研 2026-06)。
> 本文件回答:「别人是怎么优化升级他们的技能/协议的?」

## §1 三大外部框架对照(2026-11-23 用 v4 协议调查)

### Voyager 三组件(技能自进化架构,Minecraft 独特物品 3.3×/里程碑 15.3×)

| 组件 | 思想 | 本技能对应 |
|---|---|---|
| 技能库 Skill Library | 每个可复用能力 = **命名的可执行单元 + 自然语言描述 + 语义索引**;成功才写入;按场景检索;新技能组合旧技能;**存代码不存权重 → 新技能不污染旧技能(防灾难性遗忘)** | evolution.md 反模式记录 + battle-proven.md 案例库(判例=可检索单元) |
| 自动课程 Automatic Curriculum | 好奇心驱动提议器:按**当前技能集与环境状态**自动提议下一个要学的任务,自底向上从易到难 | evolution.md 课程队列(v4.1 新增) |
| 迭代提示+独立 critic | 失败收到执行错误+环境反馈+自验证输出;**critic 是独立实例**——消融实验:去掉 critic 显著降级 | 反射门 Evaluator 独立性铁律(第二来源实证) |

关键洞见:「命令是瞬时的,技能是持久的」——把教训固化为命名条目,
下个会话按相似场景检索,而非每次重新摸索。

### GEPA 反思进化(比 RL 省 35× rollout/便宜 90×;比手工优化 +10%)

1. **反思式变异**:LLM 读**完整执行轨迹**(输入/输出/失败/反馈文本),
   基于真实观察到的失败提出修改——不是盲采样。文本反馈就是优化的梯度
2. **Actionable Side Information 配方**:
   - 利用现有 artifacts(日志/单测/评估脚本/profiler 输出,常常够用)
   - 分解结果为多目标成分并归因到步骤(正确性/延迟/成本/安全)
   - 暴露轨迹(阶段 pass/fail + 显著错误)
   - 落地到检查(单测/schema 自动校验;不可验证任务用 LLM judge)
3. **Pareto 前沿候选选择**:不只演化全局最优(会局部最优/停滞/丢失互补策略)——
   保留「在至少一个场景上得分最高」的候选集合,按覆盖率采样变异
4. **optimize_anything**:任何可被评分函数评估的文本 artifact 都可进化
   ——prompt/代码/**coding agent skills**/调度策略(ARC-AGI 32.5%→89.5%,
   自动发现多跳检索/fallback/子代理协调,无人指定)
5. **短 prompt + 高性能**:GEPA 产出比 MIPROv2 短 9.2× 且更好——
   为 SKILL.md §六 删减五问提供外部实证背书

### 技能测试评审社区实践(QASkills/sekin/laoujin)

- **先写触发评测再写正文**(practitioner consensus):positive/negative/edge 三例先行
- **champion-challenger**:当前版=champion,修改版=challenger;
  同 fixture 同环境对比;晋升条件 = 修复目标问题 + 不破坏硬门 + 无段落回归
- **盲 A/B**:judge 不知道哪个是新版,防确认偏误
- **版本快照**:编辑前 cp -r 快照;对照快照测,不是对照"没有技能"测
- **非触发测试**:相近请求不应劫持触发(技能间描述冲突是非确定性调试噩梦)
- **stale 防线**:上游变更 diff 审查(版本号会掩盖行为变化);
  staging 副本;晋升记录(谁批准/跑了什么测试/回滚包在哪)
- **suite 自身也要测**:验证故意失败的测试真的失败(mutation 检测)
- **风险分级 gate**:草稿类(无工具)轻 gate;改生产数据类重 gate

## §2 本技能落地机制(v4.1)

### 课程队列(evolution.md 专属节)

按 Voyager 自动课程思想,基于当前基线主动提议下一个要验证/补齐的能力:
- 提议来源:未实测的通道/未覆盖的失败类别/未首用的协议/有失效风险的持久化资产
- 每次会话启动检查时扫一遍;完成一项即勾销并提议下一项
- 课程失败 → 归入反模式记录,重新提议(任务可被分解或搁置,Voyager 同款)

### 互补策略保留(Pareto 原则)

升级协议时 MUST NOT 激进删除"看起来重复"的通道/策略:
- 多通道降级保留 git push + Git Data API 两通道 = Pareto 前沿(各自在不同故障下最优)
- 镜像清单保留三条不同速度档位 = 场景互补
- 删除唯一标准:实证失效且无场景优势,且删除决定记入归档

### champion-challenger 升级纪律

对本技能自身的每次升级:
1. 升级前快照(cp -r 或 git 记录上一版)
2. 升级后对照校验:frontmatter/引用完整性/编号连续/行数预算(已有 §十)
3. 行为级校验:新协议有判例来源(哪个案例/哪篇论文);MUST NOT 凭感觉加规则
4. 触发评测:description 含 Triggers on 关键词;升级时检查新旧触发词覆盖
5. 晋升记录:版本号写入 evolution.md 性能统计(谁触发/依据什么证据)

### 失败的 GEPA 式归档

每次失败沉淀时,反馈必须 ≥ 标量结论:
- 结构:场景 + 计划 + 确切错误 + 恢复路径 + 结果 + **类别归因(六类之一)**
- 这是 GEPA Actionable Side Information 的手工落地——文本诊断保留越完整,
  下次反思变异(升级)的信息密度越高

## §4 技能自进化的信息隔离与产物冻结(六语区 GitHub 三顶会论文,2026-12-11)

本轮六语区锁定 GitHub(英文变体锁一手源,排除前几轮已知项目)找到三个 2026 顶会论文,
主题收敛于"自进化 skill 时如何防止信息泄漏与产物污染"——给 PUA #9 自进化引擎 /
#21 promotion gate 补外部一手证据。PUA 是纪律协议,只吸收**隔离/冻结/分档**三类纪律,
不照搬它们的进化算法(那是研究框架,不是协议条目)。

- **信息隔离三类边界(CoEvoSkills, COLM 2026, arXiv:2604.01687)**:generate→verify→refine 循环中,
  Skill Generator 与 Surrogate Verifier 协同进化,但——①背景文档(领域知识)进化期可见;
  ②**protected benchmark answers 永不可见**;③**verifier 内部机制永不可见**。fresh ground-truth
  Agent 只收到 task + Skill,从不给 background document 或进化对话;canonical reward=1.0 即终止
  进化,否则"不透明失败反馈"驱动下一轮。这是 #9 verifier 结构性隔离的多文件 skill 进化场景扩展。
- **leakage barrier + frozen skill(OpenSkill, EMNLP 2026)**:更极端——agent 仅凭 task prompt
  从零构建 skill **和自己的验证信号**,无 target-task supervision;leakage barrier 把 ground truth
  挡在构造期外,三阶段(开放世界知识获取→leakage-free 进化→零样本目标评估)后 **frozen skill
  部署**,不在目标上边用边进化。这给 #9 "成功 run 固化前过 promotion gate"补了"冻结边界"的具体位置。
- **bi-level 协同进化 + 两极端失败的中间解(MCE, ICML 2026, arXiv:2601.21557)**:meta-level
  用 agentic crossover 进化 skill,base-level 执行 skill 产 context;context 建模为 context function
  c(x)=(F_k∘...∘F_1)(x;ρ),静态组件 ρ(知识/规则/例子)+动态算子 F(检索/过滤/组合)。
  **关键外部证据**:Prompt rewriting(GEPA 类)偏简洁→需细节任务失败;Additive curation(ACE 类)
  偏冗长→context bloat;两极端都失败——这正是 PUA §九"Exact 保锚点 / Disposable 下沉 / Mixed
  保锚点压散文"三分法的 ICML 2026 一手实验支撑(结果:MCE 离线 +18.4%/在线 +33.0% vs ACE)。
- **成立条件与降级**:这三个是研究框架(README/论文声称,证据级别 G2),PUA 未实装其进化算法;
  只吸收可迁移纪律(隔离/冻结/分档),标注为"外部互证"不作为 PUA 已验证能力。单 agent 无隔离
  条件时退化为自审,按 #43 显式标注 residual,不得宣称经信息隔离验证。

## §3 来源索引

- Voyager: arXiv:2305.16291 (Wang et al., NVIDIA GEAR/斯坦福/UC伯克利/MIT 开源)
- GEPA: arXiv:2507.19457 (Agrawal et al., DSPy 官方 dspy.GEPA;生产:Shopify/
  Databricks/Dropbox/OpenAI/Pydantic/MLflow)
- 技能测试: qaskills.sh/how-to-test-and-evolve-agent-skills; sekin.in stale 防线;
  laoujin/Atlas Claude Code Skill 测试调研(2026-06,含 skill-creator 盲 A/B 与
  evals.json 规范)

## §5 被拒编辑缓冲与冻结生效点(网关v2筛出 SkillOpt/hermes 一手源,2026-12-11)

网关 v2 三轮判定(59 新候选)锁定两个技能自进化一手源,逐行读 README 验证后补 §九产物冻结的
具体失效模式。

**SkillOpt(microsoft/SkillOpt,NeurIPS 2026 Spotlight)**——"train agent skills like neural networks
with epochs/batchsize/learning-rate/validation gates,but without touching model weights":
- **skill 文档=可训练状态**,冻结 LLM agent 不动,只编辑文本侧技能。对口"可靠性住在模型外"第一性原理。
- **rejected-edit buffer**:被验证门拒绝的编辑存缓冲,避免进化搜索重复提出同一个坏编辑——PUA §九
  champion-challenger 原来只留成功进化轨迹,这里补"失败编辑也要留档"以便搜索去重。对口 #17 错误保留。
- **textual learning-rate budget**:限制每轮文本编辑幅度,防单次大改破坏契约——给 §九"保锚点压
  Disposable"一个量化旋钮(每次改多少是受控的)。
- **held-out validation score**:只有提升留出集分数才接受编辑,与 #13 评测非演示同源。
- **SkillOpt-Sleep**:夜间离线复盘历史 session + replay,与 PUA 第三性原理 sleep-time 巩固同源,
  工程实证"冷路径巩固"在技能进化场景的落地。

**hermes(NousResearch/hermes-agent-self-evolution,ICLR 2026 Oral)**——DSPy+GEPA 反思式进化:
- **"Caching compatibility — no mid-conversation changes"**:进化出的新技能不得在对话中途生效,
  否则破坏缓存一致性——给 v7.5"产物冻结"补上**生效时点**这一具体失效模式:不仅"构造完即冻结",
  还要"新产物只在会话边界切换",不在执行中途热替换。
- **"Semantic preservation — must not drift from original"**:进化变体不得偏离原意,补 §九"保锚点"
  的语义侧约束。
- **guardrails 三硬门**:full test suite 100% pass + size limits(skill ≤15KB/tool desc ≤500 chars)
  + 上述两条——把"晋升门"做成可执行的确定性 check(#41 行为可验证 skill 用确定性 check 无 LLM judge)。

**成立条件与降级**:rejected-edit buffer 需要验证门能给出结构化拒绝理由才能去重;无缓冲时退化为
普通 champion-challenger 并接受重复搜索成本。冻结生效点需要运行时支持会话边界切换,单轮无状态
agent 退化为"进化即新版本发布"。证据级别 G2(一手 README 声称 + 会议录用,PUA 未实装其进化算法),
标注为外部互证,只吸收纪律不照搬算法。

## §6 Skill 修订采纳门:多维成本回归 + inconclusive 三态(2026-12-11,一手 README 互证)

**skillfit(remote-controlled-man/skillfit)**——专门判定"该不该合并一次 Skill 修订"的 A/B 工具。
它给 PUA §九自进化的**采纳决策**补上三个此前没有的硬纪律(与 v7.7 三值判定正交:三值判定管
证据置信 YES/NO/UNVERIFIABLE,这里管**版本采纳**,也有三态但不是同一维度):

- **多维成本回归门**:实测一例中总输入 token 降 21.2%(看似改进),但 uncached 输入 +101.3%、
  output +29.6%、耗时 +34.4% → 结论是 **reject 保留旧版**。纪律=采纳判定不能只看单一总量,
  必须对每个维度设允许的增幅上限(尤其 uncached——缓存命中率变化会掩盖真实成本);总账变好
  但某维度爆表仍拒绝。PUA 此前"保锚点压 Disposable"只看体积,这里补多维成本视角。
- **inconclusive 第三态**:统计质量判定可以是 `inconclusive`(单对样本不足以跨任务下质量结论),
  不是 pass/fail 二值。**"两版都过同一任务"不等于"新版本更好"**;要跨任务下质量结论需独立验证。
  与 PUA 三值判定互证:判不了就记判不了,不塌缩成"通过"。
- **two-invocation ceiling**:每个版本对同一任务只跑一次,防止多次采样把噪声当差异。
- **verifier 默认 `node --test` + preparation 零模型调用**:准备阶段(生成对比计划)不花模型,
  只有正式 eval 才花——把"确定性可做的部分"和"需要花算力的部分"拆开,契合 PUA 确定性优先。

**成立条件与降级**:多维成本门需要能拿到每维 token/耗时数据;无埋点时退化为只比总账并如实
标注"单维不可观测"。inconclusive 需要样本量判据;单任务对比一律 inconclusive,不下质量结论。
证据级别 G2(一手 README + 真实对比报告数字,PUA 未实装该工具),只吸收采纳纪律不照搬实现。

## §7 自我改进的生命周期状态机与证据纪律(zhaono1/agent-playbook@self-improving-agent,36.6K installs,G3一手SKILL逐行读,2026-12-12)

find-skills CLI 实测 installs 最强的自我进化技能(36.6K),一手 SKILL.md + lifecycle + eval artifact
逐行读(非二手榜单)。PUA 是纪律协议,只吸收**状态机/证据/写入纪律**,不照搬其 CLI 实现。

**核心纠错(直接命中 PUA §九"行为重复 3+ 会话→晋升"的过度泛化)**:一手源原文
`occurrence count increases; it does not automatically increase truth`——行为出现次数增加是
**候选信号,不是真理增量**。重复 3 次只能触发"进入候选队列",不能自动晋升为内化模式;
晋升必须另有同一 candidate 的 passing 可执行 eval 结果 + 唯一 owner + change-ref。
PUA §九晋升机制据此加严(见 SKILL.md §九同条),不因重复次数够就跳过证据门。

**8 态终态机(PUA 此前只有"候选/晋升"二分,补中间态)**:
`candidate → validate → apply → supersede | rollback`,旁路 `observe / reject`,终态含
`candidate / validated / applied / rejected / superseded / rolled_back / no-delta / open-question`。
- `no-delta`:eval 证明"改了但无可测改善"——PUA 此前无此状态,易把"无差异"误记为成功晋升;
  与 skillfit inconclusive(v7.5 §6)互证:无差异不下质量结论。
- `open-question`:证据不足挂起而非塌缩成 pass/fail,与 PUA 三值判定 UNVERIFIABLE 同构。

**validate 与 apply 严格分离**:
- validate 只接受**同一 candidate 的 CLI 生成 passing eval 结果**,且明确"不声称运行时行为已改变"
  (证据门 ≠ 应用门,ROLLBACK 前不得写 active-rules)。
- apply 必须绑定**唯一 durable owner + change-ref**:一次只改一个持久所有者,改动单独记录 application,
  否则多 owner 同时变无法归因回滚。对口 PUA 可逆性 Saga(#71 补偿动作)的"持久所有者"粒度。

**active-rules 是 generated projection,不是第二事实源**:活跃规则文件由规范源生成,
禁止手工直接编辑它当新真相——否则源与投影漂移,回滚失效。PUA 对应:evolution.md/SKILL.md
是规范源,SESSION-STATE 是投影,禁止把投影当事实源。

**并发写纪律(PUA 缺口,#71 可逆性的实现层)**:写状态用**进程锁 + 临时文件 + 同目录 rename**
(temporary file + same-directory rename),保证崩溃/并发下不留半写状态;PUA 此前只声明补偿动作,
未规定持久化的原子写手法。

**成立条件与降级**:该技能的 eval 需 CLI 可执行环境(command 数组),PUA 单 agent 无 CLI eval 时
退化为"候选态 + 人工明确 owner/change-ref + 同一候选的结构审计",并显式记 residual,
不得因"重复够 3 次"就宣称已验证。证据 G3(一手 SKILL + lifecycle + eval artifact 逐行读),
PUA 不实装修复算法,只吸收状态机/证据/写入纪律。→ SKILL.md §九晋升机制锚点

## §8 双棘轮共演化:谁来评评测者(amazon-science/Double-Ratchet,arXiv:2607.12790,G3一手README逐行读,2026-12-12)

find-skills 第9轮 GLM-5.3 判定 YES(一手 README + arXiv 互证)。核心命题
`Who Grades the Grader?`——当没有可靠指标时,让**评测指标与技能双棘轮共演化**,而非假设一个可信指标已给定。

- **双棘轮驱动**:metric loop(evalratchet/)演化"缺点探测器池 + 表达式语言",skill loop(Ratchet)演化技能库,
  两者交替推进(`eval:15,skill:25,eval:8,...` 交替预算)。这补 PUA eval-calibration §4 元验证层的缺口:
  §4 验证"测试本身强不强"(变形/变异/保形),这里验证"**评分指标本身**是否随技能一起进化"——
  防止技能变强但评测口径没跟上,导致"自己给自己打高分"。
- **数据分片冻结**:train / dev(eval_dev) / test(eval_locked) 三份冻结,dev 上演化、locked 上终评,
  与 PUA hidden oracle(物理不给被评者看)互证,给"评测口径变更"加数据隔离边界。
- **成立条件与降级**:需可执行的指标演化循环;PUA 单 agent 无双循环时退化为"技能升级时同步审视判据是否仍有效 +
  保留 held-out 探针不参与升级决策",显式记 residual。证据 G3(一手 README + arXiv 标题/作者互证),
  PUA 吸收"判据与技能共演化"纪律,不照搬其演化算法。→ self-evolution §1 GEPA 反思/§4 冻结边界

## §9 仓内 harness 六件套:失败记忆、可执行检查、漂移检查与"改写清单"这种奖励黑客(2026-12-12,R17 两份一手源)

来源:①`github/awesome-copilot@harness-engineering`(42K★仓)逐行读;②`walkinglabs/learn-harness-engineering`(27K★)README 五子系统;③`broomva/harness-engineering`(OpenAI Harness Engineering 九实践落地)互证。

- **Harness 六件套公式**:Harness = Instructions + Constraints + Feedback + Memory + Evaluation + Governance。五子系统版本:Instructions / State / Verification / Scope / Session Lifecycle——"模型决定写什么代码,harness 管何时、何地、怎么写"。每条规则尽量落到**可执行物**(`scripts/check_*.py`、package script、CI、pre-commit、drift script);人工 review 点只在自动化会脆弱或误导时使用,**且要写明为什么**。
- **失败记忆仓内化**(`docs/failures/*.md`):用户可见/高风险/可能复发的失败才记;同一根因已有笔记则不新建。结构四段——Summary(什么失败了、谁看到、为什么重要)/Root Cause(技术或流程原因,**不归咎人**)/Prevention(指令、测试、漂移检查、CI 门、fixture 或人工 review 点,须能防止或检出复发)/Evidence(issue/PR/测试/日志/命令输出/文件路径)。**每条失败记忆必须命名一个捕获复发的检查**——可用脚本校验"缺 Prevention/Detection 段则失败"。与 §7 的进化状态机互补:§7 管"规则怎么晋升",这里管"**仓库自己记住失败**",规则不只在个人 `evolution.md` 里。
- **漂移检查(drift checks)**:针对"会悄悄过期"的指引跑小脚本——文档提到的命令是否仍存在、示例与生成源是否分叉、失败笔记是否缺回归检查、结构变更是否缺决策记录、CI 是否引用失效脚本或包命令。用仓库现有语言写小脚本,快到能本地和 CI 都跑;检查要**窄到不误报**,命名要让 agent 知道收尾前跑它。
- **采用报告(对应 #36 验收证据包)**:改了哪些文件、加了/复用了哪些规则与检查、**跑过的每条命令及结果**、假设与人工跟进项、创建或**有意跳过**的失败记忆(并说明原因)、有效性如何度量。先勘测后修改;已有等价位置就更新,不另起平行系统;不盲拷模板,每个产物要有本仓证据。
- **熵管理**:定期审计文档漂移、flaky 检查、死脚本、过期抽象;模板与真实工作流保持同步;**命令名保持稳定,内部藏在 wrapper 后面变**。
- **"难事一条命令可达"**:高价值难任务(`make smoke`/`make check`/`make ci`)一步触发;冒烟检查便宜到可以频繁跑;**静态检查排在长测试之前**以缩短失败回路(与 §九评估级联同源)。
- **为 agent 流而非人流优化**:上下文是一等系统依赖;多步/多小时任务用持久计划文件,**把 scope/约束/检查点前置**,让重启便宜(与 §六断点恢复、SESSION-STATE 同源)。
- **新增一种奖励黑客形态(补 #58)**:**改写任务/功能清单来掩盖未完成**("No rewriting the feature list to hide unfinished work")。它比"谎报完成"更隐蔽——清单本身被改了,逐项核对清单也会通过。对策:①清单文件是**受保护文件**,完成门比对"清单的原始版本 vs 当前版本"(diff 非空即红旗,与 #23"受保护文件 0 改动"同类);②Scope 约束"一次一个功能、不许半途铺开三个";③"验证通过才停"由 harness 而非模型宣布。**落地到本协议**:PUA 的完成清单(#11)开工即落盘并记 hash,收尾时清单 hash 变了=先解释再谈完成。
- **数字(二手,谨慎引用)**:该课程转述 Anthropic 对照实验——同模型同 prompt("做一个 2D 复古游戏编辑器"),无 harness 花 $9/20 分钟做出来不能用,planner+generator+evaluator 全 harness 花 $200/6 小时可玩。**未读 Anthropic 原文,只作方向性互证,不作为锚点数字**。
- 互证而非增量(已在本协议中,不重复造条目):生成/评估分离(`affaan-m/ECC@gan-style-harness`,"agent 评自己的活是病态乐观"=§三反射门独立性铁律);`affaan-m/ECC@eval-harness` 的 pass@k/pass^3、代码 grader 优先、定义先于实现(=#49/#28/#43);"先写自然语言再翻译成代码和测试"(=#31 Spec-first);`langchain-ai/langchain-skills@eval-engineering` 的 SKILL.md 只是移址占位(**无内容可评,记 UNVERIFIABLE**)。

## §10 失败晋升回归用例的 fail-to-pass 契约与"未评分不计零"(2026-12-12,R17 一手源 jwuthri-cloud/Tracely-ai README L40-116、thetahealth/mirobody-eval README L75-82;GLM-5.3 判 YES 后逐行核对)

来源性质:两者都是产品 README(带营销),只取可独立成立的方法论句子,不采用其性能数字。判定模型给的第三个 YES(parcadei/Continuous-Claude-v3)读 L820-872 后定性为**非增量**(会话内状态文件+跨会话 handoff=本协议 SESSION-STATE/进度文件/断点恢复的 YAML 变体),不落条目。

### 10a fail-to-pass 契约(#13 的验收口径)
把一次真实失败固化成回归用例时,用例必须**在修复前失败、在修复后通过**,两头都验才算数;只验"现在通过"的用例不可信(可能从来没触发过该失败)。
- 触发场景:#13"每个生产 bug 变回归测试"、评测用例晋升、从 trace 提炼 eval。
- 操作:①保存失败现场(命令、输入、期望、实际);②**先在未修复状态跑新用例,必须 RED**;③修复;④同一用例 GREEN;⑤记录 RED→GREEN 两次输出。RED 跑不出来=用例测不到该 bug,回头改用例而不是宣布通过。
- 与本协议已有判据互证:写技能先跑无技能 RED 基线再 GREEN(#91)是同构的;§10a 把它推到"回归用例"这一类。
- 批量失败先聚类再晋升:结构签名相同的 31 次失败=1 个问题带计数,不是 31 条待读(Tracely L98-100)。

### 10b 未评分不计零(ungraded ≠ zero)
汇总通过率/均值时,超时、连接失败、裁判不可用这类**没有产生评分的运行**记为 `error` 并从分母剔除,同时在汇总旁打印"未评分数/已评分分母"。
- 为什么是纪律:把 error 记 0 会压低分数(看起来变差),直接丢弃不报会抬高分数(掩盖中断),两者都制造假结论。
- 本轮对照:GLM-5.3 判定 76 候选的汇总必须同时报 `YES/NO/ERR` 三数,ERR 不得算作 NO,也不得静默剔除。
- 可中断批跑要留 checkpoint,恢复时跳过已完成项(mirobody L82),与 #66 幂等重试同类。

