# 概率评测与推理预算(v4.9)

> 来源:15 轮多语种搜索(阿/印尼/泰新语区 + ACL 2026 四篇采样论文 +
> τ-Bench/Yma Health UAE 实战 + Letta sleep-time compute 论文 +
> 推理档位工程共识),证据等级 G2-G3。

## §1 概率决策统计化评测

### 结构性错配

agent 输出是采样不是函数:Thinking Machines Lab(Mira Murati 创立)同一 prompt
跑 1000 次得 **80 个不同 completion**,温度设零仍不确定。Yma Health(UAE 诊所
AI 前台)线上 agent 跳过验证工具编造医疗服务与价格,病人因此买了跨国机票;
同一场景在 sandbox 重放却完全正确。确定性 exact-output 测试套件与概率系统
之间存在结构性错配——同样的正确答案有几十种说法,流利的回答也可能藏着
跳过的工具调用或错误路径。

### 评测单位 pass@1 → pass^k

τ-Bench 明确区分:pass¹ = 单次运行成功;pass⁴ = 4 次独立试验全部成功。
一个任务成功一次,后续几次仍可能失败。评测口径必须换算到目标部署形态:

| 需求 | 单步成功率 | 4 次全过概率 |
|---|---|---|
| 95% | 0.95 | 0.81 |
| 90% | 0.90 | 0.66 |
| 85% | 0.85 | 0.52 |

### 评决策序列不评措辞

Yma 自建评测框架:不比最终措辞,评 agent _reply 背后的决策——
转哪个对话阶段 / 是否调工具及调哪个 / 是否转人工 / 是否安排随访。
每场景预定义期望决策,每批每场景重复 10 次,统计分布。
- 84 个标注场景(58 手写 + 26 合成),每场景每批每模型集重复 10 次
- 主要评模型决策而非每个可能措辞
- 合成场景偏简单,最复杂边界案例必须手工收集标注
- 任何模型/prompt/provider/工具集变更 = 新系统版本,必须重评
- 7/10 与 10/10 是两个结论;报告必须注明分布与样本数

**PoC 一 work 就开始存日志、攒测试用例**——Yma 起步晚,后来付出代价。

## §2 推理预算动态分配

### 能力是预算函数

`observed_score = f(base_model, inference_budget, scaffold, tools, evaluator, stopping_rule)`

只报 observed_score 不报后面几项 = 只报汽车最高时速却不说路况/油耗/载重/
轮胎/测试距离。三种横轴:tokens(最接近"想了多少",但 tokenizer 不等价)、
cost(最接近产品决策)、wall-clock time(最接近用户体验,但并行搜索可吞噬
大量算力而不增延迟)。

失败条件也要报:预算不足 / 搜索方向错 / verifier 被骗 / 任务需真实长期交互 /
外推曲线不平滑 / scaffold 带来不可复现差异。

### 三个旋钮同源

推理档位(Low/Medium/High/xhigh)的本质是 test-time compute 显式控制:
1. **思考预算**:作答前生成多少内部推理 token
2. **采样与并行策略**:多次采样/投票/候选路径搜索
3. **工具与验证循环**:agent 场景下高档位更愿意停下来检查结果、重跑失败
   步骤、补充检索,而非一次输出

收益递减:不思考→结构化思考最陡;充分思考→过度思考趋平甚至因过度分解
引入噪声。思考 token 按输出计费且通常不可缓存,延迟同步上升。

### 按不确定性分配,不平均分配

| 方案 | 机制 | 效果 |
|---|---|---|
| SeerSC | 系统 1 先估答案熵 → 系统 2 定算力 | 省 token 又降延迟 |
| Ada-RS | 教模型选择性思考 | 思考率压到 6% |
| CoT-PoT 集成 | 两种互补模式(自然语言+程序),2 样本解决 78.6% 任务 | 采样效率天花板 |
| Temporal Sampling | 从训练轨迹捞被遗忘的正确解 | pass@k +4-19 点,零训练成本 |
| 便宜分类器路由 | 简单问题走快模型,难的才进深度推理 | 避免全量最高档 |

串行(数学/调试前后依赖)与并行(有廉价验证的结构化任务,如代码跑测试)
可相乘:竞赛高分常是长推理 + 大量并行采样 + 验证器筛选。

**默认档位是业务决策**:为绝大多数常规请求设性价比锚点;最高档是需理由
才动的稀缺资源。

## §3 sleep-time compute 记忆巩固

### 热/冷两条路径

- **test-time compute**:用户等待时的思考——贵、计延迟
- **sleep-time compute**:用户空闲时的巩固——Letta 后台 agent 读对话历史与
  附件,把 raw context 转成 learned context 写进共享 memory block,主 agent
  下轮直接读结果;无 handoff、无 message passing、无胶水代码

Letta 官方数据:同准确率省约 **5×** test-time compute;上下文在相关查询间
复用时,均摊成本约 **2.5×** 更低;后台 agent 无延迟约束可用更强模型。
默认每 5 步触发一次反思,频率越高记忆越新但 token 越多。

### 三层记忆(替代 MemGPT 两层重载)

| 层 | 作用域 | 位置 | 写入者 |
|---|---|---|---|
| Core | 永远可见 | 主 prompt 内 | agent 工具调用 + sleep-time 重写 |
| Recall | 会话历史 | 可检索(被驱逐的尾) | 自动轮次记录 |
| Archival | 任意事实 | 向量+KV+图 | agent 工具调用 + sleep-time 摄取 |

Memory block = typed/persistent/editable 的 core 段(id/label/value/limit/
description)。经典 Human block(用户事实)、Persona block(agent 自我概念),
Letta 推广到任意(Task/Project/Safety block)。工具面 block_append /
block_replace / block_read / block_summarize。

### 三大失败模式(必须设防)

1. **block bloat**:无限 append 很快撞字符上限 → 写入前接 summarizer
2. **silent drift**:后台改写 block 主 agent 从未察觉 → 版本化 block + 在
   trace 暴露 diff
3. **poisoned consolidation**:后台把攻击者可达内容写进 core → 对 sleep-time
   面同样应用 #45 写入门控/provenance/信任衰减

其他常见失败:empty human block(系统提示没说何时写,要给显式触发规则)、
archival 当垃圾抽屉(定期反思轮合并近重复)、archival 搜索 miss(插入时同时
存字面版与改写版)。

**benchmark(LoCoMo/LongMemEval/BEAM)测召回不测判断**——生产系统必须为
记忆质量加监控埋点。

## 证据出处

- Thinking Machines Lab 1000 采样实验(经 Yma Health CTO 文章引用,2026-08)
- τ-Bench Banking Leaderboard(2026-08),pass¹→pass⁴ 指标
- ACL 2026 低成本采样四方案(SeerSC/Ada-RS/CoT-PoT/Temporal Sampling)
- 推理档位分级:百度开发者中心 + followagents test-time compute glossary
- Letta sleep-time compute 论文 + aiengineeringfromscratch 三层记忆课
- ricardokevins 大规模 test-time compute 能力曲线分析
