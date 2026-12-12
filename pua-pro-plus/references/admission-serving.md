# 服务化可靠性：准入控制与公平调度（v5.3）

> 前六性原理全在管"单次任务执行逻辑的可靠性"（工具/步骤/采样/人/控制面/可逆性），
> 本文补上完全空白的一层：**当 agent 从"一个任务"变成"一个要扛并发流量的生产服务"，
> 可靠性住在准入、排队、公平与容量调度里**。来源为 2026 中/英/繁中/日/韩多语种搜索
> 的一手工程实证，每条带出处，落地检查表在末尾。

## 1. 为什么这是独立的一层：agent 负载和 chat 负载根本不同

- **突发风扇出（fan-out burst）**：Audible/SAP KubeCon 演讲《Your Self-Hosted LLM
  Needs to Say No》(Harshul Jain & Parv Khatri)：单个 coding agent 任务读 14 个文件、
  跑 10 个测试 → **2 秒内发 40-50 次 LLM 调用**，取代了人类 chat 的慢间隔。一个
  agent 任务就能压垮原本服务"一次一个人 chat"的自建推理集群
- **KV-cache 承诺语义**：请求一旦 admit，prefill 就占用 KV 显存，并**一直持有到
  decode 完成或断连**；输出长度在最后一个 token 前未知。因此 admission 必须在
  ingress、在任何 GPU 显存分配之前发生（agent/gateway/router/engine 默认都不检查
  "还有没有位置"）
- **Middle-Phase Thrashing**（CONCUR，微信深度长文）：并发 agent 越多可能越慢——
  多个 agent 共享有限 GPU KV cache，LRU 把"正在等工具返回"的 agent 缓存当冷数据踢掉，
  恢复时重算前缀，陷入"踢缓存→重算→再踢"死循环；显存看似用满但命中率暴跌。
  CONCUR 在 agent 框架与 serving engine 间加 Agent 级拥塞控制（AIMD 加性增/乘性减
  活跃窗口），Qwen3-32B 吞吐 **+4.09×**、DeepSeek-V3 **+1.90×**
- **provider quota thrash**：gateway fan-out 到托管 API 撞 TPM/RPM，重试放大负载，
  用户看到 429 混入数秒延迟——OpenAI 2023-11-08 路由内存耗尽、Anthropic
  2026-01-21 Sonnet 4.5 容量降级两起真实过载事故都走向"更早 load shedding +
  容量探测"而非"更快的引擎"

## 2. Admission Control：容量是"开工前花掉的预算"

- **容量信号必须 <50ms 可行动**："不要用模型决定要不要调用模型"；按可靠性排序的信号：
  ① 每模型池在途并发（active prefill+decode slots vs 硬上限）② 在途估算 token
  （已 admit 的 prompt + 预留的 max output，超预算即拒）③ 队列等待估计（预测到
  首 token 的等待 > 交互 SLO 就拒交互流量或改道小池）④ provider 剩余配额（header
  或本地 token bucket 同步）。硬并发上限来自负载测试（p95 TTFT 骤增点之下留 headroom
  给重试/hedge），不是"GPU 数 × 猜测"
- **三类流量分开队列**（technologyonthe.net 2026-09 playbook）：Interactive（严格
  TTFT SLO、最低 max tokens）/ Agent（工具循环，延迟容忍更高但用户可见，**cap fan-out
  防一个 agent 开几十个并行调用**）/ Batch（尽力而为、可等分钟、高交互需求时永不
  抢 interactive 槽）。一个 FIFO 装所有流量 = batch eval 毁掉 chat TTFT
- **公平与利用率分离**：高利用率调度仍会饿死小租户。用 weighted fair queue / deficit
  round-robin，按认证产品层加权（enterprise 更高权重和并发上限，不是无限插队），
  admit 时按估算成本计费、完成时对账；**为健康检查/审批/取消/事故响应保留容量**，
  否则过载时blocked 掉的正是恢复所需的控制面
- **fan-out 预限与容量租约**（Applied Technology Index 2026 对比分析）：能生子 agent
  的 planner 拿到的应是 **capacity lease** 而非组织池直接访问权——把父分配拆给分支、
  未用要归还；强制最大树宽/深度/活跃请求/重试预算；投机分支压力时第一个 shed；
  必需验证不能为腾出起草容量被静默删掉；任务阶段标 required/optional/replaceable，
  让 scheduler 按策略顺序降级

## 3. Backpressure 是 planner 可见的协议，不是裸错误

把低层错误翻译成少数几个运行时决策（模型可被告知资源紧张，但不能掌控权威计数器；
reservation/release 逻辑在 prompt 和模型生成代码之外）：

| 决策 | 含义 |
|---|---|
| admit | 容量已预留，可执行 |
| queue | 可等到声明的 not-before 时间（须在 deadline 内） |
| narrow | 减 subagent 数/上下文/output ceiling/检索广度/可选验证轮次 |
| reroute | 用预批准的模型池（能力/策略/配额兼容） |
| defer to batch | 非交互工作移入单独 admit 的队列 |
| reject | 没有满足 deadline/预算/策略的安全路径 |
| operator action | 计费/配额/凭据/区域/合同需要人处理 |

- **goodput-under-admission 判据**（KubeCon）：评估分母必须含被拒请求——一个拒绝
  95% 流量、干净服务 5% 的策略不能宣称 100% SLO 达成
- **provider 信号归一化**：容量记录含 provider/account/workspace/region/endpoint/model/
  共享池 ID、各类限额与剩余、滚动与月度 spend headroom、队列条目与入队 token、当前
  并发/队列深度/最老等待、错误类型与结构化 code/Retry-After/request ID、temporary/
  action-required/permanent/ambiguous 分类、真相来源。**缺失 header = 未知容量而非
  无限容量；provider 最大值是上限不是保证可用；四舍五入的剩余量保持"已取整"标记**
- **retry 前提全满足才重试**：错误为 temporary + 等待在 deadline 内 + provider 与本地
  预算都在 + SDK 未做等价重试 + 幂等或有效幂等键 + 副作用确认未发生或可对账 + 不违反
  已撤销的权限/过期审批 + jitter 防同步重放。无外部工具的模型推理可重复但不同（第二次
  生成可能选不同动作）；若首次请求在断连前可能已建工具调用/外部副作用，按 ambiguous
  对账而非盲目重生成（与 failure-amplification.md §2 / reversibility-saga.md §3 同源）

## 4. Agent 服务化 SLO：传统三指标不够

- **传统 SRE 用可用性/延迟/错误率；agent 服务必须多三个维度**（Thoughtworks 经
  0632999 转述 + 阿里云 Well-Architected BP-REL-12）：
  ① **任务完成度**（任务最终完成比例——要定义"完成"是模型返回结果还是通过质量校验，
  建议后者）② **业务正确度**（答案业务语义对，非只格式对）③ **成本可控度**（单次
  任务在预算内）。"在线但无用"（可用性 100% 但完成率 60%）必须能被发现
- **核心 SLI**（阿里云 BP-REL-12）：任务完成率、端到端时延（多步记总时延，P50/P90/P99）、
  TTFT、输出质量评分（LLM-as-Judge 或用户反馈，分维度）。Error budget 机制：SLO 余量
  足允许激进变更，接近阈值冻结变更集中稳定性
- **可控性指标**（CSDN 光剑AI）：生产级 agent 可控性≥85 分——干预响应≤10s（≥90 分）、
  回退成功率≥95%（≥95 分）、可解释性达标率≥80%（≥80 分）；依赖管控平台的全局开关/
  灰度/参数热更新，回退模块记录每次请求与结果
- **深度健康检查端点**（阿里云）：不应只返回进程存活，还要验证模型加载完成、GPU 正常；
  网关/ALB 据此自动剔除不健康后端；权重路由做蓝绿灰度，出错快速回调

## 5. 五层可靠性工程链与三个反馈闭环

- **五层不是流水线是循环**（Datadog/Thoughtworks）：① SLO 定义（决定重放保留什么数据）
  → ② 流程可重放（输入/上游上下文/模型版本/tool 结果/最终决策五件事全归档，把
  "用户报 bad case"变成可定位 bug）→ ③ trace 全链路（每步 LLM/工具/状态变更抽象成
  span，父子关系成决策树）→ ④ 离线+在线评估合并为同平台同 rubric（Anthropic 内部
  production monitoring rule 与 model eval rule 共用 rubric）→ ⑤ 反馈闭环（生产 trace
  自动合成反例样本进下一轮 eval）。SLO 决定重放数据、trace 提供评估样本、评估反馈到
  SLO，每轮让下一轮 SLO 更精准
- **三个频率分离的反馈闭环**（Dynamo/llm-d 集群推理实践）：Serving loop（μs–s，
  queue/KV overlap/step budget/deadline，每请求只有一个当前 owner）/ Planning loop
  （s–min，arrival rate/service time/KV pressure/SLO，调 P:D 比例、副本、并行配置，带
  window/cooldown/warm capacity）/ Resilience loop（s–min，lease/health/revision/
  transfer failure，fence/drain/replace/rollback）。**高频请求状态不直接触发资源重建**
  ——这是一条被反复验证的隔离：一次请求失败、一个 worker 失效、整个 revision 回滚
  三者泾渭分明
- **L0-L5 独立证据验收**：从配置、渲染、加载、选择、物理传输到业务端到端收益逐层建证据；
  "Pod 就绪 ≠ KV transfer 可用；Router 选中 P/D pair ≠ Decode 真消费了远端 KV；
  kernel 正常 ≠ 队列和租户公平满足 SLO"——与 evals-security.md §3"后置条件读回权威系统"
  同源

## 6. HITL handoff 接缝：人在环的可靠性是排队问题

来源 zonflip《Where AI Agents Break: The Real Engineering Behind HITL Handoffs》(2026)：

- **失败几乎从不在模型里，在模型与人的接缝里**——状态丢失、context 被误读、队列无界增长、
  审核者在堆积下加速 rubber-stamp。造成 SLA 违约、合规缺口、信任侵蚀
- **边界识别外部化为策略**：overconfidence（越过无权决策）与 over-escalation（为
  权限内决策打扰人、训练审核者忽略升级）同源——handoff 边界从没在设计期定义。
  "不确定就问人"写在 system prompt 里会与其他指令竞争、长run 退化、无法独立审计/版本化——
  **升级策略属于编排层不是推理层**，应是图边/规则/阈值，可日志、可测试、可改而不重写 prompt
- **context window 是 RAM 不是 storage**：把完整消息历史倒给下一个 agent = 传递工作记忆，
  下游继承的不只是事实，还有每一步累积的框架、假设与推理错误。handoff 五步各自是独立
  工程挑战：识别边界 / 保全状态 / 以人能理解行动的形式呈现 / 等待数小时不丢状态 /
  人行动后正确恢复——生产系统五步全部刻意设计
- **与审批疲劳防线咬合**（reliability-layers.md §2 / control-plane.md §4）：只在不可逆/
  高影响点设硬门，其余用窄权限+分类器；升级率校准 10-15%，持续监控自动批准率

## 落地检查表（动手前逐项）

- [ ] 容量信号能在 50ms 内行动？硬并发上限来自负载测试而非 GPU 数猜测？
- [ ] Interactive/Agent/Batch 三类流量分开队列？单 agent fan-out 有上限？
- [ ] admission 在 ingress、GPU 显存分配之前？queue/defer 在 deadline 内？
- [ ] 公平用 weighted fair queue，且为健康检查/审批/取消/事故响应保留容量？
- [ ] planner 拿的是 capacity lease 而非组织池直连？投机分支最先 shed？
- [ ] backpressure 翻译成 planner 可见的七态决策，权威计数器在 prompt 之外？
- [ ] SLO 含任务完成度/业务正确度/成本可控度三维，"在线但无用"可发现？
- [ ] 评估分母含被拒请求（goodput-under-admission）？
- [ ] 五层可靠性链成环：SLO→重放→trace→评估→自动反例合成反馈？
- [ ] serving/planning/resilience 三闭环频率分离，高频抖动不触发资源重建？
- [ ] 升级策略在编排层（图边/规则）而非 prompt？handoff 五步全部设计？
