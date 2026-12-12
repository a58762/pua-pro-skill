# 上下文工程与断点恢复(context-memory)

> SKILL.md §六 的操作级展开。来源:Anthropic「Effective context engineering
> for AI agents」+「Effective harnesses for long-running agents」官方工程博客
> + 2026 长程 agent 实践复盘。

## §1 上下文工程三支柱

### 注意力预算认知

- transformer 注意力是 n² 两两关系,预算有限;context rot:token 越多召回越差
- Claude Code 升级 Claude 5 时**删掉 80%+ 系统提示,评测无损失**(2026-07 官方实证)
  ——旧模型防坏行为的指令,在新模型变成冲突信号与 token 浪费(unhobbling)
- 系统提示 sweet spot:150-300 词(指导值非硬限)
- 失败时审计:dump 上下文数 load-bearing token 占比(业界实测常 <15%,
  其余是过期工具输出/冗余检索/已内化规则)——差额就是该清的废料

### 长程三技术(按任务形状选,不 competing religions)

| 技术 | 适用形状 | 要点 |
|---|---|---|
| Compaction | 长对话流(来回密集) | 压缩保:架构决策/未解决 bug/实现状态;弃:原始工具输出(最安全轻量的形式 = tool result clearing) |
| 结构化笔记 | 里程碑迭代(迁移/冲刺) | NOTES.md/进度文件常驻上下文外;每次 compaction 后先回读;可人工检查(读笔记优于读 200K trace) |
| Sub-agent | 并行探索(研究/搜索) | 子代理干净窗口各自探索(数万 token),返回 1-2k 蒸馏摘要;隔离上下文污染 + 关注点分离 |

成熟系统三者并用:窗口满则压缩、里程碑即笔记、开放搜索派 sub-agent。

### just-in-time 检索

- 常驻轻量标识符(文件路径/查询语句/链接),运行时再加载底层数据
- 混合策略:少量预载(CLAUDE.md 式 brief)+ 探索式发现
  (文件大小/命名/时间戳作为相关性代理,零 token)

### 指令删减五问(写 SKILL/AGENTS/prompt 时)

1. 改变 agent 行为吗? 2. 属于这里吗? 3. 与其他来源重复吗?
4. 环境能便宜查到吗? 5. 每个任务都需要吗?——答"否"即删。
单一真相源:每条规则一个权威出处,复制 = 漂移 + 意外加权。

## §2 断点恢复双模式 harness

来源:Anthropic「Effective harnesses for long-running agents」。
问题:每新会话从零开始,compaction 不总能清晰传递状态——"轮班工程师没有交接文档"。

### 两大原生失败模式

1. **one-shot 野心**:一次想做太多 → 中途断窗 → 下个会话面对半成品+无文档,
   浪费大量 token 重新让 app 能跑
2. **premature done**:后继会话环顾四周,看到已有进度,宣布"工作完成"
   ——即使功能只做了一半

### 双模式设计

- **Initializer agent(首发会话)**:
  - 建环境:init 脚本 + progress 文件(做了什么的日志)+ 初始 commit
  - **写全量特性需求清单并全部标 failing**——后继 agent 有明确的全功能轮廓,
    这是防 premature done 的关键(官方案例:claude.ai clone 展开出 200+ 特性)
- **Coding agent(后续每会话)**:
  - 每会话做增量进展,结束留"干净状态"(可合入 main:无大 bug、整洁、有文档)
  - 先读 progress 文件 + git 历史快速恢复状态,再动手
  - 结构化更新留给下一班

### 本技能落地映射

| Anthropic 概念 | 本技能实现 |
|---|---|
| progress 文件 | `~/.pua/builder-journal.md`(compaction 前 dump) |
| 基线/特性清单 | `~/.pua/evolution.md`(基线+内化模式+反模式记录) |
| 干净状态收尾 | SKILL.md §十 完成标准(可观察判据) |
| premature done 防线 | 内化模式 #11(清单全标未完成→逐项过门) |
| 轮班交接 | 会话启动检查 §一(回读基线+journal) |

### builder-journal dump 字段(compaction 前必写)

`pressure_level, failure_count, active_task, tried_approaches,
excluded_possibilities, next_hypothesis, key_context, failed_channels,
done_checklist_state(完成清单各项当前状态)`

## §3 Multi-agent 委派规范(当派 sub-agent 时)

来源:Anthropic「How we built our multi-agent research system」。

- **显式委派四要素**,缺一会产生重复工作或覆盖缺口:
  目标(客观)/ 输出格式 / 工具指导 / 任务边界
- **努力量与任务复杂度成比例**:简单事实 1 agent 3-10 次工具调用;
  复杂研究 10+ subagent 分工
- **先宽后窄**:短宽查询探明地形,再聚焦钻取(模仿专家人类研究模式)
- **两级并行**:3-5 个 subagent 同时派发 + 每 subagent 3+ 工具并行
  (官方实测砍 90% 研究时间)
- **token 经济学**:agent ≈ 4× 聊天 token,multi-agent ≈ 15×——
  只对高价值且可并行的任务启用;强依赖共享上下文的任务(多数编码)不适用
- **工具描述即接口**:工具描述重写 agent 实测降 40% 完成时间;
  工具工程 > prompt 工程(ACI 优先)
- **评测起步**:20 条真实查询就够起步(早期改动效应大,30%→80% 一眼可见),
  LLM-as-judge 五维 rubric(事实准确/引用准确/完整/来源质量/工具效率)+
  人工评测抓 edge case(agent 偏好 SEO 内容农场 over 权威源)

## §4 CARE 权衡透镜(设计生产 agent 系统时)

来源:datics.ai。自主性推高时其余三者**同时**变难:

- **Consistency**:状态可信吗?能防矛盾/重复动作吗?
- **Autonomy**:实际给了多少推理/委派/执行自由?
- **Reliability**:组件失败时还能产出可预测业务结果吗?
- **Explainability**:能重建上下文/推理/工具/策略/审批/状态变更吗?

自主级别必须是深思熟虑的架构决策,不是实现副产品。
控制边界:**模型可以请求动作,永远不该由模型授权动作**——
概率层(推理)与确定性层(身份/策略/审批/幂等/审计)分离。

## 分层记忆索引与 token 成本可见(源自 claude-mem,2026-10 Trending 周榜,方法论蒸馏)
跨会话记忆的工程形态:第二 agent 旁听记笔记 → 新会话以 compact index 开场 → 按需拉详情(lazy load) → **header 显示每层 token 成本**。对口 PUA 断点恢复 + #54 注意力预算:增量=把"恢复文件"升级为"分层索引+按需展开+成本可见",让"这条记忆值不值得进上下文"可量化。成立条件:有旁听 agent 与索引结构;单文件恢复退化为全量注入,需显式标注未分层。

## SRE→Agent 可操作映射与 Rule of Three(源自 choutos/agent-reliability-engineering,2026 一手 README)
PUA #76-80 已有服务化 SLO 三维,这里补两个操作钩子:
- **Rule of Three(toil→skill)**:第一次 solve、第二次 recognize pattern、第三次 codify as skill——把"什么时候该把经验固化成技能"从主观判断变成可数阈值(3 次复现才晋升,#21 复用门的计数量化)。
- **每 agent 只选 2-3 个 SLI**:成功/autonomy/efficiency/first-attempt/time 五项不必全用,按角色选 2-3 项即可;"在线但无用"用 first-attempt-resolution 发现(#78 SLO 三维的落地裁剪)。
- **runbook→SKILL.md**:SRE runbook 的直接等价物就是自包含 skill 文件;postmortem→memory consolidation;change management→git 追踪 + eval 分数打 tag。
- **chaos for agents**:注入 model outage / 歧义输入 / context overflow / 矛盾指令四类压力(#81 四层诊断的故障注入清单)。
成立条件:多 agent/服务化场景;单 agent 任务只用 Rule of Three 一条即可。
