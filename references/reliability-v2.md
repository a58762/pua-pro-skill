# 可靠性工程方法论 v3 — 六轮多语种社区搜索证据汇总

> 本文件是 pua-pro-plus SKILL.md 第四~八章的完整依据。
> 搜索时间:2026-11-23,覆盖英/中/日/俄/欧陆五语区 + Anthropic 官方 + 学术界。

## 一、反射门协议的来源与实证

### Reflexion(Shinn et al., NeurIPS 2023, arXiv:2303.11366)

- 核心机制:Actor(产出)/ Evaluator(评估)/ Self-Reflection(反思)三模块,
  用自然语言反思替代权重更新("verbal reinforcement learning")
- 成绩:HumanEval 91% pass@1(基线 GPT-4 80.1%)、AlfWorld +22pp、HotPotQA +20%
- **「语义梯度」**:语言反思比标量奖励信息密度高得多——具体指出哪步错、下次怎么改
- **反例教训(MBPP)**:自生成测试假阳性率 16.3%(HumanEval 仅 1.4%)时,
  Reflexion 反而低于基线(77% vs 80%)——假阳性验证器让 agent 提前停在不正确答案上
  → **评估器必须独立于被验证物**(外部测试/编译器/客观接口状态)
- **局部极小值风险**:错误反思会固化错误路径(自我说服"错的路是对的")
  → 反思必须基于外部证据,不是基于自己的解释
- 长期情景记忆:滑窗保留最近 1-3 条反思,新尝试前置注入

### 生产实证(moltbook / W&B / Arthur / OpenAI Codex 案例)

- Reflect 必须是 **gate**(binary pass/fail / 数值置信度 / rubric),不是软检查("看起来对吧")
- 低于阈值 → **replan(换策略)而非 retry(同一方案再来一次)**
- 自纠错标准:单子任务 5-20 次迭代不放弃;2 次就放弃不叫自纠错
- Post-LLM guardrail 是"修订触发器"不是"拦截器":不合格内容喂回修正,用户只见过关版本
- 情景失败记忆:每次低分执行记录(原计划+确切错误+恢复路径+结果),
  相似场景检索避免重犯——agent 不只修当前案例,而是对该类问题系统性变好

### Loop Engineering(xitter/0xCodio)

- 循环四要素缺一不可:产出/检查/修正/再产出——缺检查=盲目重生成,缺修正=换装重犯
- **check 必须是外部的**:"我觉得对"是让模型给自己判卷,只会越来越自信地重复偏见
- **修正必须携带具体失败**:"修这个竞态,具体在 counter 处" 才是收敛循环;
  "重新写一个限流器" 只是同分布的两次随机采样
- **多指标防 gaming**:单一指标必被最短路径满足(客服案例:resolution rate 涨了
  三个月,满意度同时崩了三个月,loop 看不见);2-3 个独立指标组合难以同时 gaming

## 二、失败分类学与分类重试

### 六类失败(aicompetence.org)

| 类别 | 例 | 处理 | 为何 |
|---|---|---|---|
| 瞬时故障 | 读超时 | 退避重试 | 概率性,重试有收益 |
| 限流 | 429 | 等满窗口+ jitter | 提前重试加剧惩罚 |
| 无效输入 | 400/schema 错 | 改请求**不重试** | 原样重发结果不变 |
| 权限失败 | 401/403 | 停/换通道/升级 | 重试改变不了权限 |
| 不确定副作用 | 写超时 | **先对账再重试** | 可能已生效,重发=重复副作用 |
| 永久失败 | 410/404 | 停+报告+归档 | 语义上不存在恢复路径 |

- **读超时与写超时不是等价操作事件**——写超时必须对账(查远端实际状态)后才可重试
- 部分失败不压缩:batch 8 成 2 败必须逐条报告,不能简化为布尔结果
- 三类重试(日语社区 shshell):**语法重试**(喂回格式错误让模型修 JSON)≠
  **逻辑重试**(结果不符预期,调整搜索词)≠ **执行重试**(第三方 503,
  不需要推理,代码直接退避)——三类用不同机制,不能混用

### 结构化工具契约(dev.to/rffanlab 七检查)

- 每个工具像 API 一样有 typed contract:输入 schema/输出 schema/错误枚举/超时/幂等规则
- 三类工作分离:确定性工作用代码/模型判断用 LLM/不可逆动作人工审批——每步归桶
- 部署前先写 ≥5 个现实失败案例的处理方案,再写 happy path

## 三、SRE Agent Ops(事件响应与错误预算)

### 事件六步 runbook(rerun.build)

Detect → Pause → Scope → Rollback → Repair → Learn:
- Learn 闭环:失败案例入回归集,修复变成新版本,同一 bug 不静默回归
- **静默失败实例(rerun 自曝)**:SEO 数据源凭证过期,agent **无报错**降级到缓存数据
  继续产报告数周——发现靠的是运行日志和报告里的数据来源标注
  → 教训:①报告必须注明数据来源;②凭证/数据源检查入 runbook;③只有日志不算监督

### 错误预算(skill.re / micahberkley / n-ix)

- 预先书面定义"允许错多少"(SLO 的补数),预算耗尽 → 冻结行为变更直至恢复
- 把"is this safe?"变成一个数字;错误预算把危机变成程序
- 六问清单(上线前):错误预算书面了吗?日志可回放吗?fallback 是什么?
  谁负责半夜响应(具名!)?回滚要几分钟?每次失败有 postmortem 吗?
- **"When the agent tells a customer something wrong, who gets woken up? Name the person.
  If the answer is nobody, you do not have a production system."**

### 分层监控(hotmolts Agent SRE Stack)

- Tier1(任何部署必备):心跳(知道什么时候挂)/重试+指数退避/告警/runbook
- Tier2(生产关键):结构化日志/指标/熔断/SLO+错误预算
- Tier3(企业级):分布式追踪/金丝雀/审计/on-call 轮值/blameless postmortem
- 熔断三态:CLOSED→OPEN(阈值熔断快速失败)→HALF-OPEN(限量探测恢复)
- 重试公式:`delay = base * 2^attempt + jitter`,max_retries 3-5,max_delay 60s

### 落地顺序(CSDN 五层防御,顺序不能反)

可恢复(检查点/幂等键)→ 可处理(分类/重试/降级)→ 风险可控(审批/熔断)→
可度量(trace/指标)→ 持续改进(judge 校准)。
"没有恢复能力,自愈只会制造更多重复副作用;没有 trace,评估无从谈起。"

## 四、Anthropic 官方(Builder's Guide 落地版)

六模式(工作流 vs agent 的分界:**控制流在代码里还是模型里**):
1. Prompt chaining:分步串联,步间插**程序化门检查**(不合格即断链)
2. Routing:分类后走专用管道,调优互不污染
3. Parallelization:sectioning(独立子任务)/ voting(同任务多采样投票)
4. Orchestrator-workers:中央模型动态拆解派发(子任务不可预知时)
5. Evaluator-optimizer:生成者-评审者循环(有明确评价标准且回馈可测量时)
6. Autonomous agent:模型自控循环(沙箱测试充分后)

三原则:
- **保持简单**:先最简方案,复杂度必须"挣来"(evidence-based)
- **透明**:计划与推理可读,黑盒不可维护
- **ACI 优先**:投入工具接口工程的精力 ≥ prompt 工程
  (SWE-bench 实证:工具打磨时间 > prompt 打磨时间;相对路径失败靠改工具文档解决)

## 五、上下文与记忆纪律

- **结构化记忆,不是非结构化堆栈**:中间产物进 typed 存储,prompt 只见当前决策相关内容
  ——长期运行质量的最大决定因素(standarity)
- 记忆写入有验证策略:外部输入不能直接写长期记忆(防污染/反馈循环)
- 长期记忆应是"审阅过的知识库"而非 append-only 转录(cataluma)
- 三层记忆(dev.to/buildpilots):短期工作记忆(任务内)/中期回忆(跨会话偏好与失败史)/
  长期归档(审计与回滚),自动压缩防 context rot

## 六、Agent 失败率现实(HN 生产一线)

- 复杂任务 agent 失败率 30-70% 是常态,部署是"damage control"不是"一键自动化"
- 典型失败:幻觉工作流(自信执行错误序列)/自纠错死循环/不可逆破坏性操作
- 缓解靠**遏制与验证**,不靠"希望模型更可靠":沙箱化写操作(实例:事故降 80%)、
  人工门(状态变更前计划审批)、内部思维链留痕(黑盒变可调试)
- 狭窄范围实证(mljourney):单一用途 agent 70-90% 成功率 vs 多用途 40-60%;
  工具越多选择越差(5 个工具 85% 正确 → 20 个工具 60%)→ **每加一个工具就多一类失败模式**

## 七、协议落地映射(SKILL.md 章节依据)

| SKILL 章节 | 主要来源 |
|---|---|
| 四、反射门协议 | Reflexion 论文 + moltbook 生产三模式 + Loop Engineering |
| 五、失败分类学 | aicompetence 六类 + shshell 三类重试 + CSDN 五层 |
| 六、事件响应六步 | rerun.build runbook + skill.re 错误预算 + hotmolts 分层 |
| 七、三类工作分离 | dev.to/rffanlab 七检查 + Anthropic 三原则 |
| 八、落地顺序铁律 | CSDN 五层防御落地顺序 |
| 三、多通道降级(v2 保留) | 本项目实战(Git Data API 降级链)+ 社区共识 |
