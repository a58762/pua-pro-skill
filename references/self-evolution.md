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
