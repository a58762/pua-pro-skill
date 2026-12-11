# 成本工程 + 内存治理 + HITL 升级设计（v4.2，来源：zdnetinside/agents-lib/hayagriva/Letta-MemGPT 谱系/arion/cynked/goaspi/domo/zonflip）

## §1 成本工程（cost-per-task，不是 cost-per-request）

### 计量先行（90 天路线图第 1-15 天）

- 每个 model call 打标：agent id / task id / 客户或部门 / 环境 / 业务结果；**按完成任务聚合成本而非按请求**
- 业界实证：**5% 的任务类型占 60%+ 花费**；少数工作流每次运行重试几十次
- 日报给工程、周报给财务——月度账单上的数字已经晚到无法行动

### 六大杠杆（按见效速度排序）

| 杠杆 | 典型效果 |
|---|---|
| Prompt caching | 稳定系统提示与参考文档，缓存读取约为标准输入价 10% |
| Batch/异步执行 | 非紧急工作低优先级队列，约 50% 折扣 |
| 模型路由 | 简单步骤小模型、难步骤前沿模型，混合成本降 40-90% |
| 上下文修剪 | 丢弃陈旧历史/摘要旧步骤/状态外置，长任务输入 token 减半+ |
| 步数与重试硬上限 | 硬停循环、去重相同失败工具调用——零质量损失除废 |
| 并发上限 | 每 task 并行 sub-agent 数封顶，防 fan-out 尖峰 |

### 限额与熔断（第 16-30 天）

- 预算三档：per-task / per-agent 日额 / per-department 月额，**50%/80%/100% 三档告警**（半额软警给响应时间，硬顶熔断）
- **circuit breaker：同一工具连续失败 3 次熔断本次运行**（防重试费用黑洞）
- 最大步数 10-25（客服/运营类）；**kill switch 必须可达 on-call**，不能只有建造者能按
- 非token成本也要记：向量库查询/搜索与浏览器 API/沙箱执行/长时状态存储/observability/人审队列

## §2 内存治理（Letta/MemGPT 谱系：agent 会存错误事实且永不过期）

### 三层结构

- **Core memory**：带标签块常驻上下文（human/persona/knowledge），agent 可自编辑，有尺寸上限
- **Recall memory**：完整交互历史可检索（消息+工具调用自动入库）
- **Archival memory**：显式写入的长期冷存储，按需检索不占窗口

### 治理纪律

- **关键事实 pin 到 core**（任何 agent 不得遗忘的信息放常驻块），不要指望 archival 检索能找到
- **块描述写明写入规则**："append, never overwrite" 可测量地减少信息丢失；每周改写的块与只增块分标签
- **每周审计记忆块**（前一个月必做）：你会发现错误条目、重复条目、该删未删的条目——错事实会跨每个未来会话持续为真（记忆污染）
- **每回合记忆操作限次**：防「写入→读回→觉得要改→再写」的循环
- **无自动过期**：没有显式清理例程，archival 无限增长，检索质量随陈旧条目竞争而衰减
- **修剪反而更好**：团队把 core memory 从 4000 token 修到 1200 后答案更好、账单更小（模型聚焦）——每个 core token 是每次调用的常驻税
- sleep-time compute：空闲期后台 agent 整理/合并/重组主 agent 记忆（延迟敏感交互与内存管理解耦）
- 记忆是用户可见状态：给用户查看「系统对自身的假设」的入口；监控陈旧假设与过度个性化

## §3 HITL 2.0 升级设计（把人类注意力留给真正需要的决策）

### 风险三档——tiering 写进工具规格本身，不是没人打开的 runbook

| 档 | 判据 | 门 |
|---|---|---|
| Tier 1 | 只读查询/幂等调用/草稿记录 | 永不 gate |
| Tier 2 | 有界价值（退款 < $100/单条记录更新） | 置信度跌破阈值才 gate |
| Tier 3 | 不可逆/高价值/动生产环境 | **永远人工签核，无论置信度多高** |

### 升级阶梯（不是一堵墙）

风险矩阵 → 置信过滤 → 异步卡片（Slack/Teams，approve/modify/reject）→ 超时 fallback（安全取消或转二级审批）。每级写同一份审计日志——**只记人工决定的审批记录无法告诉你阈值设得对不对**，自动放行也要记。

### 置信度不可靠（必须独立验证）

- RLHF 对齐模型系统性高估自信：自报 90% ≈ 实际 75% 准确率
- 三 agent 链各自报告 90% → 全链全对概率仅 ~42%
- 设计含义：编排系统须提供 agent 推理与置信的可视性（不只输出），让人基于证据校准信任；置信信号需要独立验证源，不能直接采信自报值

### 校准（锚定失败成本，不锚准确率）

- 升级率健康区间 **10-15%**（median 31% = 过度升级；升级交互成本是自动的 3-5 倍，财务动机导致 under-escalate）
- override 率双向信号：<5% = 该触发器太敏感（删掉或提阈值）；>20% = agent 在该类别需要更好指令而非更多升级
- **「从没人 override」是监管崩溃的红旗，不是 agent 完美的证据**（automation bias：审阅者见 "AI recommends: approve" 就点批准）
- approval fatigue 是结构性问题不是训练问题——结构性修复：单人队列 volume 硬限 + forced challenge（高风险批准必须陈述理由）+ blind disagreement test（定期注入已知错误建议测审阅者）+ 最小审阅时间硬执行 + 最高风险决策先给证据后给 AI 建议
- 复合触发器代替单条件（">$200 AND 新客户 AND 电子产品" 才升级）；同类升级批准 3 次 → 当日冷却
- 通知三层：Tier1 信息（日志批量看）/Tier2 建议（Slack 有空回）/Tier3 阻塞（停下等+手机推送）——全放 Tier3 会把人拴在手机上
- **自主性阶梯**：agent 在某级 3 个月 99% approval → 晋级减摩擦；信任是挣来的，挣来的信任要用更少摩擦回报
- 超时必须有默认动作（auto-proceed 或 auto-cancel），没有任何门可以无限挂起

## §1b 成本七杠杆与缓存分层栈(v4.5 增补)

> 来源:第 28 轮搜索(2026-11-24):agentfieldbook.org(七杠杆总表)、qwickai.ai
> (八步 playbook)、sukruyusufkaya(2026 降本指南,土语区)、zylos.ai(FinOps)、
> itnext.io(LLM 系统设计)

### 七杠杆总表(agentfieldbook)
| 杠杆 | 机制 | 收益 | 适用 |
|---|---|---|---|
| LLM Routing(RouteLLM) | 学习型路由打分,简单走便宜模型 | 最高降 85% 成本@GPT-4 级质量 | 高量混合难度流量 |
| Model Cascade(FrugalGPT) | 便宜模型先行,置信/验证信号决定升级 | 报告最高 98% 降本 | 预算受限+易查询长尾+有可靠性信号 |
| Mixture-of-Agents | 多层 ensemble 聚合 | 质量换成本 | 质量关键任务 |
| 推测解码 | 小 draft 模型提词,大模型一次并行验证 | 2-3× 提速零精度损失 | 固定大模型延迟敏感 |
| 语义缓存 | embedding 相似命中返回旧答案 | 命中零成本,ms 级 | 重复/近似查询(FAQ/支持/文档) |
| Prompt 缓存 | 长稳定前缀(系统提示/工具 schema)复用 | 前缀 token ~10% 计价 | 大固定上下文多轮 agent |
| 难度感知编排 | 先估难度再定工作流深度与模型 | 综合优化 | 混合负载 |

### 缓存三层栈(sukruyusufkaya;zylos)
1. **exact-match**(Redis,同请求直接回)
2. **semantic**(embedding 相似度阈值回旧答案)——GPTCache 实测 61-69% 命中率、97%+ 准确率
3. **provider prompt cache**(即使 miss 也降 token 成本)
三层叠加可降 50-90%;**31% 的 LLM 查询与历史查询语义相似**(zylos)——没有缓存
= 三分之一推理支出结构性浪费

### 关键风险与铁律
- **语义缓存新鲜度风险**:「close enough」对价格/库存/个性化数据是错的——
  **scope the cache to safe intents**(只缓存安全意图)
- **router 只有其 eval 验证它时才可靠**:每次改模型/阈值重跑 200-500 题黄金集;
  盲设路由 → 复杂请求进便宜模型出质量问题,churn 成本比省下的更高
- 「Opus is the best so always use Opus」= 租大锤钉钉子,是最大最贵的错误
- **工具 schema 是 prefix caching 最高价值目标**:30+ 工具 = 8000-15000 token
  每轮重算,不缓存=每轮白烧
- 感知延迟 = TTFT(time-to-first-token):人读的一切都 stream;并行 fan-out 独立工具调用
- **优化中位数请求是常见陷阱**:p95 尾部才烧 SLA 与 churn
- batch API 半价且与 prompt caching 叠加(90% off 重复输入 + 50% off batch)
- 先计量后优化:两周干净 traces(token/TTFT/ITL/成本,run ID 贯穿全链)胜过
  一整季度直觉优化;**没有成本估算与缓解策略的 LLM 系统设计在 2026 不完整**
