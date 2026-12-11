# 持久执行、渐进式发布与事件溯源回放(v4.4)

> 来源:Temporal 官方文档与生产案例(OpenAI/Netflix/NVIDIA/Salesforce/Twilio,
> 9 年生产,Uber Cadence/AWS SWF 血统)+ OpenAI《A practical guide to building
> agents》官方指南 + Google ADK 安全文档 + 渐进式发布社区(niteagent/wecloud/
> tianpan/Agent-Interview-100)+ 事件溯源 agent 实践(aistackinsights/zylos/
> labarna/evomap/Martin Fowler)。累计第 23-26 轮多语种搜索证据。

## §1 持久执行与补偿事务(Temporal 生产范式)

### 核心模型:代码照常写,失败平台管

- Workflow 全状态每步持久化;Worker 崩溃 → 另一 Worker **重放 Event History**
  从断行恢复,本地变量与进度完好——"没有丢失的进度,没有孤儿进程,没有手工恢复"
- 失败处理从应用代码移入平台:重试策略/退避/心跳全部配置化,业务代码只写业务逻辑

### Temporal 替代清单(每行都是一类我们要手写的胶水)

| 问题 | 无平台时 | 平台做法 |
|---|---|---|
| 一步失败 | 每个调用点手写重试+退避 | Retry Policy 平台强制 |
| 进程崩溃在序列中间 | 状态表/checkpoint 列/恢复任务 | Event History + Replay |
| 一步要等几天 | 调度器/轮询任务/超时清扫 | Workflow 代码里的持久 Timer |
| 需要人工 | 回调端点+关联表 | Signals/Updates/Queries |
| 事务半完成 | 手写补偿与清理 | **Saga = 普通 try...catch** |
| 后台任务 | broker/worker/死信队列/看板 | Standalone Activities |

### Saga 要义

- 补偿事务作为**普通控制流**(try...catch 包住序列,catch 里倒着执行补偿),
  不是预先设计的独立协调系统;失败一步 → 前序操作用补偿事务回退
- 调试意外失败模式在无中心协调时极险恶;有事件史后从证据开始而非重建

### 长运行 Workflow 的部署难题(Worker Versioning)

- Workflow 活得比启动它的代码久:钉住版本,运行中的执行完成于旧代码,
  新执行走新版本——渐进放量、生产流量前验证、即时回滚
- Task Queue Priority & Fairness 防吵闹邻居(一个租户的批量导入饿死所有人);
  Workflow Pause 事故期间暂停特定执行不丢状态

## §2 渐进式发布(agents 与 prompt 的安全上线)

### 六步参考流水线(niteagent 2026)

1. **CI eval 门控**:离线评估不过不产生部署产物
2. **不可变版本化**:登记产物,promotion alias 仍指旧稳定版
3. **Router 分流**:个位数百分比流量给候选
4. **Shadow/在线评分**:challenger 与 champion 在真实流量上对比
5. **门控分级扩量**:指标健康才 25% → 50% → 100%
6. **Promote/Rollback = 重指 alias**,不是重新部署

### 关键认知

- **部署单元是复合束**(prompt+模型+工具+图配置+护栏),必须整体版本化——
  trace 记录完整版本束(prompt 版本 ID/模型端点/工具集 hash)才能诊断"坏版本做了什么"
- **回滚 = 切引用**:秒级生效无 pipeline;客户端缓存会让旧版本多活一会儿——
  缓存破坏第一天就要建
- 快速回滚四前提:旧变体热备可用(不是冷备)/flag 传播无缓存延迟/依赖服务
  版本与 flag 对齐/runbook 写明翻哪些旗标按什么顺序(多组件变更要协同回滚)
- **回滚分级**:硬停事件(不安全动作/政策违规)立即回滚;低严重度趋势退化要
  足够样本+评估窗口——太快回滚会因正常波动误杀真正更好的版本
- **自动回滚规则预先定义**,如:policy 违规率 >0.5% 持续 10min OR 幻觉退化
  >10% 持续 30min → 渐进回滚 75%→50%→25%→0%(避免 flapping)+ 开事故单
- 人工审批太慢,抓不住质量退化在影响大量用户之前的窗口

### 静默退化(最阴险的失败模式)

- HTTP 200 全绿、延迟正常、答案错了——APM 只告诉你完成没完成,不告诉你对不对
- 三件套防线:①持续 LLM-as-judge 采样生产流量(离线评测集是建库时的分布,
  生产流量会漂移);②分类别质量指标(整体好不代表长尾/复杂查询类没退化);
  ③**趋势告警**:低于阈值 2% 不危险,连续三周每周降 2% 很危险
- cohort 一致性:会话中途不能换变体(sticky assignment)——**变体在任务创建时
  钉住,不是每步重新解析 flag**,否则多步 agent 工作流中途换行为

### 权限与护栏(OpenAI 官方 + Google ADK + OWASP)

- 工具风险评级矩阵:只读 vs 写/可逆性/所需权限/财务影响 → 低中高;
  高风险(退款/取消订单/支付)人工审批,写可逆(草稿/CRM 记录)自动+日志+限额
- **complete mediation:权限由目标系统执行而非模型决定**——只读权限下
  模型怎么"决定"都写不进去;agent 不得自授权提权;用户可检查与撤销授权
- 乐观执行:主 agent 并行生成,护栏并发运行,违规抛异常——护栏是一等概念
- API key 不进 agent 环境(外部代理注入,agent 发调用但永不接触凭据)
- 人工干预两触发器:超失败阈值(重试上限)与高风险动作——高风险动作在
  可信度建立前一律人工盯

## §3 事件溯源与回放验证(agent 工程缺失的纪律)

### Tracing vs Durable Execution vs Event Sourcing(三者分工)

- Tracing 是观察记录:事后解释发生了什么
- Durable Execution 是控制机制:决定什么可以恢复/重试/跳过/重放
- Event Sourcing 是桥:每次状态变更 = append-only 事件,重建整个 run
- **可变日志的审计链弱**:能被静默改/截断/轮换;append-only + 序列完整性
  = 争议场景下站得住的证据;错误也被记录,纠正作为后续事件,从不静默改写

### 回放的三个生产用法

1. **副作用隔离回放**:replay 时抑制外部 API 调用/通知——生产环境安全回放
   不重复副作用;回放需区分:记录的模型输出 vs 新调用/计划 vs 已提交/
   审批提示 vs 审批决定/重试 vs 首次执行
2. **生产事件流回放测试**:捕获真实事件流对新版本回放,对比决策与输出——
   regression 立即可见;catch 传统测试复刻不了的生产多样性
3. **选择性回放答 what-if**:改参数/逻辑重放——事件存储变成改进实验室;
   snapshot 辅助跳到近期状态再处理尾部事件,小时级变分钟级

### 经验复用门(promotion gate,evomap 核心)

> "Reuse without replay is risky"——系统可能记住了捷径,却没记住捷径成立的条件。

成功 run 固化为可复用 capsule/技能/条目前,门检查:任务真的解决了吗/工具输出
验证了吗/artifact 过测试了吗/敏感数据排除了吗/**经验够窄可安全复用吗**。

### CI for Agent Changes(行业缺失的纪律)

- 改 prompt/工具描述/模型版本 = 像跑单元测试一样跑回放:
  replay 历史数据集 → score(质量/成本/延迟/政策)→ gate(质量下限/成本增量上限/
  政策退化=0)——变更只有在约束内击败基线才可发布
- Replay delta 指标:新旧 prompt/模型在相同历史输入上的质量差——低于阈值阻止部署
- Hard truth:"大多数团队对按钮颜色的测试多于对自主工具调用行为的测试——
  反过来。"(aistackinsights)
- 保留策略按任务类别分级(关键监管流程留全量,低风险实验留哈希+摘要),不一刀切

### 对本体系的映射

- 反射门的 Evaluator ≈ 回放的第一性原理:行为级校验 > 文件级校验
- champion-challenger(v4.1)补上回放维度: challenger 在历史案例上的行为对比
  = 回放验证的最小实现
- battle-proven.md 案例入库 = promotion gate 的落地(内化模式 #21)
- 脚本/工作流升级的 commit 快照 = 不可变版本化;git tag/SHA = alias 切换点
