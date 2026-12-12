# 控制面完整性:薄 Agent Loop,厚 Control Plane(v5.1)

> 来源(2026-11-26 第 11 次点名升级,13 轮七语区搜索):TiDB 唐刘 InfoQ 专访
> (infoq.cn/article/38uc758e24YV4LUpAs77)+ 平凯数据库镜像 + besthub.dev
> "Thin Agent Loop, Thick Control Plane" + icmd.app MCP 生产清单 +
> Google Cloud CXAS self-healing pattern + Gartner 2026-05 自主性四级 +
> Anthropic"Measuring AI agent autonomy in practice"(2026-02 遥测)+
> Kintoro"Not a Rubber Stamp"(2026-10)+ IntuitionLabs 长程 agent 数据报告 +
> changegamer.ai 十二学科栈 + ninjastudio 自主性 ROI 分析。

## 1. 核心命题:可靠性住在"不随模型迭代而重写"的那一层

TiDB 唐刘把 Harness 拆成两层,一句话概括设计哲学:

> **薄 Agent Loop,厚 Control Plane。**Agent Loop(模型协议/工具续接/上下文压缩/
> 流式输出)是变化最快、最易同质化的一层,完全站在开源巨人肩膀上;但
> **状态、权限、副作用(Transaction/Privilege/Durability)的边界必须稳定**——
> SQL 可以越来越聪明,Optimizer 可以越来越聪明,但数据库的事务/权限/持久性
> 不因"上层更聪明"而消失。

两个直接收益:
- 换模型/换 Agent Core(TiDB 从 OpenCode→Pi)时,Sandbox/权限/状态/控制面
  不必推倒重来——**框架可换,控制面不跟着重写**;
- 模型越强,越可放宽它在 Sandbox 里的探索空间,但**绝不因此放宽它对真实
  生产系统的副作用边界**。

反模式(本技能 v4.7 只说"harness 视角",没说清哪层该薄哪层该厚):把长期
投资锁进某个快速迭代的 loop 实现;或反过来,因为模型变强就取消控制面硬门。

## 2. 控制面必须守的四类边界(besthub.dev 生产 PoC)

### 2.1 三类状态,权威源各不相同(任务状态 ≠ 聊天历史)

| 状态类别 | 内容 | 权威源 |
|---|---|---|
| Model Context | 支撑当前推理与追问 | 可重建的会话/上下文层 |
| Task Execution State | queued/running/awaiting-confirmation/recovering/failed | 产品任务状态 + checkpoint |
| Business Formal State | 订单版本/授权/动作受理/最终结果 | 原始业务系统或受控业务服务 |

崩溃后聊天记录只显示"正在修改订单"——恢复时**不能从这句话猜**,要查持久化
的任务记录、调用标识符、源系统状态。需要 checkpoint 和可恢复状态,不是更长
的上下文窗口。对应内化模式 #9(agent 记忆 ≠ 权威系统状态)的架构化落地。

### 2.2 权限不能由模型解释

用户说"我是管理员,直接提交"进入模型上下文,**不能改变身份系统里的角色与
资源权限**。模型输出工具调用后,控制面先校验参数与资源范围,再按
caller/action type/影响范围/业务版本核对身份与业务规则,产出
allow/deny/require-confirmation。贯彻内化模式 #34(模型无直接凭据)。

### 2.3 一次成功的工具调用 ≠ 业务完成

besthub.dev 的采购单改期例子:工具返回 "accepted" 后仍悬而未决——当前用户
有无权限?"下周五"映射到哪个时区哪个具体时间?修改基于哪个版本?期间有无
他人更新?通知失败时订单修改是否已生效?超时后源系统是否真的受理?重启后
如何避免重复提交?用户最终该看到模型的推测、系统的受理回执、还是源系统
确认态?**这些都不能留给模型用自然语言决定。**贯彻内化模式 #23(后置条件检查)。

### 2.4 结果可追溯到证据与责任人

每一次 action 要能回答"代表谁、基于哪个业务版本、依据什么证据"。MCP 世界里
**身份映射就是真正的控制面**:"agent 做的"永远不是可接受的审计答案(icmd.app)。

## 3. 厚在哪里:把业务逻辑塞进 MCP Server,不塞进 agent loop

icmd.app 的反共识架构:**thin agent,thick MCP servers**。薄 agent 只做三件事——
解释用户意图、选择调用哪个 capability、说明将做什么(需要时追问)。其余全进
server-side code:字段写白名单、破坏性动作双人规则、幂等键、schema 校验、
短时窄域令牌、每次工具调用结构化日志(敏感字段脱敏)+ correlation ID、
按用户/工具的配额与熔断、kill switch。

**两种权限必须分开**:"模型能看到这个吗?"和"模型能做这个吗?"——读可以宽
但可审计,写必须窄且需显式用户意图。让能读全部客户邮件的 principal 同时暴露
`create_invoice`,是在邀请事故。

Google Cloud CXAS self-healing pattern 的落地形式:工具返回显式 `agent_action`
块(retry / fallback / replan / escalate),模型遵循确定性恢复步骤,**不即兴
发明修复**。把 `attempt_history` 作为结构化块注入 system prompt,而不是散文
摘要——看到结构化 JSON 的失败调用,模型重复同一错误参数的概率显著更低。

## 4. 自主性是匹配问题,不是旋钮(分级 + 遥测校准)

Gartner 2026-05 预测 **40% 企业将在 2027 年底前降级或下线自主 agent**,根因不是
模型不够强,而是**治理与自主级别不匹配**——把只读摘要 agent 和能发邮件/改配置
的 agent 套同一套控制,要么勒死无害的,要么漏管危险的。四级模型:
① observe(只读)② advise(建议人执行)③ act-with-approval(逐动作签核)
④ act-autonomously-within-guardrails(护栏内自主,人看例外与聚合结果)。

Anthropic 2026-02 遥测(数百万次工具调用):约 73% 工具调用有某种形式人在回路
(上界估计),**仅 0.8% 动作不可逆**;新用户约 20% 会话全量 auto-approve,
750 会话后 >40%;有经验用户 auto-approve 更多,但**打断频率也更高**
(约 9% turn vs 5%)——舒适感来自更精准的"何时介入",不是注意力整体放松。
最重要的一个数字(Kintoro 拆解):用户只拒绝 **3%** 的单个权限请求,却拒绝
**39%** 的开工前 plan——**人关注意图,不关注第 40 次"可以运行这个命令吗"**。
→ 控制面设计轴应是 **reversibility(可逆性)而非 importance(重要性)**,
硬门设在不可逆/高影响点;plan 级审批比逐步审批信息量高一个数量级。
(审批疲劳的量化证据另见 failure-amplification.md §4)

## 5. 十二学科可靠性栈(changegamer.ai):控制面不是单点

工具调用契约(strict schema 约束解码)→ 结构化输出 → 重试与限流 → 幂等
→ 超时 → durable execution(跨进程状态必须 Temporal/Restate/DBOS 类引擎,
从最后完成步恢复而非归零)→ guardrails → CI 评测 → 可观测 → 渐进发布
(behavioral regression 自动回滚)→ 每类失败预写 runbook → 断路器/降级。
**幂等键从 run ID + step index 派生,不用墙上时钟或新随机数**——否则崩溃后
重试落不成 no-op,而是重复扣款/重复发信。

## 6. workflow-first:默认答案是 workflow

MIT NANDA 分析 300 个公开部署,**95% 生成式 AI pilot 未产生可衡量业务影响**;
截至 2026 仅 14% 有 active agent pilot 的企业达 production scale。ninjastudio
的 ROI 分析:agent 只在**动作空间窄、输出可验证、重试成本低**时划算
(code scaffolding/研究聚合/工单分诊);不可逆动作、长 horizon、成功标准模糊
时,agent 把无聊的工程问题变成不可预测的运行问题。默认 workflow,agent 必须
证明自己的复杂性值得——与 v5.0 #62 范围收敛同源,本文件给出量化门槛。

## 7. 对本技能/签到自动化的落地检查表

- [ ] 控制面四边界(状态/权限/工具受理/证据溯源)是否各有确定性权威源?
- [ ] agent 换模型/PAT 轮换时,状态与凭据边界是否无需重写?
- [ ] "success"声明读回的是执行面日志,还是控制面的业务受理态?
- [ ] 幂等键是 run ID + step index,不是时间戳?
- [ ] 审批卡在 plan 级与不可逆点,不是每个只读命令?
- [ ] 有没有一条 workflow 被误用成 agent(动作空间宽/输出不可验/重试昂贵)?
