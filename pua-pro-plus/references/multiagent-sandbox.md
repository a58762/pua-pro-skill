# 多 Agent 失败分类学(MAST)与沙箱执行(v4.5 证据汇总)

> 来源:第 27 轮与第 29 轮多语种社区搜索(2026-11-24,累计 30 轮)
> 关键来源:UC Berkeley MAST 研究(2025.3, 1600 条轨迹/7 框架)、ianas.fr、
> toutiao(MAST 中文解读)、promptquorum、CSDN 编排横评、CSDN OPC 协作复盘、
> sarthak808(Agent Runtime Internals)、shyankdev(JSON Schema 验证)、
> compelframework(沙箱隔离)、bestblogs(Perplexity SPACE)、bestaiweb(CodeAct)

## §1 MAST 多 agent 失败分类学

### 核心数据(UC Berkeley, 2025.3)
- 1600 条执行轨迹,7 个主流框架(AutoGen/ChatDev/CrewAI/MetaGPT/OpenHands 等),
  六位专家标注,14 种失败模式三大类:
  - **规格问题 42%**:角色定义模糊、任务分解不合理、缺少终止条件——几乎全是人的问题
  - **agent 间失调 37%**:交接时上下文压缩丢失关键细节、输出格式不兼容
  - **验证缺失 21%**:没有 agent 验证最终结果,任务被错误宣告完成
- 多 agent 系统失败率 **41%-86.7%**(按框架与任务)
- 失败很少来自模型能力,来自**架构与协调**

### 核心结论
- **"a collection of safe agents does not guarantee a safe collection of agents"**
  ——个体单元测试全过的 agent 集合,整体照样失败;失败是系统性的,不是个体的
- **你不可能用 Prompt 工程绕过架构缺陷**——简单补救(优化 prompt/角色描述)只能部分缓解
- **交接即错误乘数**:A 压缩转述输出给 B 时丢失关键细节;A 一个自信的错误理解
  变成 B 的「权威输入」,误差逐级放大
- **「安静失败」蚕食信任**:传统软件出错明显可见;agent 出错输出"看起来还挺对",
  信任不是被灾难性失败击穿,而是被一次次小疑虑蚕食——等到问题明显可行动时信任已没了
- **数据就绪度**:对人类「勉强够用」的数据,对 agent 完全不够用(企业数据存放在
  面向人类工作流设计的 CRM/ERP 里)

### 框架硬伤对照(CSDN OPC 实测复盘)
| 框架 | 协作逻辑 | 致命缺陷 |
|---|---|---|
| AutoGPT/BabyAGI | 自我循环型 | 「递归黑洞」:任务拆解无限循环 |
| AutoGen | 对话驱动(群聊) | 「群聊炸弹」:token 消耗极快、聊偏;GroupChat 拿去做严格 DAG 流程=乐手全在即兴 solo(风控审批流实录:初审 agent 说"我觉得没问题终审直接批",终审真批了) |
| CrewAI(传统流程) | 顺序角色扮演 | 复杂循环难回退,回调里写脏逻辑嵌套 kickoff=维护噩梦 |
| CrewAI Flows | 事件驱动、开发者定义步骤 | 可靠——因为下一步是开发者决定的,不是模型 |
| MetaGPT | SOP 流水线 | 「刻板教条」:流程图之外的意外立刻死锁;两次交接后人设模糊,QA 重写代码而不是测试 |

### 多 agent 三大正当场景(前置条件检查)
1. **可并行且真正独立的子任务**——执行期间子任务不需要互相通信(Anthropic 研究架构:
   每个 sub-agent 收到自治指令+定义输出格式+新鲜上下文,**不知道彼此存在**,
   隔离正是避免失调的关键)
2. **体量超过单一上下文窗**的大批量文档处理
3. 独立职责域且交接边界有硬交付物(如写作流水线:研究→大纲→草稿→编辑,
   下一步忽略上一步的推理过程)

### 避雷三原则(CSDN OPC)
1. 保留 HITL 审核节点(现阶段性价比最高)
2. 「大群聊」→「小流水线」,减少 agent 数量
3. 需要自由(头脑风暴)选对话型;需要纪律(流水线)选编排型——先问流程要自由还是纪律

## §2 沙箱执行与约束输出

### Agent Runtime 分层(sarthak808)
- 模型=推理内核;harness=操作系统;权限门;上下文管理;工具 schema;系统提示;沙箱执行
- **"You cannot prompt-engineer your way to a good harness. You have to build it."**
- Devin 安全事故(2025):系统提示暴露端口隧道工具但**无约束层**阻止其在开发场景外使用
  → prompt injection 可自由调用。教训:**约束层不是 prompt 工程,是内核级策略执行**

### 沙箱隔离级别
- Docker 容器共享主机内核,对不可信/AI 生成代码**普遍认为不足**(隔离边界是 namespace 不是独立内核)
- **Firecracker microVM**(AWS Lambda/Fargate 同源):每会话独立内核,<5MB 开销,
  ~150ms 就绪(预热快照恢复),单机可达 4000 VM;Manus 每任务一台完整虚拟计算机
  (Chromium+终端+文件系统+27 工具)
- 替代:gVisor(syscall 拦截)/Kata Containers;同进程沙箱(VM2 重复逃逸/RestrictedPython
  审计史)只用于纯表达式求值
- Claude Code 反例:本地执行 + OS 级 bubblewrap/seatbelt,Anthropic 内部权限提示减少 84%
- **沙箱选择四因素**:代码类别(arbitrary Python→microVM;表达式→WASM;纯 HTTP 调用→加固容器;
  浏览器 agent→microVM+浏览器档案)/爆炸半径/延迟预算(交互型需预热池)/运维复杂度
  (无 KVM 就用 E2B/Modal 商业沙箱,别硬塞)

### 网络出口控制(compelframework)
- **经典反模式:进程隔离强 + 网络出口弱**——沙箱能访问 169.254.169.254(云元数据端点)
  = 一行代码窃取 IAM 凭据(Capital One 2019 的非 agentic 版;agentic 版离一次
  prompt injection 不远)
- 最低控制:默认拒绝所有出口 → 允许名单放行 → **显式封锁云元数据端点**
  (169.254.169.254 / fd00:ec2::254 及 Azure/GCP 等价物)→ 出口走 DLP 检查代理
- 浏览器 agent 还须禁止内网 RFC1918 段
- 代码执行 agent 五层参考架构:microVM(hypervisor 级 CPU/内存/时间预算)→
  只读基础镜像(无 shell/包管理器/网络工具)→ 显式网络策略 → 每工具能力清单
  (tmpfs overlay 会话结束蒸发)→ 全可观测性(留存事故回放)

### 结构化输出与约束解码(shyankdev)
- **约束解码(logit masking)**:从 JSON schema 构建语法状态机,每 token 步屏蔽违规词表,
  语法有效性有保证
- Pydantic `extra="forbid"`:LLM 幻觉出的额外参数立即验证报错,防泄漏进函数逻辑
- schema 验证错误**反馈给 LLM 自动自纠,上限 3 次**
- Text-to-SQL:sqlglot AST 解析(15-30μs 开销)验证只读 SELECT + 表白名单 + 强制 LIMIT
  + 只读副本连接;**永不正则消毒**(混淆注入绕过 regex 轻易)
- 资源限制:cgroups v2(256MB/0.5 CPU)+ 严格超时(3s)+ 禁外联 socket

### CodeAct 洞察(bestaiweb)
- code-action 比 JSON-action **步数更少**(组合多工具时,CodeAct 基准跨模型家族可复现);
  复杂数据操作(pandas/numpy/绘图)大胜;单一 API 调用时差距消失或反转
- **traceback 是被低估的修复信号**:行号+异常类型+状态,模型像人一样读堆栈改行重跑
- 框架与沙箱是两层,**混淆两者是最常见架构错误**

## §3 映射到 pua-pro-plus 协议

| MAST/沙箱发现 | 内化协议 |
|---|---|
| 规格问题 42% = 人的问题 | 内化 #22 架构先于 prompt;五、事前反模式拦截 |
| 交接即错误乘数 | 内化 #22;sub-agent 返回 1-2k 蒸馏摘要(上下文纪律) |
| 验证缺失 21% | 内化 #23 后置条件检查;反射门 Evaluator 外部客观 |
| 出口弱=凭据窃取 | 内化 #24 出口默认拒绝 |
| 剩余 5% 定可靠 | 内化 #25 按影响定可靠目标 |
| 约束层=内核级策略 | 三类工作分离:政策在模型外确定性执行(内化 #14) |
