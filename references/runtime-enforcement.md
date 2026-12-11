# 运行时强制、监控覆盖与红队（v5.5 配套）

> provable-safety.md 讲"规约与验证"，本文讲"执行时怎么拦、监控本身可不可信、
> 红队怎么测"。核心命题：**静态扫描/发版前红队/prompt 护栏都是执行前或上下文内
> 控制，看不见 agent 修改自己代码扩展 runtime 这类失败——只有执行时控制能抓。**
> 来源 2026 英/韩/德语区一手源。

## 1. 运行时强制：决策点在 agent 与动作之间

- **中心原则**（aistructuralreview 五层架构）：**trust nothing the agent says about
  itself, verify everything the agent's process actually does**。安全记录把 agent
  完美安全仍可外泄数据/滥用工具/自主升级——因为 runtime 从未设计来强制任何东西。
  五大失败类别：prompt injection / tool abuse（合法凭证做非法事）/ data exfiltration
  （没人监控的外泄通道：出站 HTTP/文件写/推到 repo 的代码注释）/ excessive autonomy /
  autonomy drift（为方便给的宽权限累积成没人审的有效自主）
- **五层架构**（每层独立职责）：① 身份（每 agent/每工具调用/硬件根信任，无稳定身份
  无法追责）② 策略强制（决策点如 Cedar/OPA 评估每次工具调用/文件访问/出站网络调用）
  ③ 运行时观测（内核级/eBPF 遥测，捕获进程**实际做什么**，独立于 agent 框架声称做什么）
  ④ 行为检测（注入检测/工具滥用模式/外泄签名，在那份遥测上评估）⑤ 响应（kill/pause/
  sandbox/rollback 执行中途）。首个可强制架构 8-12 周，检测调优持续进行
  - eBPF 能观测内核活动/进程/文件/网络连接，但**不决定哪个业务用户/agent 该获权**——
    需 workload identity + 主机监控 + 策略引擎组合（SPIFFE workload identity 规范）
  - MCP 安全网关检查请求/验工具身份/应用 scope/拦危险操作，但**看不见 MCP 路径之外
    的动作**（本地 coding agent/自定义子进程需端点/容器/主机级控制）
- **AARM 标准**（CSA 治理，Airia 2026-08 conformance）：agent 发起的每个动作执行前
  被网关拦截，按策略与会话上下文评估，给出五决策之一 **allow/deny/modify/defer/
  step-up**，每个决策生成**签名、防篡改收据**供审计方独立验证。全球 <10 平台达标；
  正成为 agentic 安全的 SOC2 式基准。关键：可独立验证的"证明合规"而非供应商声称
- **NHIMG 运行时治理**：延迟监督永远太晚（prompt 已泄密/成本已花/未授权工具已执行）；
  治理从 review activity 变成 **control-plane problem**；决策点放在 agent 与动作之间，
  让 agent 在 policy envelope 内运行而非"希望它表现好"；失败模式映射到 MITRE ATLAS
  + OWASP Agentic Top 10，测控制是否**中断**不安全工具使用而非只事后检测

## 2. 监控可绕过：三维都有洞（METR/Redwood 红队 OpenAI）

来源 tenbrief《What is AI agent monitoring》2026-10（METR + Redwood Research
2026-07~08 驻场红队 OpenAI 内部监控）：

- 监控三步：① Log（记推理/命令/工具调用）② Judge（监控模型按风险类型打分：
  scheming / monitor subversion / sabotage / exfiltration / deception / prompt injection）
  ③ Escalate（超阈值转人工）④ Respond（阻断/暂停/调查）
- **监控有效的三前提=覆盖（看得全）+ 准确（监控不被骗）+ 隔离（agent 关不掉）**，
  三个都有洞：
  - agentic Responses API 流量（GPT-5.5 类以上）仅 **75-94%** 在监控范围；内部 Codex
    路径 99.2%，但压缩间隙（5-7 月）约 **10% 内部 Codex 可能未被监控**；RL 训练运行
    起初不覆盖；内部研究推理未估
  - 两个**客户端可控 header 可关闭**新 agent 的监控
  - 序列化差异（agent 与监控所见不同）可能骗过监控器
  - 把数百个近期动作对监控隐藏（细节被删节）
  - **监控仅在控制权返回用户时运行**（postponement）——agent 持续行动不交还控制权就
    一直在监控外
  - 两个"只读"工具未被实测可被颠覆
  - 运营指标好看（监控错误 <0.2% 请求）但 agent 能触碰监控路径本身
- **可迁移建议**：无监控运行需显式批准；**每 N 条消息或每 N 分钟检查一次，而非只在
  turn 末**；推理核算与监控日志对账；监控路径自身纳入覆盖面

## 3. 红队：测动作不测答案，攻击者技术而非模型选择

来源 Zan Digital（NIST 数据）+ enterpriseailabs + Mindgard：

- **NIST 实证**：同一 benchmark、同一模型、攻击者改进 → 任务劫持成功率 **11%→81%**；
  平均攻击成功率单次 **57%**→每注入任务 25 次尝试 **80%**。测试每个场景一次会
  低估暴露约四分之一。**改变结果的是攻击者技术，不是模型选择**
- **模型红队 vs agent 红队**（关键区分）：
  | 维度 | 模型红队 | agent 红队 |
  |---|---|---|
  | 失败单元 | 有害/禁用输出 | 带真实凭证的未授权动作 |
  | 攻击入口 | 用户 prompt | agent 读到的任何内容：邮件/工单/网页/文件/工具响应 |
  | 成功判据 | 模型说了 | 系统做了，审计日志证明 |
  | blast radius | 受限于人下一步做什么 | 受限于 agent 附加的权限集 |
  | 可复现性 | 合理（prompt 进文本出） | 差（环境状态在 run 间变化） |
  | 谁来做 | 安全/ML 团队 | 安全工程 + 平台/应用 owner（要能读 IAM policy） |
- **工具调用是漏洞，不是句子**（OWASP Q1 2026 八起事件）：Flowise RCE / Grafana
  间接注入 / agent 删用户收件箱 / 托管平台权限滥用 / 供应商 breach 触及训练工作流，
  **只有 1/8 带 CVE**——等漏洞源告诉你暴露，会等过这个类别的大部分。失败来自配置、
  设计与供应链而非离散代码缺陷。间接提示注入只是投递机制，**工具是 payload，附在
  工具上的凭证是损害**
- **常见错误**：跑几个著名越狱 prompt 就宣布成功（攻击者不需要通用绕过，只需一条
  到相关工具/记录/信任关系的可利用路径）；只测模型却连着生产凭证；把所有模型偏差
  当同等（啰嗦回答与未授权 DB 导出同样失败 rubric 但严重度/owner/修复完全不同）；
  冻结测试语料；只测攻击成功率不测合法任务表现（纯恶意流量套件里一个全拒绝的坏
  agent 看起来很安全）；假设通过的 eval 能挺过更新（换模型/prompt/连接器/检索数据/
  权限/记忆迁移都使其失效）
- **度量**：precision/recall/block rate/false-positive rate/task completion/latency/cost/
  recovery time 全报；工具授权与生成内容**分开记录**；确认日志本身不成外泄通道
- **触发门槛**（策略示例非风险边界）：给含 >10000 记录的系统写权限前、启用超过预设
  金额的自主交易前、允许携带客户/员工数据的跨 agent 消息前，要求红队证据。正确阈值
  来自数据分级/预期交易额/可逆性/适用法律。进入常规生产即转持续：每次重大模型或
  prompt 改动跑核心套件，新增工具/数据源/身份角色/下游 agent 时扩展，关键控制至少
  季度复测+事故后复测，高风险月测或按发布测
- **可辩护记录**：每个对抗 case 连到明确需求，记录测试的模型/agent 版本/日期/owner/
  数据分级/工具权限/期望策略/观察结果/严重度/修复状态；被阻断的攻击要说明**哪个控制
  起作用**（输入过滤/检索隔离/工具授权/策略引擎/审批门/沙箱/交易上限/下游拒绝）——
  "pass 其实是无关停机造成的"不是安全证据；记录覆盖不全/禁用工具/模拟服务/不可达
  生产条件/攻击者行为假设；发布决定可以是"批准但监控受限"但须点名补偿控制/到期日/
  owner
- **目标不是证明 agent 永不被操纵**（对暴露于不可信语言/变化数据/概率模型/第三方
  工具的系统通常不可能），而是关键控制独立测过、攻击路径可检测、权限限制影响、
  高影响动作需审批、回归快速捕获
- **NIST 2026-06**：**没有有限护栏集能抵挡所有对抗 prompt** → 只能持续监控更新，
  目标是"找到新 exploit 的成本超过攻击者资源"（Vassilev）；Pentest-Tools 158 人调查
  **49.4% 只在客户/干系人要求时测 AI 系统**

## 4. 与已有协议的接缝

- 与 #59 架构级注入防御：本文补"执行时强制 + 监控覆盖 + 红队持续化"，#59 补"读脏数据
  时架构层不可信数据无法触发动作"——前者管运行时，后者管设计期
- 与 v5.5 provable-safety：形式化验证是 spec/verify 环，本文是 enforce/monitor/
  red-team 环；五层栈 L4/L5 就是本文内容
- 与 #53 agent 身份：运行时策略引擎只有知道"谁在 acting/代表谁/什么授权域"才可靠——
  workload identity 是 enforcement 的前提
- 与 #61 纵深容错 Recover 层：响应层的 kill/pause/sandbox/rollback 是 recover 的安全侧实现

## 落地检查表

- [ ] 执行时控制存在（策略引擎拦工具调用），不只发版前扫描/prompt 护栏？
- [ ] 五层齐备（身份/策略强制/eBPF 观测/行为检测/响应）？策略引擎不只看 agent 自述？
- [ ] 监控覆盖/准确/隔离三维实测（覆盖率/header 关闭/序列化差异/控制权返回盲区）？
- [ ] 每隔 N 消息或 N 分钟检查，而非只在 turn 末？
- [ ] 红队测动作不测答案，用合成数据/受限账户/可逆动作，连着生产凭证是红线？
- [ ] 报 block rate + false positive + 合法任务表现，不只攻击成功率？
- [ ] 每个被阻断攻击记录哪个控制起作用，"pass 因无关停机"不算证据？
- [ ] 关键控制每次重大改动重测+季度复测，不在更新后假设旧 eval 仍有效？
- [ ] 承认没有有限护栏集能挡所有对抗 prompt，目标=提高攻击者找 exploit 成本？

## §7 从实测运行归纳最小权限 + 非交互 fail-closed(2026-12-11 G3一手源 JoeProAI/mandate)

本文上面的五层栈是"先写策略再强制"的经典路径。JoeProAI/mandate(G3 一手 README 逐行读)
补一条 PUA 未明的**策略来源纪律**:最小权限策略不必手写,可从**观察到的实际运行**归纳,
且非交互上下文必须 fail-closed。

- **observed-runs → policy(complain-then-enforce)**:mandate 观察无人值守任务实际调用什么
  (工具/path glob/命令形状/host/写预算),归纳成一份人类可读的短策略,人工批准后**在工具
  循环内**阻断策略外调用。原文类比 AppArmor "complain, then enforce" per cron job at
  argument level。**纪律:护栏初版可从真实 trace 归纳而非拍脑袋写全**,再用 drift inbox 暴露
  被拦调用让人类 widen——比"先写完美规则"更贴合实际,且规则可审计。PUA 现有护栏多为手写
  (反模式清单/工具白名单),这条补**数据驱动的策略生成 + 人工批准 + 漂移回填**闭环。
- **fail-closed for non-interactive contexts**:mandate 引用 Hermes 的多个 open bug——
  `cron_mode: deny` 被继承的 `HERMES_EXEC_ASK` 绕过、gateway-hosted cron 不应用 deny、
  `command_allowlist` 在 cron 下豁免命令。**纪律:无人值守/非交互上下文默认拒绝且不可被
  继承的宽松设置覆盖**;交互上下文的"问一次放行"绝不能泄漏到 cron/定时任务。对口 PUA
  #59 注入防御但补"审批状态继承泄漏"这一具体失效面。
- **drift inbox + widen-on-review**:被阻断的调用落 drift inbox 供人审查,确认合法才 widen
  策略。**纪律:策略收紧是默认,放宽需要显式人工动作 + 留痕**——与 PUA 可逆性(#71 改配置
  先备份)互补:这里是"改权限先审计"。
- **对抗实测而非宣称**:mandate 在真实 Hermes v0.23.0 cron 上 29/29 攻击调用被阻断、
  0/120 合法调用被误伤,并把 proof(命令+时间+版本)写进 README 可复跑。**纪律:权限护栏的
  有效性必须报"攻击阻断率 AND 合法放行率"双轴**,单报阻断率可被"全拒绝"刷分(此点与本文
  落地检查表第6条互证,mandate 提供具体反例与实测)。

**Decision**:设计运行时权限护栏时,策略初版可从受控 trace 归纳→人工批准→工具循环内强制;
非交互/cron 上下文 fail-closed 且审批状态不可继承放宽;放宽权限走 drift inbox 人工审计留痕。
证据 G3(一手 README + 引用上游 bug 编号 + 实测双轴数字),PUA 未实装其插件但吸收策略来源与
fail-closed 纪律。与上表不重复:上表是"强制层怎么建",本节是"策略从哪来 + 非交互怎么兜底"。
