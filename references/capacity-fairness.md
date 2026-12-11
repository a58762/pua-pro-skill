# 容量工程与故障矩阵（v5.3 配套）

> admission-serving.md 的"如何决策"配套本文的"如何测、如何留证、如何不被指标骗"。
> 来源 Applied Technology Index 2026、Audible/SAP KubeCon、iThome 实战、Clay 3.5 亿
> agent、CONCUR 论文数据，多语种一手源。

## 1. 容量规划不是拍脑袋：常态化流程

CSDN《AI Agent 生产环境 SLA 优化：99%→99.9%》给出四步容量规划：

1. **Benchmarking**：定义典型请求模式（简单问答/复杂分析/带工具调用），隔离环境压测
   得到单实例吞吐、资源、延迟关系曲线
2. **Load Modeling**：把生产真实流量分解为模式混合，预测增长（"下季度用户 +50%，复杂
   任务占比 +10%"）
3. **Stress Testing**：全链路压测，含下游（LLM API/数据库/外部服务），k6/Locust 模拟
   混合流量找端到端瓶颈；**必须模拟坏情况**（下游变慢、返回错误、被限流）——该团队
   曾因未测第三方限流场景，生产被限流时服务雪崩
4. **弹性规则**：从压测结果制定 autoscaling（如 CPU 持续 3min>70% 且 P99>2s 扩容）

**autoscaling 不是瞬间救援**：iThome 强调 Queue 与 Backpressure 仍不可少，错误 burst
设定让下游收大量 429/503；Clay（Interrupt 2026，月跑 3.5 亿 GTM agent）实测 agent
**90% 时间在等待**→ Lambda 按墙钟计费贵到用不起、ECS 随机宿主机故障打断长任务，正解
是持久化工作流（队列+周期检查点，断了从断点续跑）；TCP 拥塞算法式自适应背压吞吐
**+4-10×**，缓存省 **70%** 成本，**限时强制返回反而质量更高**。

## 2. 期限/公平/饥饿：别只看吞吐量

iThome 多代理并发实战给出 agent 服务特有的四个 SLI（传统吞吐率无法替代）：

| 指标 | 定义 |
|---|---|
| 期限达成率 | deadline 前完成任务数 ÷ 已完成任务总数 |
| 重复副作用率 | 重复寄信/写入次数 ÷ 外部动作总数 |
| 饥饿率 | 等待超内部上限且未执行任务数 ÷ 入队任务总数 |
| 资源利用率 | 资源实际忙碌时间 ÷ 可用时间 |

配合 Queue depth、P50/P95/P99 等待、吞吐、各资源饱和度、429/503 比例、平均重试次数、
每任务 token/成本、人工核准等待、不同 tenant 服务差距。**"把每秒完成数拉高，却让高风险
任务跳过 Reviewer，或让普通任务永远没机会执行，都不算成功。"**

调度不是平均分配：让业务期限、风险、下游容量共同决定顺序——36 事件进 Admission Control
（去重/越界/超配额）→ urgent/standard/batch/approval 四队列 → Scheduler（期限/优先级/
aging/依赖/公平）→ Resource Gates（model/Gmail/ERP/tenant slots）→ Supervisor →
State Store/Checkpoint。**Task Queue、Scheduler、Resource Gate 三者不能混成一个"最大
同时任务数"，否则加模型并发会先把 ERP/数据库压垮**。

## 3. 故障矩阵：不只测稳态吞吐

Applied Technology Index 给出的生产评估必须覆盖的组合故障（节选，完整 15+ 场景）：

- 同步发布突发低于"每分钟公布平均值"（锚定 provider 加速控制 acceleration limit）
- 一个 tenant 吃掉大部分 RPM、另一个吃掉大部分 TPM
- 预测命中缓存时长上下文 cache miss
- 输出膨胀超出预测的 token reservation
- provider 429：带有效 Retry-After / 无 Retry-After / spend-cap 错误码三种
- SDK、gateway、workflow 三层重试策略叠加
- fallback 时共享 model-family 配额
- Batch 队列被低优先级工作填满
- 区域/端点 failover 且配额池独立
- 父 agent 取消而子 agent 还在等容量
- provider header 缺失/延迟/取整/与本地计数不一致
- worker 仍持 reservation 时配额变更
- 外部副作用已发生但模型响应丢失
- 不同权益 tenant 共享一个 gateway-wide limiter
- 触发加速控制的流量爬坡

**"最强的设计不是达到最高突发吞吐的设计，而是在保持优先级、策略、deadline 与副作用
正确性的同时，无重试风暴地回到稳定运行的设计。"**

## 4. 静默失败：容量层的 phantom 信号

- **KV cache 静默失败**（KubeCon）：KV 用量峰值 0.5% 但队列深 24 请求时，基于缓存阈值
  的策略读平线 → 全部 admit。教训：单一容量信号会骗人，必须多信号交叉
- **phantom drift 的容量版**（silent-failure-drift.md §2 同源）：资源争用/延迟打断推理
  症状像模型漂移实为基础设施；调度层要先排除容量问题再归因模型
- **Reservation 泄漏**：过期的 abandoned reservation 要 expiring，并保留足够证据防止
  延迟响应把同一容量释放两次（double-release）

## 5. 可移植容量记录（provider 归一化最小集）

provider / account-org / project-workspace / region / endpoint / model / 共享池 ID；
request limit / remaining / reset-replenish estimate / observation time；input/output/
combined/cached/image/audio/provider-adjusted token units；滚动与月度 spend headroom /
tenant-workflow budget；Batch 队列条目与入队 token；当前并发 / 队列深度 / 最老等待；
provider error type / structured code / Retry-After / request ID；temporary /
action-required / permanent-for-route / ambiguous 分类；真相来源（header / provider API /
console / gateway rule / local estimate）。

三条铁律：**缺失=未知非无限；最大值=上限非保证；取整=保持取整标记。**

## 落地检查表（容量与测试）

- [ ] 容量规划走过 benchmark→load model→stress→elastic rule 四步？
- [ ] 压测含"坏情况"（下游慢/错误/限流）而非只稳态？
- [ ] 追踪期限达成率/重复副作用率/饥饿率，而非只看吞吐？
- [ ] Queue/Scheduler/Resource Gate 三者职责分离？
- [ ] 故障矩阵覆盖 provider 429 三型、三层重试叠加、父取消子等待、副作用已发生响应丢失？
- [ ] 多信号交叉验证容量，防单信号静默失败（KV 0.5% 但队列 24）？
- [ ] abandoned reservation 会过期且防 double-release？
- [ ] provider 信号归一化且遵守"缺失≠无限/上限≠保证/取整保持标记"？
