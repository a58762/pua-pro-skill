# 回放保真度与 Checkpoint 工程（v5.4 配套）

> causal-debugging.md 的"如何归因"配套本文的"如何做到可重放、以及重放能骗你"。
> 来源 2026 中/繁中一手工程源：YoTradeApi 确定性回放、jiyx checkpoint replay、
> CSDN 轨迹回放工程、前端进阶之旅 trace/replay/root cause 长文。

## 1. 回放不是"重新跑一遍"：四类非确定性来源与对策

核心洞见（YoTradeApi）：**回放不是"重新执行一遍逻辑"，而是"用真实历史数据重放
当时的输入输出"**——LLM 调用、工具调用都不应真的发网络请求，而是从轨迹读当时返回值
直接注入。

| 非确定性来源 | 具体表现 | 回放策略 |
|---|---|---|
| LLM 采样 | temperature>0 同一 prompt 输出不同 | 注入原始响应，不重新调用模型 |
| 外部工具 | API 返回随时间变（价格/天气/搜索） | 用捕获响应做 mock，不打真实请求 |
| 时间与随机数 | now()/UUID/随机重试间隔 | 冻结时钟，用捕获值替换 |
| 并发调度顺序 | 多工具并行完成顺序不固定 | 按捕获的实际完成顺序重放，不重新竞速 |

- **复现 ≠ 可复现**：同输入运行 20 次估失败频率（不是跑一次成功就宣称修好）；
  temperature 0 也不保证一致，指定 seed 也不保证完全复现（冻不住 provider serving
  stack + 网页/搜索/DB/DOM 持续变化）
- **两种回放层次**（CSDN）：① 查看历史执行（像看录像检查每步输入输出/耗时/错误）
  ② 重新执行（选历史 run 在新模型/Prompt/配置下再跑，比较两条 trace 差异）。
  升级模型时不要只问"新版成功了吗"，要看：调用了哪些工具？多走几步？哪步开始与旧版分叉？
- **逐步重放定位坏步**：固定 seed/temperature=0/mock 工具，逐步执行，第一个 bad 节点
  即返回 step.id（本地确定性重放，区分"模型问题还是工具/数据问题"）

## 2. Checkpoint Replay 适用矩阵：不是所有 agent 都要一上来就上 replay

来源 jiyx《Agent 任务别只存日志：Checkpoint Replay 才是生产排障的基石》：

| 场景 | Trace 够不够 | 是否需 checkpoint replay | 原因 |
|---|---|---|---|
| 纯问答无外部工具 | 多数够 | 可选 | 主要问题是回答质量 |
| RAG 问答有检索 | 不够 | 建议做 | 知识库会漂移，需保存检索快照 |
| 工单分类/客服分流 | 不够 | 建议做 | 需复现分类路径和策略版本 |
| 自动代码修改 | 不够 | 必须做 | 文件状态/工具调用/副作用复杂 |
| 自动运维/配置变更 | 远远不够 | 必须做 | 外部副作用高风险，必须可恢复 |
| 支付/退款/权限变更 | 远远不够 | 必须做 + 人工 gate | 不可逆动作，重放必须受控 |

**判据：只要 agent 会调用业务工具、尤其是写操作，就不要只停留在 trace。**

## 3. Checkpoint 六个坑

1. **只存自然语言摘要**——摘要适合人看不适合机器重放；checkpoint 必须存结构化字段，
   摘要只作附属
2. **不存版本**——没有 promptVersion / toolSchemaVersion / policyVersion，replay 差异
   基本不可解释
3. **把长期记忆当 checkpoint**——长期记忆会被更新/压缩/合并，不适合事故现场；
   checkpoint 要保留当时现场
4. **重放时真的执行写工具**——最危险；写工具必须 mock / dry-run / 幂等键确认状态
5. **没脱敏策略**——checkpoint 保存上下文和工具结果，必须采集层字段级脱敏+加密+
   访问控制，否则观测系统变成新数据风险点
6. **只给平台团队用**——replay 价值不只在基础设施；业务负责人/客服/测试/算法都应看
   "这次错误路径是什么"，只是权限视图不同

## 4. Span 模型与诊断特征

来源前端进阶之旅《用追踪与回放定位 Agent 错误》：

- **每个 span 存**：步骤耗时与载荷、组装后的确切 prompt、检索片段、`invoke_agent`
  标识 agent 运行、`execute_tool` 标识工具调用；OTel GenAI 约定（2026-10 仍标
  Development）、OpenInference 可描述 LLM/Agent/Tool/Retrieval/Memory span
- **难故障特征**：流程全部成功答案却错（退款状态编造/推理把 3 点读成 2 点/工具鉴权
  过期返回空 JSON/记忆检索过期政策/编排错误任务交错）；无检索依据的自信回答=幻觉；
  日历工具调用 15 次=循环；近似参数重复触发语义去重；跨线程信息泄漏=上下文隔离失败；
  静默截断查运行时裁剪；agent 互等需要心跳与超时；**错答置信度 0.97 仍需独立评分**
- **性能诊断**：不要只看结果要看时间花在哪——25 秒里 20 秒在搜索 API，换模型没意义；
  工具都快却多三轮模型调用，问题在策略/Prompt/上下文。流水线变慢 3 倍→检查 fan-out
  是否意外变串行、附件 worker 自身耗时、管理者是否正确路由、有附件无处理记录应告警
- **保存策略**：全量轨迹先留 14 天，高风险与投诉运行长期保存

## 5. 落地路线（别一口吃成平台）

jiyx 三阶段：① 第一周把关键节点状态存下来（每 run 有 runId、每 step 有 checkpoint，
先覆盖用户输入 hash）；② 补版本字段与脱敏；③ 再上 replay runner 与归因闭环。
**哪怕 replay runner 晚一点做，先把 checkpoint 数据结构定下来。**

与 simulation-gating.md 的分工：simulation-gating 讲"上线前数字孪生门禁"，
本文讲"上线后从真实失败回放→归因→回归资产"；两者共享"副作用隔离/评测债务复利/
逐例 diff 不看聚合"三条纪律。

## 落地检查表

- [ ] 回放用注入原始响应/mock 工具/冻结时钟/按捕获顺序，而非真发请求？
- [ ] 用 20 次运行估失败频率，不拿单次 success 当修好？
- [ ] 有"查看历史"与"重新执行"两种回放，升级时看分叉点而非只看 success？
- [ ] checkpoint 存结构化字段 + promptVersion/toolSchemaVersion/policyVersion？
- [ ] 写工具重放 mock/dry-run/幂等键，字段级脱敏加密？
- [ ] span 存组装后确切 prompt + 检索片段 + agent/tool 标识，OTel GenAI 规范？
- [ ] 全量轨迹 14 天 + 高风险投诉长期保存？
- [ ] 先定 checkpoint 数据结构再上 replay runner？

## §2 回放验证的细粒度维度:工具序/调用次数/schema + 首个分歧点(2026-12-11,一手 README 互证)

PUA 既有 replay 纪律主要验"结果是否一致 + 首个 bad 节点"(见上表与 §一 #83)。本轮两个一手源
补上更细的三类可机检维度,把"回放"从"结果比对"升级为"行为轨迹结构比对":

**RunLedger(runledger/Runledger)**——pytest 式 agent CI,回放录制好的工具调用,
在 CI 里对三类回归直接 fail PR:
- **tool-order 回归**:工具调用顺序变了就失败(不只是最终答案对不对);
- **tool-call-count 回归**:调用次数变了就失败(如一次退款变两次——结果都报 success 但账本错);
- **schema 回归**:工具调用结构变了就失败。
- **incident compare 门**:把原始失败与候选修复在同输入下对比,按业务规则 gate;
  两版都报 success 但账本一个记两次退款、一个记一次 → gate 抓出"表面成功、实质错误"。
- recorded tools 回放时**无需 API key**——录制与回放分离,离线可复现。

**agent-replay-harness(jhonydasilva/agent-replay-harness)**——同 prompt 不同次会产生不同工具调用,
录制的 trace 本身不是确定性复现。它做:
- **`decisions_identical` 布尔判定**:严格回放后决策序列逐点一致才算复现;
- **首个分歧点定位**:注入 retry/fallback/fail-fast 三种故障,打印每种的"第一个分歧决策";
- **诚实边界**:"a recorded trace alone is not an executable, deterministic reproduction"——
  录制 ≠ 可复现,必须严格回放 + 注入才能暴露恢复策略差异;demo 结果标注"expected behavior,
  not a live service"(不把示例当实测)。

**Decision**:回放门从"结果一致"扩到"工具序 + 调用次数 + schema + 决策序列逐点一致",
并报首个分歧点;抓"两版都 success 但副作用不同"(账本/次数)这类静默错误。录制≠复现,
必须严格回放 + 故障注入。证据级别 G2(一手 README,PUA 未实装),只吸收判据维度不照搬实现。
