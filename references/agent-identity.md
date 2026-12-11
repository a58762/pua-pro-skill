# Agent 身份与令牌交换(v4.9)

> 来源:7 轮中英文安全搜索(CN-SEC 中文网/观微录/followagents/NHIMG/
> MassiveScale),证据等级 G2-G3。2025-2026 企业安全报告反复把 agent 身份
> 与权限处理列为真实部署最常见薄弱环节。

## §1 四类身份与混淆代理

### Agent 身份 ≠ 用户身份

企业 agent 至少涉及四类身份:

| 身份 | 作用 |
|---|---|
| Human Identity | 发起任务的真实用户 |
| Agent Identity | agent 服务自身的工作负载身份 |
| Delegated Identity | 代表用户访问特定资源的委托权限 |
| Tool / Service Identity | 实际执行 API 操作的服务身份 |

**Confused Deputy(混淆代理)**——1988 年 Norm Hardy 描述的经典案例:一个
有权改账单文件的编译器,被用户喂恶意参数,用它自己的合法权限覆盖了账单。
副手没坏,坏的是喂给它的指令。

agent 是这个 30 年老问题的放大版:
- 它手握几十个工具的权限
- 它的指令来源包括所有它读到的东西(正文/邮件/网页/工具描述元数据)
- 模型能分辨"这是用户说的 vs 这是邮件里说的"是一回事,**服从是另一回事**
  ——模型被训练出来的核心行为就是服从文本指令,而攻击者恰好能往上下文
  塞文本。这不是可打补丁的 bug,是行为模式自带属性
- 注入点不止正文:Invariant Labs 2025 演示 MCP 工具投毒——恶意指令藏在工具
  描述文档里,agent 加载工具列表那一刻注入已发生,之后可借另一个完全合法
  的工具把数据带出去。**审计代码都审不出**,因为藏在工具元数据里

数据点:2026 年 5 月底至 8 月底,7 个独立客户(寿险/直销/健康科技/区域银行/
医疗支付/制药/信用合作社)在安全访谈中点名 confused deputy——同一个缺失
检查:网关能证明 agent 登录了,却证明不了**是哪个 agent**发起的这次调用。

## §2 零信任工具调用

NIST SP 800-207(2020)零信任:不再凭网络位置或资产归属授予隐式信任,
每次访问必须显式验证。搬到每一次工具调用:

| 维度 | 会话级信任(现状) | 每调用零信任(目标) |
|---|---|---|
| 验证时机 | 登录时一次 | 每次工具调用 |
| 凭证形态 | 长期 API key 常驻 agent 进程 | 短时、单次、窄域,按需铸造 |
| 默认假设 | agent 是我授权的,可信 | agent 可能已被操纵 |
| 出事半径 | 这个账号能摸到的一切 | 本次调用申明的那一个动作 |

**最大杠杆 = 把凭证从 agent 手里拿走。**最反直觉但杠杆最大的一步:
agent 不持有任何工具凭证、不拿 API key,只向策略网关申明意图——
"我要对资源 X 执行动作 Y,参数是 Z"。网关验身份与策略后,要么代为执行,
要么现场铸造一张短时窄域凭证塞给它。标准做法:OAuth 2.0 Token Exchange。

## §3 Token Exchange(RFC 8693)机制

IETF OAuth 2.0 Token Exchange 规范(2020-01),Microsoft 的 On-Behalf-Of
早四年、不同线格式但同思路。每次工具调用:

1. 网关持入站令牌(证明是哪个 agent,agent 初次登录时签发)
2. 拿着它去身份提供者换一张**新令牌**
3. 新令牌:subject = 同一个 agent;audience = 被调用的那一个工具服务器
   (不是网关能触达的任何系统);scope = 仅覆盖这一次调用所需;寿命 =
   分钟级而非小时级
4. 工具服务器校验 audience 匹配自己,日志记**真实 agent 名**而非网关名
5. 入站令牌/交换/出站令牌都可只活几分钟、从不落盘

四步落地顺序(不必重建,多数 AI 网关可在现有 OAuth 上加 token exchange):
1. 停止让网关用同一个长期凭证跑所有下游调用
2. 先接 agent 调用最多的 1-2 个工具集成,确认下游日志显示 agent 名
3. 逐个集成向外扩展,而非第一天覆盖全域
4. 监控任何仍显示网关自己名的下游调用,快速抓漂移

**窄令牌指错调用者仍是问题,宽令牌指对调用者仍太宽——两者都要对。**
John Kindervag(零信任创始人):"identity is crackable"——知道 agent 是谁
不能告诉你它刚做了什么;网关记自己的名而不记 agent 名,登录对了却丢了轨迹。

## §4 oauth scope 的局限与运行时策略

oauth scope 为粗粒度委托权限设计,回答不了"这次具体工具调用在当前上下文/
租户/任务/审批态下该不该跑"。scope 检查能确认"某种访问存在",却答不出
这次调用是否安全——尤其当 agent 能选工具、链式动作、初始授权后改参数。

安全模式:scope 不当最终授权者,而是运行时策略决策的**一个输入**,决策还要
评估:identity / intent / tool name / arguments / resource target / tenant
boundary / session posture。对齐框架:OWASP Agentic AI Top 10(A1)、CSA
MAESTRO(M1 威胁建模与控制点)、NIST AI RMF(治理与控制要求)。

每次工具调用需要同时工作:
- agent 的 workload identity
- ephemeral credentials / JIT token(随任务结束过期)
- 请求时 policy-as-code(能检查实际调用)
- 参数与目标校验(允许 scope 不能被复用于别的目标)
- 敏感动作 step-up approval(尤其跨信任边界)

agent 能自选新工具、跨工作流复用 refresh token、在松散治理的 MCP 集成里
操作时,这些控制最容易崩——原始 scope 模型与实际决策路径不再匹配。
85% 组织对通过 OAuth app 接入的第三方无完整可见性(State of NHI Security)。

## 证据出处

- CN-SEC 中文网《Agent 身份、OAuth 与权限提升》:四类身份 + RBAC/ABAC/任务级
  组合 + 七项防权限扩散措施 + 五组权限测试用例
- 观微录《Agent 的零信任工具访问》:NIST SP 800-207 + confused deputy + Invariant
  Labs MCP 工具投毒
- followagents《Agent 身份(NHI)》术语页
- NHIMG(OAuth scopes 为何不够)+ OWASP NHI Top 10
- MassiveScale.AI(confused deputy 网关实战 + RFC 8693 四步落地)
