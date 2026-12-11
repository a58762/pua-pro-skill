# 进化架构纪律与测试质量金字塔(v4.6 证据汇总)

> 来源:第 31-34 轮多语种社区搜索(2026-11-24,累计 34 轮)
> 关键来源:qadr.tech/forgelearn.dev/aipatternbook/lancaster/agilemechanics(进化架构)、
> askill.sh/narchol/grafisify/assrt/ardura(测试)、berlinailabs/learninternetgrow/
> dinacode/aiagentskills/anoliphantneverforgets(六边形+DDD)、diataxis.fr/
> praveentn/skillmd/perl-lsp(文档信息架构)

## §1 进化架构纪律(Neal Ford/Parsons/Kua 一脉)

### Fitness Functions(核心创新)
- **架构不被 review 保护,被自动化验证保护**——fitness function 是验证架构特征的
  自动化检查,失败时与测试失败同等级告警
- 常见类别:性能(P99<200ms)/结构完整性(无循环依赖,依赖图是 DAG)/韧性
  (丢任一实例可恢复,N 秒内)/安全(依赖无 critical CVE,secret 不进代码)/
  成本(每请求成本<阈值)/合规(PII 审计约束)
- **从最常违反或最高风险的目标开始**——「写 fitness function 的行为本身澄清目标」
  (「我们的架构应该模块化」是虚的,检查才是实的)
- **放进 Definition of Done**——防止架构在「大重构」之间腐烂
- 案例:依赖循环检测(build fail)/覆盖率阈值(<80% fail)/契约测试(provider/consumer)/
  性能预算(k6 in CI)/SAST CVE 门

### ADR 纪律
- 结构:标题/Context/Options/**≥2 个备选**/Decision/Consequences/Status
- **「没有备选方案的决策是敕令(decree)」**
- **supersede 而非静默改写历史**——「防止团队重复旧争论而不记得原始约束」;
  变更后的 ADR 要说明旧决策当时为何合理、什么条件变了
- 决策要具体到可测试:「use microservices」模糊;「audit worker 拥有 crawl 执行
  因为 request 进程不得做无界网络工作」可评审
- 放 repo 里随代码版本化(docs/adr/);写于决策难逆转/有争议/约束他人时
- 5 分钟内能读完;列出 revisit triggers(什么条件变化时该重审)

### 架构 = 难以更改的决策的集合(lancaster)
- 架构不是编码前的图,是「边界、状态所有权规则、部署假设、信任决策、运维约束」的集合
- 把架构注意力集中在**逆转成本与失败后果都高**的地方;框架选择可能可逆,
  公共 API 契约/租户隔离模型/「数据库是真相源」难逆转

### Strangler Fig + Parallel Change(aipatternbook)
- 增量迁移四步:包旧代码(代理层拦截)→选择性重定向→扩大覆盖→完成迁移退役旧系统
- Parallel Change(expand-contract):新接口并行存在,消费者按自己节奏迁移
- **实证案例**:金融服务公司拒绝三年重写计划(领导否决,项目从未启动),改为
  20% 工程时间持续现代化——Q1 装仪表与 fitness 基线,Q2 strangler 抽取税务计算,
  Q3 Parallel Change,Q4 确认 90 天无调用后退役;两年后一半系统已替换,
  每步生产验证——「几百个可逆决策,每个验证后才开始下一个」
- **「Leave the exit door open」**:每步让下一步更容易;改善当前版本但锁定
  vendor/框架的变更 = 悄悄用可选性换短期价值
- 现代化信号:模块耦合/部署变更时间/错误率/关键路径测试覆盖/团队认知负荷
- **Agent 加持模式**:agent 每周提议一个小重构+验证计划,人只判断哪些值得批准——
  「人类切换到现代化模式的上下文成本高,agent 便宜」;agent 擅长识别局部改进与
  fitness 漂移,不可靠于判断长期方向锁定

## §1b 文档与图表纪律
- 「stale PNG in a wiki is worse than no diagram — it lies confidently」
  (过时图表自信地说谎);图表用 diagrams-as-code 贴 repo 生成
- docs 随 PR 走胜过 wiki 小说:每模块 README(目的/公共 API/所有权/runbook 链接);
  OpenAPI/AsyncAPI 当活契约;Runbook 放服务旁边
- 每 flag 需要所有权/安全评审/**退役条件**

## §2 测试质量金字塔(测试体系极限深挖)

### 三层结构(askill.sh)
```
Mutation Testing   → 验证测试质量(测试能抓 bug 吗?)
Property-Based     → 50× 找 bug 效率(未知输入的正确性)
Unit Tests         → 样例(已知输入→期望输出)
```

### Property-Based Testing
- **比单元测试找 bug 效率高 50×**;验证不变量对任意生成输入成立,不是枚举例题
- 高效力属性类型(研究数据):异常检查/集合包含/类型检查(19× baseline);
  幂等性 f(f(x))==f(x)/交换律 f(a,b)==f(b,a)/结合律/round-trip decode(encode(x))==x
- 工具:Hypothesis(Python)/fast-check(JS/TS)/jqwik(Java)/gopter(Go)
- **properties 抗 oracle-from-implementation 问题**:「折扣顺序不影响结果」来自
  业务规则而非代码——是 test-first 的强互补,尤其定价/计费/调度/转换逻辑

### Mutation Testing
- **对测试的测试**:翻转条件符/删语句/改常量,变异后测试还过 = mutant survived =
  有行为无测试守护
- **mutation score 是比覆盖率诚实得多的测试质量度量**——覆盖率只测哪行执行,
  「无断言的测试与有断言的测试产生相同覆盖率」
- 贵:PR 变更文件+关键模块阈值+夜间/每周全量;工具 mutmut(Python)/Stryker(JS)/PIT(Java)
- 「在 PR 上展示幸存 mutant 改变评审对话:评审者精确看到哪个行为无守护」

### AI 生成代码特有缺陷(grafisify/assrt/ardura)
- **「AI 写代码又写测试 = 自己给自己批改作业」**:测试验证实现而非独立规格——
  「it works on my machine」的新衣;对策:第二模型/人审测试,或变异代码确认测试能抓住
- **GitClear 2.11 亿行实证**:复制粘贴率 8.3%→12.3%,5+ 行重复块八倍增长(2024),
  moved/refactored 24.8%→9.5%——「AI 写新代码比任何人重构旧代码快,重复在复利」
- Happy-path bias:prompt 描述晴天用例,错误分支薄,agent 跳过重试——「没人写雨天
  用例,因为没人要求下雨」;对策:显式要求失败模式(输入 null?网络超时?并发提交?)
- **METR 随机试验**:AI 允许时任务慢 19%,开发者预测加速 24% 且事后仍自信快 20%
  ——感知差距是结构性的;「信任你的不安胜过信任你的热情,给不安一台机器」
- **反转工作流**:先写失败测试/规格再让 agent 写——「测试是契约,agent 是承包商」;
  把定义正确性(难)留给人,把满足检查(模型擅长)给模型;给 agent 一个能跑的检查
  (Anthropic Claude Code 最佳实践)
- **评审顺序反转**:先读测试再读代码——测试描述需求还是实现?期望值从哪来?
  被改过的既有断言为什么?
- 「人不应检查机器能检查的任何东西」;机器查代码,人查意图
- 门反馈 ≤2 分钟——20 分钟的门训练人绕过它;覆盖率底线只对 changed lines;
  质量指标只对 changed code 算(否则旧代码淹没新问题)
- 「green scanner 不是安全证明:它不知道端点应该是 admin-only」

## §3 六边形 Harness(经典架构用于 agent)

### 六边形 agent 模式(anoliphantneverforgets)
- **六边形中心不必是规则引擎,可以是推理引擎**:AI agent core = prompts + guardrails +
  验证策略 + 工具权限;inbound ports = agent 触发器;outbound ports = agent 能力
- LLM = Smalltalk 一直假设却从未有的「universal interpreter」——语义晚期绑定:
  意义在运行时经自然语言解析,而非编译时经函数签名
- **诚实教训**:「我从没换过 adapter。理论可换性是可能不值得仪式的未来保障。
  真正的赢家是可测试性」——接口+依赖注入让 mocking 琐碎,这比架构图暗示的更重要
- **端口按工作流设计,不按能力**:「每个暴露给 agent 的工具增加永久上下文窗口负载,
  每次工具调用是完整 LLM 推理周期」;search_and_summarize 优于 fetch_url+
  extract_text+call_llm 三件套;臃肿 adapter 表面的代价以 token 支付在每次请求

### 不变量硬门与 ACL(learninternetgrow/dinacode)
- **领域不变量在 aggregate root 检查 = 正是 agent 输出想要的检查**:「不信任 agent
  的置信分——用领域不变量和类型验证输出」;置信度是概率的,不变量是硬门;
  **信任预算花在确定性层**
- 结构化领域模型是双向过滤器:塑形约束进 agent 的上下文,验证出来的结果;
  agent 产出被不变量拒绝的状态 → 在边界确定性捕获,不在生产
- **ACL(anti-corruption layer)= agent 上下文间的语义防火墙**:「function」在代码
  生成语境(签名+实现)vs 测试语境(行为契约)含义不同,泄漏跨边界=微妙 bug;
  ACL 转换一个上下文的模型到另一个,各 specialist 保持自己的世界观
- 三个最高杠杆模式(dinacode):Hexagonal(保护模型变更)/DDD 显式 bounded contexts
  (保护决策完整性,减少传染性幻觉)/事件驱动关键操作(审计从架构涌现而非事后发明)
- **「架构先于模型、先于框架、先于 provider 决定」**;投资三个月可见:模型变更
  无创伤、evals 每次 commit 跑、事故分钟级诊断
- Berlin AI Labs 实操:**Characterization Tests 锁定行为**(重构前记录当前行为的安全网),
  305+ 测试零回归——「你不能在演奏会进行时重构管弦乐队而没有安全网」
- clean-ddd-hexagonal 放置决策树:纯业务逻辑无 I/O→domain/;编排+副作用→application/;
  与外部系统通信→infrastructure/;定义如何交互→port;实现端口→adapter
- LLM 最常放错位置:业务不变量(→领域实体方法,不是编排)/输入格式验证(→适配器 DTO)/
  事务边界(→应用层用例)/授权(→应用层策略或适配器中间件)

### 诚实边界
- DDD 让 agent 显著更可靠,**不消除幻觉**(2026 最好模型仍 ~1%);约束缩小错误面,
  不归零;LLM 辅助战略设计不替代领域专家;Conway 定律:团队结构镜像领域边界才有效

## §4 Diátaxis 文档信息架构

### 四象限(diataxis.fr)
| 类型 | 回答 | 导向 | 形式 |
|---|---|---|---|
| Tutorials | 「能教我从零学会吗?」 | 学习 | 一课 |
| How-to guides | 「我现在怎么做到 X?」 | 目标 | 菜谱式步骤 |
| Reference | 「这个设置/命令确切是什么?」 | 查阅 | 干燥完整可扫读 |
| Explanation | 「为什么这样设计?」 | 理解 | 论述性解释 |

两轴:learning vs working、practical vs theoretical;每页一个需求——
**「文档失败不是因为缺内容而是因为混内容」**

### mode mismatch 是症状背后的机制(praveentn)
- 工作中急躁的读者要 how-to,见设计 rationale 就走;学习中的人要 rationale,
  参数表没用;**混合页对两者都失败且失败不可见——内容存在所以没人报文档 bug**
- 放置规则让贡献可扩展:没有规则,新页落在作者正在看的地方,**结构以贡献速率退化**
- 迁移按流量不按树形:「1000 页中 40 页承载过半阅读是常见形状」——先转那些;
  名单外的长尾整月不动几乎不影响流量
- 五个失败场景:explanation 当垃圾场/生成 reference 无 explanation(「documented
  and unusable」API)/教程假设能力(最常见单一缺陷,作者无法 unsee 自己知道的)/
  发明第五桶"concepts"/混合页
- **运维文档(runbook)是时间压力下的 how-to**——四模式把凌晨 3 点响应者需要的
  放在导航决策后面,内部运维文档用不同形状
- 小项目(<30 页)结构成本大于收益,好索引胜过分类学;reference 自动生成,
  其他三类手写(reference 是 drift 最可能且最机械可修的)
- 拆分安全序列:保留原页主类型→移步骤→移细节→移历史→加 See also;
  一变更加 how-to 不给它添 explanation,用链接代替

## §5 映射到 pua-pro-plus 协议

| 本轮发现 | 内化协议 |
|---|---|
| fitness function 自动化验证 | 内化 #26 fitness function 防腐 |
| ADR ≥2 备选 + supersede | 内化 #27 ADR 纪律 |
| AI 自批作业/覆盖率幻觉 | 内化 #28 测试独立性反转 |
| property-based 50×/不变量硬门 | 内化 #29 属性与不变量硬门 |
| protocol-core 反射门(#2 Evaluator) | 外部客观信号原则同源 |
| 删减五问/渐进披露 | Diátaxis 放置规则同源(v4.1 已内化,本轮补机制层) |
