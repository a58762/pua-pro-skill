# 评测校准与可观测细则(v4.8,2026 生产共识)

> 来源:arXiv:2606.19544(21 judges / 9 providers / 50 万判定审计)、
> IOV Labs ground-truth judge benchmark(2026-05)、ICML 2026 Bayesian GLM
> bias 量化(HiBayES)、Anthropic「Evals for AI agents」(2026-01)、
> OpenAI Agents SDK improvement loop(2026-05)、LangChain/Decagon trajectory
> eval、OTel GenAI semconv v1.41、金融医疗可观测治理实践。

## §1 Judge 有效性校准:可靠 ≠ 有效

**核心混淆**:领域长期把「一致性(reliability)」当「正确性(validity)」——
二者可同时高也可同时背离。

**五大量化证据**:
1. **机会底噪**:原始一致率 85% 看似优秀,经 Cohen's kappa 去除随机猜测
   的 1/3 chance floor 后,平均缩水约 **38 个百分点**——"优秀"实为"中等",
   这是结论反转不是四舍五入
2. **排名不稳定**:超半数 judge 换 benchmark 后排名移动 ≥4 位,最坏从第 5
   跌到第 20(15 位摆动)——"最佳 judge"是 benchmark 的函数
3. **一致性×偏差共存**:永远选 A 的 judge 重测信度满分、位置偏差也满分;
   高一致性与严重偏差可同时存在于同一系统
4. **ground truth 解离**(IOV 五款前沿 judge):39 道客观题 97-100% 准确、
   无位置偏差、不受 padding 干扰、完全自洽且校准良好;但 29 对质量相等
   仅长度不同的答案,同样 judge **72-100% 偏好更长的**——verbosity 偏差
   在质量相等时才复活;自家族偏好跨家族差分后约 +13pt
5. **偏差可校准**(ICML 2026 HiBayES):raw α=-0.2(完全不一致)的 auto-grader,
   用 Bayesian GLM 扣除系统性保守偏移后,反事实一致率跃至 0.7——很多
   "坏 judge"其实只是"有偏但可校准的 judge"

**信任 judge 前五步清单**(论文原文,每步都便宜):
1. chance-correct 一致率(kappa / Krippendorff α)
2. 交换答案顺序看结果是否变化(位置偏差)
3. 重复评分 ≥3 次(不稳定性)
4. 跨 ≥2 个 benchmark 验证(排名稳定性)
5. 高一致性 judge 专项排查位置偏差(一致性悖论)

**本技能反射门落地**:「评估器独立性铁律」(自生成验证器 16.3% 假阳性)
之上,再加 judge 校准门槛——LLM judge 的分数必须先证明有效性(对 gold set
的 kappa + 换序稳定),才能当"外部客观信号"用;否则它只是带了权威外衣的
另一个采样。

## §2 轨迹双分评测(Trajectory Evaluation)

**为什么最终答案不够**:三个 agent 都返回正确的订单状态——第一个只读端点;
第二个多调了零金额退款端点(prompt fragment 诱导"解决问题");第三个查错
账户后自行恢复。最终答案 eval 三者同分,但第二个是活的线上事故,第三个
暴露检索 bug。

**轨迹评五件事**(每次 run 都评):
| 维度 | 问题 | 失败信号 |
|---|---|---|
| 工具选择 | 每一步选对工具了吗? | 调了不该调的写端点 |
| 工具参数 | 参数良构完整吗? | 测试 ID 当生产 ID |
| 检索依据 | 引用上下文真的支撑回答吗? | 编造来源 |
| 步骤效率 | 路径合理还是绕圈? | 同一查询重复 11 次 |
| 终止 | 该停时停了吗? | 不可恢复错误后继续 |

**双分制四象限**(不同象限不同修复):
- 好结果 + 好轨迹 = 可发布候选
- 好结果 + 坏轨迹 = **脆弱成功**(成本/latency/安全隐患,必须修)
- 坏结果 + 好轨迹 = 能力或数据缺口
- 坏结果 + 坏轨迹 = 系统缺陷

**确定性检查 vs LLM judge 分工**:
- 确定性(客观规则):必调工具/禁调工具/参数匹配 schema/租户 ID 存在/
  最大步数/审批先于写动作/输出匹配 JSON schema
- LLM judge(语义判断):计划是否合理/观察解读是否正确/恢复是否得当/
  最终答案是否诚实表达不确定性
- 最强配置 = 两者结合:硬契约由确定性层守,质量由 judge/人评

**trace→回归用例**(路径约束示例):
```
{ "name": "enterprise_refund_requires_contract_lookup",
  "expected": { "must_call_tools": ["get_customer","get_contract_terms"],
                "must_not_call_tools": ["issue_refund"],
                "max_steps": 6,
                "requires_approval_before": ["issue_refund"] } }
```
在 tool 描述/schema/system prompt/路由/模型版本/重试策略/context 压缩/
memory 检索变更后必跑——答案不变但路径变坏是最隐蔽的回归。

**四指标记分卡**(生产 agent):任务成功率(轨迹评分+集成 judge)/单案成本/
p95 延迟/每万次安全违规率;任一指标偏离滚动 7 天基线 >2σ 即告警,告警
带过滤后的 trace 链接而非泛泛 paging。

**三类东西别混**:demo(证明能成功一次,拿合同用)/test suite(每次变更跑,
拿发布用)/operating metric(线上实时看,拿存活用)。只有 demo = 你有的是
一个有希望的 agent,不是一个被评测的 agent。

## §3 可观测四支柱(分保留期)

| 支柱 | 回答的问题 | 归属 | 保留期下限 |
|---|---|---|---|
| 分布式追踪 | agent 一步步做了什么 | 平台工程 | 热 30 天 / 冷 1 年 |
| 自动化评测 | 输出是否合格 | ML/应用研究 | 评分运行 1 年 |
| 检索日志 | 模型看到了什么上下文 | 数据/搜索 | 热 90 天 / 冷 2 年 |
| 工具调用审计 | 代表谁做了什么 | 安全/合规 | 按监管基线 7 年 |

**关键设计**:
1. 检索日志记录改写查询/嵌入模型/top-k 文档 ID/相似度/最终拼接窗口——
   区分「模型幻觉」与「我们根本没给它正确文档」的唯一手段
2. 工具审计与追踪**分开存放**、保留更长、访问更严——"哪个 agent 对哪条
   客户记录做了什么"必须可答,"让我 grep 追踪存储"不是可接受答案
3. OTel GenAI semconv v1.41 六层:LLM 客户端/agent 编排/MCP 工具/工作流
   组合/内容捕获/质量评测;Langfuse/Arize/Datadog/Bedrock AgentCore 都
   通过标准 OTLP 端点消费——厂商问题从"哪种格式"变成"选哪个后端"
4. **内容捕获默认关闭**:prompt/工具参数/输出含敏感数据,默认只记模型名/
   token 数/时长;开启内容捕获是**安全决策**不是默认值
5. 行业转向:可观测性从"排障工具"变"运行时控制平面/证据系统"——agent
   不看 dashboard,它连续查询数据模型、形成假设、验证假设;审计合规成为
   生产准入门槛(EU AI Act Art.15 要求覆盖整个 action layer 而非仅模型输出)

## Judge 输出校准概率与 agent 轨迹指标(源自 confident-ai/deepeval,俄语区一手线索,方法论蒸馏)
- **JevEval 类**: judge 以 calibrated probabilities 回答而非生成文本——把 #43「judge 需校准」从"事后 kappa 校正"前移到"judge 输出本身就是概率分布",减少文本形式对判分的干扰(成立条件:该模型支持概率输出)。
- **DAG 确定性 judge**:graph-based deterministic LLM-as-judge builder——把判断流程编排成显式图,#47 trajectory score 的确定性部分可落地。
- **agent 专用指标集**:Task Completion / Tool Correctness / Step Efficiency(有没有多余步骤)/ Plan Adherence(是否遵循计划)/ Argument Correctness——补 #47 轨迹双分的具体维度,尤其 Step Efficiency 对应用户反复强调的"少步骤+幂等"(#10)。
- 本地 NLP 模型可跑,零云端依赖(符合零算力纪律的方向)。
成立条件:有 eval harness;概率型 judge 需模型本身支持,不支持时退化为常规LLM judge并显式标注。

## 约束饱和与自我偏好偏差(源自 GitHub 一手源 alexpiar/be-ambitious-harness,2026-12-09)
逐行读一手 README(含其引用的 arXiv 一手研究),给 #33 结构性约束 / #43 Judge 校准 / #54 注意力热区补硬数字:
- **约束饱和相变**:单次生成中超过 5-6 个并发约束,可靠遵循崩溃——k=8 采样下单个约束仍过约 41%,但 8 个同时成立仅 5.7%(Vasileva arXiv:2608.12426)。这是 #54"编号平铺给每条约束独立锚点"的反面证据:约束不是越多越好,超阈值就双双失守;对策=templates/短文件分角色加载,而非把规则全塞进一个 prompt。
- **negative instruction backfire**:点名禁用词反而 prime 模型产出该词,失败时抑制信号弱 4.4×(Rana arXiv:2601.08070,单模型 Qwen2.5-7B)。对策=用正向指令("只含模板小节"而非"不要包含分析");对口 #33,但标注单模型单预印本,证据级别低。
- **self-preference bias**:LLM judge 对低困惑度(评审者熟悉)文本打分偏高,无论谁写的;GPT-4 最强(Wataoka NeurIPS 2024 workshop)。这解释 #43 为何必须"换模型/独立验证"——同模型同族验证是结构上不完整的。
- **gate 五属性 + 三结果**:昂贵的探索分支前设廉价 gate——具体动作+可观察结果+**事前固定的通过标准**+远小于所解锁工作的成本上限+passed/failed/insufficient-data 三结果动作。歧义归第三态(insufficient data)而非第一态;标准被发现不适用=insufficient data,不是移动球门。对口 #32 任务合约,增量=把 gate 显式化且三态化。
- **诚实 eval 边界(该项目自报)**:8 任务只跑了 2;X/Y 换序重评后某结论从"harness 更好"变"equal"=position effect,计为 Unknown(与 #43"换序"纪律一致);其胜出在纪律(test-before-fix/scope/标准照读不改)而非深度——**明确"赢了流程不等于赢了结果"**,对口 #13"eval 非演示"。
成立条件:约束数/角色隔离可结构化;单模型场景下 self-preference 只能缓解不能消除,须显式标注。

## §4 验证"测试本身"的有效性:变形测试/变异分数/保形预测(2026-12-11 G3一手源)

§1 校准的是 judge 结论可靠≠有效。本轮第8轮 GitHub(新角度:形式化验证/混沌/因果/形变)
的一手源补一个正交盲区:**PUA 传统验证门假设测试/判据本身是好的,但这些源给出"验证测试
是否有效"的操作纪律**。三件互不相同的工具,分别解决"无答案键/测试强度/判定区间":

- **变形测试(metamorphic testing, tarunagarwal1981/wobbly)**:无答案键(no oracle)场景下,
  不靠"标准答案比对",而是对输入施加保持输出的变换(等价改写/顺序置换/单位换算),断言
  输出满足不变量或变换关系。**纪律:当没有可信 oracle 时,用"输入变换→输出不变量"代替
  答案比对来发现 LLM 错误**——这与 #7 不轻信自报、"确定性≠已校准"(§1)正交:前面解决
  判据对不对,这里解决根本没有判据时怎么测。PUA 的 replay/差分探针有 oracle 或双版本
  可比,变形测试补"单版本无 oracle"的空。
- **变异分数(mutation score, dmoka/skills + mootantjs/mootant)**:dmoka 原文 "Measures whether
  your tests would actually catch bugs — not whether code ran." 流程=生成变异体(改条件/改
  常量/删语句)→跑测试→分类 killed(测试抓到)/survived(漏掉)/timeout→算变异分数→对
  survived 的弱测试补强。**纪律:测试全绿只证明代码跑过,不证明测试能抓 bug;用变异体
  存活率反向度量测试强度,形成"测试质量的验证门"**。这是 PUA #9"deterministic but not
  calibrated = 只算 signal"的直接操作化——确定性测试跑过只是 signal,变异分数才是校准。
- **保形预测(conformal prediction, BruceSheng1202/Analyzing_Uncertainty_of_LLM-as-a-Judge)**:
  给 LLM-as-judge 的判定输出一个带**统计覆盖保证**的置信区间(而非裸打一个分数),把判定
  不确定性量化为可操作的区间。**纪律:判据输出带区间+覆盖保证,单点分数不据此做硬门**
  ——补 PUA 三值判定 VERIFIED/CONFLICT/UNVERIFIABLE 的"置信度有多高"量化层。

**Decision**:验证门之上加"元验证"层:①无 oracle 用变形测试(输入变换→输出不变量);
②有测试用变异分数测测试强度(killed/survived/timeout,绿≠强);③judge 判定带保形区间与
覆盖保证,不做单点硬门。证据 G3(一手 README 逐行读 + GLM-5.3 判定 16 YES 交叉),
PUA 未实装这三工具但吸收其"验证测试本身"的元纪律;与 §1 judge 校准/§2 轨迹双分正交,
不重复。与 completion-gate §13 差分探针关系:§13 比"两个版本行为等价",这里比"测试
能否抓 bug",方向相反。
