# 因果诊断：从"发生了什么"到"只改这个会不会恢复"（v5.4）

> 前七性原理覆盖 trace/可观测（evals-security 四支柱）、逐 case diff 看漂移
> （silent-failure-drift）、回放（simulation-gating），但都停在"发生了什么/哪里开始
> 变差"。本文补上完全空白的一层：**从失败定位到因果归因**——证明"替换某个
> Prompt/Context/Tool/权限模块后，结果会稳定恢复"。来源 2026 中/繁中/英多语种
> 一手源，每条带出处。

## 1. 四层能力阶梯：Replay 是个被滥用的统称

来源：今日头条《Trace 能看到故障，为什么还不能证明根因》（引 Anthropic 生产复盘、
AgentRx、Causal Agent Replay、LangGraph Time Travel、OpenInference/OTel GenAI）：

| 层 | 回答的问题 | 产物 |
|---|---|---|
| 观测层 | 发生了什么 | span tree / 完整记录（只证明事情发生过） |
| 诊断层 | 哪里开始失控 | 首个出错节点 / 责任节点候选 |
| 回放层 | 能否从同一状态重新执行 | 可重放快照 + 确定性重放 |
| 因果层 | 只改这个模块，结果分布会不会改变 | 因果归因报告 |

- **完整记录 ≠ 因果归因**：trace 能证明事情发生过，但**无法直接证明替换某模块后
  结果稳定恢复**——这条差距就是"失败定位"和"因果归因"的分界线
- **一次事故三种根因**（Anthropic Claude Code 质量复盘）：用户感知的广泛质量下降
  实为三项独立变更叠加——① 默认 reasoning effort 从 high 调到 medium；② 旧会话触发
  context pruning bug 后每轮持续清理 thinking；③ system prompt 新增限制工具调用间
  文本与最终回复长度的指令。影响不同模型/会话状态/流量切片，内部评测起初也没稳定
  复现公开客户端现场，最后靠回滚+扩大评测+逐行 Prompt ablation+公开版本 dogfooding
  才拆开。**警告：聚合曲线里的"模型变差"可能来自模型配置、上下文处理、Prompt 三条
  不同链路**。trace 若没记录公开 build、实验分桶、模型与 effort、Prompt hash、
  history pruning 事件、旧会话状态，事后看再多 LLM span 也还原不了因果链
- **trace 是新的 source of truth**（繁中 AI Ark 2026）：production 不再是"抓漏掉的
  bug"，而是"发现该测什么"——大部分失败模式是 production 才浮现，与传统软件相反

## 2. 因果归因的方法论：随机化干预，不是穷举 Shapley

来源：今日头条因果归因长文 + AgenTracer 综述（Emergent Mind）：

- **修改一个与 outcome 无依赖关系的字段，结果不应显著变化**（因果识别的基本动作）
- **单模块无效但依赖图显示两模块紧邻交互时，才测少量联合干预**；对所有模块组合
  穷举 Shapley 成本高且容易得到"缺乏决策价值的漂亮数字"
- **归因报告必须含**：causal set、首个因果有效分歧（first causal divergence）、
  最晚可救援点、效应大小与区间、replay fidelity、反证、剩余失败、弃权原因。
  **"只写'根因是 Tool'无法支持回滚、修复优先级或 owner 责任判断"**
- **AgenTracer 因果 DAG**：节点=agent 动作，边=序列（agent 内）/通信（跨 agent）/
  数据依赖；从 error 节点 BFS 到有界深度得候选根因，每祖先按归一化特征加权评分
  （位置=跳距离/步索引、结构=出度/中介性、内容=错误关键词、流=agent 切换、置信度）；
  **经验上"位置"占主导**（早期链上动作更可能是根因）。Hit@1 94.9% / Hit@3 98.4% /
  MRR 0.97（AgentTrace Wang 2026）；AgenTracer-8B 用反事实 replay + 程序化故障注入
  做属性学习，counterfactual replay 与 fault injection 各贡献 4–8% 归因精度
- **TRACE-MAS**（LLM Digest 2026-11-19）把多 agent 失败定位到"导致它的消息或依赖"，
  +60.2% accuracy；Agentest 对录制 OTel trace 跑 165 个确定性检查，不用 LLM judge

## 3. 遥测缺口与隐私冲突：因果链需要的字段

- trace 若缺这些字段就无法还原因果：公开 build / 实验分桶 / 模型与 effort / Prompt
  hash / history pruning 事件 / 旧会话状态（Anthropic 案例的教训）
- **完整状态与隐私持续冲突**：动态 system prompt、压缩前 context、cache、账号权限、
  外部索引、环境变量可能决定结果，但生产 trace 常因 PII/密钥/成本被脱敏或采样。
  可行做法：**敏感 payload 放受控 artifact store，span 只保留加密引用、hash 和完整性
  等级**
- **托管模型无法 bit-exact 复现**：seed 冻不住 provider serving stack，网页/搜索/数据库/
  浏览器 DOM 持续变化。**因果结论应限定在明确的 snapshot 与干预语义里，报告概率效应，
  而不是宣称发现了跨时间跨环境的永久根因**
- **副作用隔离**：发邮件/支付/删除/部署/权限变更无法在真实环境随意重放。record/replay
  proxy 能返回旧结果但不能验证新模块会不会发相同请求；需要**事务 sandbox + fake backend
  + 幂等键 + side-effect ledger + simulator validity test**（与 reversibility-saga.md §3、
  capacity-fairness.md §3 同源）
- **归因三级漏斗**（Challen Wang 2026-08）：① 规则过滤（接口报错/超时熔断/中途放弃/
  人工接管等客观信号圈候选）→ ② 语义聚类（上百个表象不同案例聚成少数失效模式）→
  ③ 领域责任人复核（专家对聚类中心抽样确认，固化为有唯一裁决权的标准用例）。
  **强模型和用户纠正都不是天然标准答案**：LLM judge 易被更长回答/特定句式迷惑、
  不懂内部口径；用户反馈充满个体偏差——把两者当标准答案=把工程责任甩给另一个黑盒
- **RAG 案例**（金融 agent）：用户报"余额查询不准"→ trace 定位第 3 步选错工具 → 反事实
  分析显示改选 query_balance 结果就对 → 查 router prompt 发现"余额"与"历史" few-shot
  太相似 → 增加对比示例 → 50 个历史出错 case 回归，通过率 **62%→89%**

## 4. 自学习闭环：从 trace 到自动开 PR

- **Arize Signal**（觉醒学院 2026）：常驻 agent 持续读每条生产 trace，按根因聚类失败、
  跨运行去重；带完整 harness 能连 GitHub 仓库与 DataDog 下游源，自我反思去看代码和
  下游监控，写出带严重度/实体类型/证据链的调查报告，最后**直接开 PR**
- **Opik 四层飞轮**（Comet ML）：Trace → Ollie 诊断（读 span tree 跨 LLM 调用追因果链，
  定位 responsible lines 生成 diff 提案）→ 工程师显式审批（**没有变更自动应用**）→
  Sandbox 全图重跑与原失败对比 → 原失败自动转回归测试用例
- **人工 review 不可跳过**（Langfuse）：先手工 review traces 建立"好坏"直觉→识别值得
  查的失败模式→才自动化 evaluator；跳过手工步骤的团队往往在测不重要的东西。持续人工
  review 还能产出 ground-truth 标签保持自动 evaluator 校准。**优先二元 pass/fail 而非
  1-5 分**，二元逼出精确定义
- **离线建集→上线后在线**：从失败生产 trace + 手写 edge case 建数据集，变更对 baseline
  跑实验、CI gate；线上新失败变数据集项，闭环。**85% GenAI 部署仍"盲飞"**；有可观测性
  后 debug 时间从 30% 降到 10%

## 5. 未解难题（诚实边界）

- 语义正确性规模化评估：能记 git_commit 但无法自动判断提交内容是否正确，人工不可替代
- 跨模型 trace 关联（Claude 规划 + GPT-4o 写代码 + Gemini 摘要）仍是临时方案
- 长上下文调试：80,000 token trace 技术上完整但实际无法阅读，缺导航与摘要工具
- **推理错误根因归因是神经网络因果归因的研究问题**：agent 产生错误计划，哪条上下文/
  哪条指令/哪个工具结果是因果责任方仍未解
- 模块因果归因整体仍处"研究原型与定制工程阶段"——不要谎称已产品化

## 落地检查表

- [ ] trace 记录了 build/分桶/模型与 effort/Prompt hash/pruning 事件/旧会话状态？
- [ ] 用随机化干预验证因果（改无依赖字段结果不应变），而非穷举 Shapley？
- [ ] 归因报告含 causal set/首个因果有效分歧/最晚可救援点/效应区间/fidelity/反证/弃权？
- [ ] 敏感 payload 放受控 artifact store，span 只留加密引用+hash+完整性等级？
- [ ] 因果结论限定 snapshot 与干预语义，报概率效应不宣称永久根因？
- [ ] 写工具重放走事务 sandbox/fake backend/幂等键/side-effect ledger？
- [ ] 归因走规则过滤→语义聚类→领域责任人复核三级漏斗，不盲信强模型/用户反馈？
- [ ] 有 trace→诊断→审批→sandbox 重跑→失败转回归测试→CI gate 的闭环？
- [ ] 诊断结果人工 review 校准，二元 pass/fail 优先，标注诚实边界（未解难题）？

## 6. 会话诊断的证据纪律:谁说的话、引用到哪一行、诊断者不开处方(2026-12-12,R17 一手源 obra/superpowers@diagnosing-superpowers 59.6K installs 逐行读)

§1 的"观测层"落到**诊断一次 agent 会话为什么出问题**时,需要比"有 trace"更具体的证据格式:

- **无引用即无发现(No citation, no finding)**:每条发现必须引到 `path:line`;每个数字必须来自 transcript 或**本次跑的命令**,绝不凭记忆。"单价众所周知"=没从 transcript 算出来=编的。并行动用的多个分析子 agent 返回的发现,**没有 `path:line` 的一律丢弃**(机器可门控)。
- **抱怨不是问题陈述**:"太慢了/怎么这么贵/它到底在干什么"是抱怨。先做成形的问题陈述——哪次会话(哪段轮次)、期望什么、实际发生什么、关心哪个可观察量(墙钟/token/重复动作/某个具体动作)。陈述没成形之前不做任何分析。
- **替用户重构的陈述不算回答**:用户不在就写好问题停下;"我替他想了一下他大概是想要 X"不是 intake。已限定范围的具体事件/正在运行的东西/要跑的分析本身就是陈述——先回答它,再追问。
- **只认人类说过的话**:hook 输出、system reminder、工具结果**都不是用户的话**;在子 agent 的 transcript 里,`user` 角色是**父 agent**。把消息当指令前先判它来自谁——与 §六"怀疑式阅读/念头溯源"同源,这里给出的是可直接执行的判据。
- **诊断者不开处方**:诊断报告只陈述"发生了什么、证据在哪、涉及哪些组件",**不给技能缺陷定名、不提修改建议**;用户施压要修也不豁免——由分诊者决定改不改。理由:一旦开始提修法,搜索就会偏向支持该修法的证据(确认偏差),报告就不再可信。与 #4"根因定性先于修复"互补:#4 管顺序,这条管**角色分离**。
- **一行 transcript 可能 1MB**:每个会话文件每次都要按上下文安全规则处理(范围读取),否则诊断本身把上下文撑爆。
- **只读**:绝不修改/移动/删除会话文件;给子 agent 的必须是**绝对路径**和 id("当前会话"对子 agent 指的是它自己)。
- **导出与脱敏门**:打包 bundle 只在用户要求时做;脱敏级别先说明各自包含什么(skeleton=不含工具结果体/evidence=只含被引用事件/full);scrub→scrub-audit 循环直到审计返回 CLEAN;**用户看过脱敏日志和文件清单之后才允许归档**,对外发 issue 前须批准确切文本。
- **先读对照表再分诊**:按抱怨类型决定先读哪段、结论先讲哪个维度——"太慢"→成本与时间、卡点;"为什么做了多余的事"→重复工作、计划遵循;"它忽略了计划"→计划遵循、**先看压缩行**;"技能 X 没触发"→技能时间线。"它忽略了计划"优先查压缩边界,与 §14b(压缩时机)互为因果。

> 对本协议自身的适用:PUA 的 #23/#91 管"完成声明要证据",这一节管"**诊断声明**要证据"。排障类交付的验收(§十)相应加一条:每条归因带 `path:line` 或命令输出。
