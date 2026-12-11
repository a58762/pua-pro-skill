# 认知债务与升级架构(v4.9)

> 来源:6 轮搜索(Storey 2026 研究/ThoughtWorks Radar V34/Osmani 三习惯/
> Labvent/TeamPop/Levitation/TFSF 泰国建筑/SCB 10X),证据等级 G2-G3。
> 本文件管一个此前协议体系完全空白的维度:**人如何不失去对系统的理解**。

## §1 认知债务(cognitive debt)

### 定义与复利特性

| 维度 | 技术债 | 认知债 |
|---|---|---|
| 位置 | 代码与架构里 | 人脑与共享理解里 |
| 检测 | 失败测试与 bug,可见 | 无法做改动,隐形 |
| 修复 | 重构、重写 | 文档、知识传递、重建心智模型 |
| 积累速度 | 数月按 shortcut 复利 | **数天**(AI 生成快于人理解) |
| 起因 | 重功能轻质量 | 重速度轻理解 |

认知债 = 系统做的事与团队对它的理解之间不断扩大的差距。没有仪表盘或
指标显示它,表现为:onboarding 变慢、重复犯错、无上下文决策、小改动触发
意外失败的脆弱性。

Margaret-Anne Storey(University of Victoria)2026 研究:重度使用 AI 的
团队一致地"在速度和信心上双双撞墙",远早于慢但保持控制的团队。

### ThoughtWorks Radar V34 的悖论

agentic AI 生成代码比任何人类团队快(多 agent 并行数小时产数千行),但
**velocity without understanding is a liability**——AI 生成快于任何 reviewer
能追上的速度,没被抓住的就上线,混乱在下游复利。Radar 称其为"小改动触发
意外失败、修复引入回归、清理增加而非降低风险的临界点"。

context engineering(更好的 prompt/AGENTS.md/参考应用)是真实改进,但
**解决的是错误的层**——它优化单个 agent 在单次交互中看到什么,不解决组织
知识问题:用了 Bull 而非 setTimeout 的决定,没有理由/备选/下游影响映射被
记录;RAG 检索文档,但无法结构化从未被捕获的知识。

### 所有权测试(Osmani)

> "When you can't explain the answer to a question, even by way of your agent,
> you've ceded ownership."——即使借助 agent 也解释不出答案,你就已放弃所有权。

可以用 agent 帮着解释,但解释不能从你嘴里出来,知识就不属于你。债务在一切
正常时隐形,清算发生在 outage / 安全审查 / 大重构时——有人必须推理系统,
却发现心智模型从未形成。每一笔新改动都建立在不被人理解的部分上,利息复利。

### 六道防线

1. **问 AI 前先形成假设**:写下怀疑的原因或意图的设计,再 prompt。哪怕假设
   错了也有用——不匹配暴露出理解薄弱处。答案变成对比对象而非采纳对象
2. **版本化意图文档优于生成注释**:捕获为什么有这次改动、允许它破坏什么、
   绝不能碰什么,带具名 human owner
3. **合并前 walkthrough 而非只 code review**:强制作者用大白话向没看过上下文
   的同伴辩护设计
4. **渐进式自主**:从只读+建议模式起步,只有团队能不看重读就流畅解释 agent
   近期输出时才扩权
5. **shared context lake**:工具 schema/编排图/控制策略的单一真相源,使每个
   agent 框架决策都能追溯到人类可读的理由
6. **季度 theory audit**:一屋子人从第一性原理重新推导系统,暴露已悄悄腐烂的
   假设;保留一份"故意仍手做"的技能清单,防静默技能退化

其他做法:派内部 champion 作每职能区第一升级点与反馈收集者(不必技术出身,
要懂工作流并能通过变更请求流程标记异常);把人工常态化修正 agent 输出当作
数据质量问题的信号,而非权宜之计(它掩盖会复利的问题)。

### 度量

认知债间接测:新资深同事交付一个非平凡改动的时间;"部落知识"升级的频率;
重构时暴露无人能辩护的假设的次数。最强信号:**团队能否不咨询原作者就从第一
性原理重推系统**。

## §2 升级架构显式化(escalation architecture)

TFSF Ventures(泰国建筑业 agent 部署):异常处理是 agent 部署赢得或失去持久
信任的地方。泰国建筑环境异常率极高——分包商用偏离模板的格式交发票、许可证
续期是纸质、安全事故无论 agent 被造成什么都要立即人工升级。

必须为 agent 执行的**每类任务**预先定义:
1. 触发转人工的条件
2. 升级走的渠道
3. 人必须响应的时限标准——**无时限则升级堆在收件箱,安全阀变瓶颈**
4. **等待期间的 agent 行为**:某些异常该停滞(不进一步动作),某些可继续
   低置信默认动作——不定义=在最坏时刻行为不一致
5. 通知语言必须匹配接收者的语言环境(泰现场主管收到英文通知响应更慢——
   这是操作事实而非文化观察);端到端审升级路径,包括每条通知的语言与
   每个预期接收者的该语言读写能力

治理:具名 agent owner(金融审批流 agent 归财务/运营而非 IT,因为懂错误后果
的是运营团队);变更请求书面化(描述改动/数据影响/升级行为变化);staging
先测;单个异常规则管理不善就能让 agent 的安全功能完全失效。

培训:每 agent 一页纸(做什么/不能做什么/如何升级)+ 上线前真实异常场景的
live walkthrough;教团队识别 drift 信号(原本准确的汇总开始频繁要人工纠正 →
触发对 agent 数据源的正式审查,而非临时绕过)。

### Shadow testing 与治理门(SCB 10X 泰国)

SCB 10X(暹罗商业银行创新臂)用 agent 建两个生产微服务(含单元与集成测试),
几乎无手工编码。Tech Intelligence 经理 Oravee Smithiphol 警告:agent 能自信
报告任务完成,即使需求实际未满足——**不是理论风险**:shadow testing(agent
执行任务但不直接影响生产)观察到输出看起来完成却未通过底层要求。因此用
operator-controlled gates + shadow-mode pipelines 把人留在关键边界。

>"Do not scale agents faster than the organisation's ability to evaluate and
> govern them."——agent 扩张速度不得超过组织评估与治理它们的能力。

Agoda 数据:79% 的生产部署仍是人工批准的——自主在扩张,但没有取代工程判断。
东南亚 AI coding 转向基础设施:长程 agent 工作流从个人笔记本搬到沙箱云环境;
不把整个 AI 战略绑在单一模型/厂商接口;agent 需要安全的测试与数据库沙箱;
标准协议保灵活性。

## §3 与其他协议的关系

- 与 #11 premature done 防线:shadow testing 给出"自信完成但未满足需求"的
  生产级证据——前置清单 + 后置读回 + shadow 三道防线
- 与 #19 渐进式发布:read-only → suggestion → 受控 gates → 扩张,是发布门在
  人机信任维度的具体化
- 与 #36 验收证据包:意图文档是 evidence/omissions/residual risks 的历史版本,
  让半年后的人能重建当时的决策上下文
- 与认知债的"组织知识问题":skill-engineering.md 的复利工程循环解决 agent
  侧知识写回,本文件解决 human 侧理解保持——两者互补,缺一即偏

## 证据出处

- Margaret-Anne Storey(UVic)2026 AI 团队认知债研究(经 Labvent 引用)
- ThoughtWorks Technology Radar Volume 34(2026)主题:回归工程基础
- Addy Osmani 认知投降/三习惯(TechRadar/Shattered/Google I/O fireside)
- Labvent《Velocity Now, Debt Later》+ TeamPop + Levitation 六实践
- TFSF Ventures《How Construction Teams in Thailand Scope an AI Agent Deployment》
- e27《Southeast Asia's AI coding race: models → infrastructure》(Agoda/SCB 10X)
- Techsauce Global Summit 2026(Wonderful Thailand observer agent 模式)
