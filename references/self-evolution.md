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

## §3 来源索引

- Voyager: arXiv:2305.16291 (Wang et al., NVIDIA GEAR/斯坦福/UC伯克利/MIT 开源)
- GEPA: arXiv:2507.19457 (Agrawal et al., DSPy 官方 dspy.GEPA;生产:Shopify/
  Databricks/Dropbox/OpenAI/Pydantic/MLflow)
- 技能测试: qaskills.sh/how-to-test-and-evolve-agent-skills; sekin.in stale 防线;
  laoujin/Atlas Claude Code Skill 测试调研(2026-06,含 skill-creator 盲 A/B 与
  evals.json 规范)
