# Skill 工程学细则(v4.8,2026 全球工程共识)

> 来源:Anthropic 官方 Skills 指南 + skill-creator 2026-03 更新 + agentskills.io
> 开放规范 + 中/繁中社区(稀土掘金/CSDN/termdock/claudemax)+ 40+ 工具采纳实证。
> 核心命题:**skill 是可版本化、可测试、可评审的工程资产,不是加长版 system prompt。**

## §1 渐进披露三层架构(Progressive Disclosure)

| 层 | 加载时机 | 内容 | token 预算 | 失败模式 |
|---|---|---|---|---|
| L1 发现 | 启动常驻 | name + description(frontmatter) | ~100/skill | description 写不好=技能永不激活 |
| L2 激活 | 命中 description 或 /skill 显式调用 | SKILL.md 正文 | <5000(推荐<500 行) | 正文过长淹没有效规则 |
| L3 执行 | 遇到特定场景 | scripts/references/assets | 按需 | 笼统"详见 references/"=无引用 |

**关键纪律**:
1. **description 是唯一触发器**——必须写清「触发场景 + 功能范围」,用真实用户
   会说的措辞;社区实证:缺结构化触发钩子时 skill 触发率偏低,补上后显著改善,
   但复杂提示下仍有误触发权衡(触发质量与输出质量需两条线分开评)
2. **引用要精确条件**:"当 API 返回非 200 时读 references/api-errors.md",
   不是"详见 references/"——模糊引用等于没有引用
3. **500 行是天花板不是目标**:很多有效 skill <100 行;>200 行就审计每段
   是否赚回它的 context 成本(改写五问:改变行为吗?属于这里吗?重复吗?
   环境能回答吗?每任务都需要吗?)
4. **解释 why 不用全大写音量**:「ALWAYS/NEVER do X」不如「Named exports
   enable tree-shaking because...」——后者在未覆盖的边界情况也能正确泛化
5. **skill 是 context 不是 enforcement**:allowed-tools 是预授权不是沙箱;
   硬边界用 hooks / 权限 deny 规则实现;第三方 skill 按安装软件审计
   (网络请求/凭证读取/递归删除/上传/改权限),脚本输出与网络内容都可能
   带提示注入,不要让未验证文本直接决定高风险动作

**Skill vs Tool vs MCP vs Project vs Subagent 决策**(Anthropic 官方):

| 组件 | 提供什么 | 何时加载 | 判定问题 |
|---|---|---|---|
| Tool | 单个动作契约 | 始终可用 | agent 需要做什么? |
| MCP | 外部系统连接 | 持续连接 | agent 需要够到哪个活系统? |
| Skill | 程序性知识/流程 | 动态按需 | 是否在重复粘贴同一段长指令? |
| Project | 背景知识 | 项目内始终 | 是否需要跨会话的静态语料? |
| Subagent | 任务委派 | 调用时 | 是否需要隔离上下文/并行? |

层叠设计是常态:Skill 提供流程指导 + MCP 执行受控外部动作 + built-in tool
提供平台能力。skill 在 API 侧需 code execution,运行于无网络沙箱——需要
实时外部数据或持久副作用的 capabilty 属于 tool 而非 skill。

## §2 Skill 评测循环(有 vs 无 A/B)

Anthropic skill-creator 2026-03 加入 eval/improve/benchmark 模式,四步流程:

1. **写 2-3 个测试 prompt**:用真实用户措辞 + context,不是「test the skill」,
   而是「我刚完成 auth 模块重构,review 这个 branch 的改动,告诉我能否安全 merge」
2. **跑有 skill vs 无 skill 对比**:**唯一重要问题 = skill 是否改善了可验证
   结果**;若 agent 不用 skill 也能产出同等结果,skill 只是白花 context 成本
3. **读完整逐字稿**:不只看输出,看推理——是否加载了 skill?是否遵循?
   在哪偏离?在哪浪费时间?
4. **迭代**:按发现修 skill、重跑、再看;增益趋平即收敛,避免无限微调

**测试三组**:应触发(真实用户表述)/不应触发(相邻但不属于该流程的任务)/
边界情况(缺文件、空 diff、脚本失败、权限不足)。

**质量评估看可验证结果**:遗漏问题数、格式合格率、脚本成功率——不是回答
是否更长。skill-creator 用四个可组合子 agent 自动化此循环:executor(跑
eval prompt)、grader(评分)、comparator(版本间盲测 A/B)、analyzer(挖聚合
统计藏住的模式)。

**发布门(benchmark gate)**:pass rate / p95 latency / 单次成功 token 成本;
关键版本跑盲测 A/B,通过才扩展。r/ClaudeAI 实证:测试题太简单会出现
"100% vs 100%"零信息增量结果——测试集质量本身是评测对象。

**§2b 三层自动化 eval(Harness Check,源自 NVIDIA/SkillEvaluator 2026-11,方法论蒸馏非照抄)**
——把上面的人工 A/B 循环工具化,三层各自独立、按成本递增:
- **Tier1 静态门(无 key 可跑)**:schema/version/PII/license/Unicode/lint + 
  **Harness Check=「agent 会不会真的加载这个 skill」**。这是 #41「description 是唯一
  触发器」缺的可复现硬门——若 harness 不扫描你的 skills 目录、或 description 超
  长度上限(如 copilot-cli 1024 UTF-16),skill 再好也不会被加载。静态质量分满分也不等于
  发布证据(对应 #23 后置条件:publication evidence 显式标 INCOMPLETE)。
- **Tier2 去重门(需 embedding)**:查 skill 内与跨 skill 的 guidance 重复/重叠,
  直接服务 §九单一事实源与压缩敏感度分层——把「人工审计重复陈述」升级为自动检测。
- **Tier3 真实 agent eval(需 sandbox)**:有 skill vs 无 skill 的任务结果差异,即上面的
  A/B 循环自动化;autopilot 若只生成单 case,覆盖率有限须显式标注。
- **触发评测落地**:建「description 触发词 vs 实际触发场景」对照表,跑已知该触发/不该触发
  的 prompt,记录漏触发(应触发没触发)与误触发(不该触发却触发)——结清 evolution 队列
  「技能触发评测首用」。**成立条件**:工具假设 skill 走标准 SKILL.md frontmatter 与常见
  harness 扫描规则;自研目录结构须先实测兼容性,不能宣称装上即能测。

**§2c 无 hooks 环境的降级纪律(源自 ECC 低-context/no-hooks path,方法论蒸馏)**
——#41「硬约束用 hooks 不用散文」的前提是有 hooks 权限。无 hooks 的 harness 里:
约束退化为 instruction 时应显式承认「这是建议非强制」,把关键结构约束挪到 schema/类型/
输出校验等仍可执行的层,并为「关键约束只能靠散文维持」的场景标记高风险、优先人工审。
不是把散文写得更恳求(#33 结构性约束),而是承认降级事实并收缩自主范围。

## §3 复利工程循环(Compound Engineering)

Every Inc/compound-engineering-plugin(24k+ stars)方法论:
**每一单位工程工作,都应让下一单位工作更容易,而不是更难。**

循环:Brainstorm(交互式 Q&A 把模糊想法变 spec)→ Plan(需求变实施计划,
改什么文件/测什么场景/边缘情况)→ Work(隔离 worktree 执行)→
Review(多 agent 并行审查,安全/性能/架构/过度设计)→
**Compound(把学到的写回知识库,给下一 session 的 agent 读)**。

时间分配反直觉:**80% 规划+审查,20% 执行**——因为工程师本来大部分时间
就在看 issue/翻代码/想方案/review/debug,只是没系统化。

**两类知识分仓**(不可混):
- `CLAUDE.md`/`AGENTS.md` = 长期规则卡:短、硬、可执行(技术栈/命名/测试
  要求/绝对禁区/常见错误写法)——会被频繁读取,流水账会变噪音
- `docs/solutions/` = 案例库:问题是什么/哪些方案失败/最终为何这样修/下次
  先查哪里——可以长,主要用于检索复用

复利不是"多写文档",是把知识放到正确位置让下次任务真能用上。本技能体系的
`evolution.md` 反模式记录 + `battle-proven.md` 案例库 + 课程队列即此模型的落地。

## §2d Caliper 可执行评测钩子(源自 edonadei/caliper,2026 一手 README,方法论蒸馏)
把 §2b 三层 eval 与 §2 的 A/B 循环落到可执行断言:
- **`activates:` 激活断言**:直接断言 agent 选择了哪些 skill,无需 LLM judge、成本仅为一个 graded task 的零头——补"description 触发词 vs 实际触发"的自动化缺口(比关键词命中近似更可信);spec 里声明 neighbours(可能抢同一 prompt 的相邻 skill)一起测。
- **`assert:` 本地 Python 断言**:30 秒上限,超时=无判定(not failed),避免 infra 噪音算成 skill 失败。
- **baseline pin by ID**:对照基线用运行 ID 固定,不用"最近一次运行"——升级后用历史 run 回放对比行为(#20)的具体化。
- **portable score 三纪律**:发布/跨 backend 比较时必须 `--no-user-customizations` 隔离(否则分数混入了 setup 差异);score 随 engine 走,不写进 spec。
- **分数三态**:单跑 success rate / pass@k(重试取任一次赢) / pass^k(每次都要赢),如 1/3 skill → 33%/70%/4%,必须注明是哪一种(#49 的操作化)。
- **unusable 分类**:限流/超时/judge 错误记为 unusable 并从分母剔除,infra 噪音不污染 skill 真实成功率(#12 评测非演示)。
成立条件:有 eval spec 与可重复 sandbox;无 judge 环境至少保留 activates/assert 两类机械断言。

## §2e 技能晋升清单工程化(源自 mjenkinsx9/skill-testing,2026 一手 README,方法论蒸馏)
PUA #21 复用门有原则缺清单,此清单补齐:
- **"Never write a skill from imagination"**:手工做 2-3 次真实任务后,才把真正奏效的 codify 成技能(与 §4 RED-GREEN 同源,补"先做几次"的具体次数)。
- **staging 隔离**:新 skill 与待审 skill 在 staging/ 里不自动加载,防止半成型技能触发;promote = 复制进正式目录且 0 FAIL。
- **PROMOTION-CHECKLIST.md**:tests.md 捕获真实运行并带 `Last verified:` 日期,清单填完才晋升。
- **value-add 盲测**:linter 满分只证明结构不证明价值;生成/判断类 skill 晋升前必须与 cold model 盲测 head-to-head 胜出(#42)。
- **21 项静态 lint + 测试测试**:harness 扫整棵 skill 树(含 scripts/references)查 `curl|sh`/`rm -rf`/base64/外发 POST/泄露凭证;smells 是 WARN 不是 verdict,人工裁决;并反向测试测试本身(#13 bug 变回归)。
- **staging-drift 检测**:晋升后与 staging/ 做 diff,漂移告警。
成立条件:有 staging 目录与 CI lint;单人无 CI 时至少保留 tests.md 真实运行+Last verified 日期+晋升前盲测。

## §2f Harness Check 具体化与指令文件 A/B(源自 GitHub 一手源,2026-12-09)
逐行读一手 README,把 #41 的 Harness Check 从原则补成可执行的边界数字:
- **harness 加载矩阵实测**(NVIDIA/SkillEvaluator,Apache 2.0,arXiv:2608.20614):同一 skill 在不同 harness 的加载状态不同——codex 把 description 截到 1021 字符+省略号(degraded)、claude-code 不扫描 `.agents/skills`(not loaded)、copilot-cli 用 UTF-16 单位计数 1028 超 1024 上限(not loaded)、opencode/hermes/openclaw loads。**关键**:description 上限按 UTF-16 单位算,中文/emoji 等 BMP 外字符占 2 单位——这与 PUA 既有"前 80 字节/建议<500 字符"互补,补一条"按 UTF-16 单位数,非字节非字符"。零 API key 即可跑 harness-check。
- **三层 tier 分工**:Tier1 validation(质量/schema/版本/PII/license/Unicode/脚本 lint+harness check+安全扫描,500+ 静态规则)/Tier2 dedup(重复与重叠,含跨 skill 目录)/Tier3 live agent eval(真正测 skill 是否提升任务结果)。对口 #41 三层 eval,增量=静态门具体化为 11 项 CI check + 安全扫描器(SkillSpector/Gitleaks/Bandit/Semgrep)。
- **确定性 A/B 无 LLM judge**(perron/skilleval):同一 case 跑 with/without skill,用 `contains/not_contains/regex/exit_code/file_exists/file_contains` 六种确定性 check 打分,无需 API key、CI hermetic。这是 #42 A/B eval 的最低成本落地——行为可验证的 skill 用确定性 check 即可,不必上 LLM judge。
- **指令文件 Keep Test 六准则**(vltansky/agents-md-evals):指令文件每条规则须过 Specificity/Behavior change/Surprise/Pain/Frequency/No feedback loop 至少一条,否则 A/B 不区分即删。其硬数据:25/26 断言在有/无 755 行指令文件下同样通过——与 PUA v6.0-lean"知识已内化基座"的 A/B 盲评结论**外部互证**。Clean Baseline Protocol:不能口头叫 agent"忽略 CLAUDE.md",必须物理移走文件(7 阶段隔离)——A/B 门控的操作细节(#42)。
成立条件:有目标 harness 与可移走的指令文件;多 harness 场景逐个跑加载矩阵,单 harness 只对该 harness 下结论。

**2f 源码实证修正(2026-12-11,逐行读 `docs/harness-check.mdx`)**:上段"按 UTF-16 单位算"是 v7.3 从 README 的过度泛化,源码实测各 harness 单位与阈值不同,必须逐个记:
| harness | description 上限 | 单位/行为 |
|---|---|---|
| Codex | 1,024 | characters,超出截断+省略号(degraded) |
| Claude Code | 1,536 | characters;且不扫描 `.agents/skills`(not loaded) |
| Copilot CLI | 1,024 | UTF-16 units,超出 not loaded |
| Hermes | 60 | characters(极严) |
| OpenClaw | ~15,000 | characters |
| OpenCode | 51,200 / 2,000 | bytes / lines |

即"UTF-16 单位"只对 Copilot CLI 成立,Codex/Claude/Hermes 按 characters、OpenCode 按 bytes——**写 skill 时按目标 harness 逐个核阈值,不存在统一上限**。这与 PUA"前 80 字节核心触发词"互补:80 字节是路由权重经验值,上表是硬性截断线,两者都要满足。零 API key 可跑 harness-check 实测自身 skill。

---

## §2g 技能安装与装配纪律（2026-12-12，R10/R14 实测 + 源码/CLI 定性，非榜单）

第三方技能"找到了"≠"装上了"≠"能用了"。三次实测（zhaoxuya520/reverse-skill、wshobson/agents@memory-forensics、ljagiello/ctf-skills@ctf-pwn）把安装拆成可核验的三态，每态都有具体失效模式：

- **`npx skills add -g` 的静默假失败**：目标 SKILL.md 带 `metadata.user-invocable: "false"`（设计为被总控路由调用的子技能）时，skills CLI 全局安装会**过滤**它，输出 `No valid skills found. Skills require a SKILL.md with name and description.`——但**退出码经管道尾（`tail`/`echo`）会被洗成 0**。故：①判断安装成败只能读回文件系统，不看 exit code；②`user-invocable:false` 是"不可直接调用"不是"无效"，不代表技能质量差。
- **多文件技能必须一并装依赖（否则=假安装）**：一手 SKILL.md 里的相对引用（`references/*.md`、同级 `tools*.md`、跨目录 `../field-journal/x.md`、`../tool-index.md`、`../ops/*.md`）缺一即运行时读不到。装配前先用 `grep -oE '\]\([^)]+\.md'` 抽出全部依赖 + 用仓库 tree（`?recursive=1`）逐个核对存在，再按**原相对路径结构**落地，才能让 `../` 引用成立。
- **大仓库别 clone 整仓**：633 文件 / 89 个 SKILL.md 的大仓 `git clone --depth 1` 实测 150s 超时。改走 **GitHub Data API**：`GET /git/trees/{branch}?recursive=1` 拿全量 blob 清单 → `GET /contents/{path}?ref=` 取 base64 内容（比 `raw.githubusercontent.com` 稳，后者曾卡死 4 分钟）→ 只取目标技能目录 + 显式依赖。
- **装配成本是判据的一部分**：同为 STRONG，`memory-forensics` 2 文件 11KB / 零依赖 / `user-invocable:true` 可直接用；`ctf-pwn` 71 文件 1.15MB（含 43 篇 writeups）+ `user-invocable:false` + 4 个 `/ctf-*` pivot，装完仍需总控才能调。**体积大≠差，但"无条件全装"是负收益**——案例库型技能要按需裁剪。
- **安装后读回三件套（#23 落到文件系统）**：①`SKILL.md` frontmatter 的 `name`/`description` 存在且非空；②每条相对依赖路径 `os.path.exists` 为真；③多个发现目录（`~/.agents/skills` CLI 全局 + `~/.codebuddy/skills` WorkBuddy）**逐字节一致**（`diff -rq` / sha256）。三件套全过才算装成，否则记 UNVERIFIED。
- **"值不值得装"要先过正交性判据，且不能用关键词命中当判据**：R13 实测——用主题词命中率算正交性，把 `ctf-pwn` 误判为 0.143（"已重复"），但逐字查发现 `ROP/heap/shellcode` 在已装 RE 技能里出现 59/25/23 次却都是**"识别上下文"非"利用能力"**（`ret2libc` 命中=0）。**正确判据=一手 description 的 `do-not-use` 边界**（RE 明说"vuln understood→use pwn"、pwn 明说"blocker is understanding→use RE"=同流水线上下游互补，非重叠）。关键词 proxy 是弱断言，弱断言上判"值得/不值得"比不判更糟。
- **装/不装用三值门，不硬判**：VERIFIED（四维正交性/自包含/依赖完整/成本全过）=装；NOT-EARNED（成本或路由硬伤，需用户明确接受才算挣得）≠ 直接装；UNVERIFIABLE（判不了，如 `user-invocable:false` 单装不可调用但连总控可用）绝不塌缩成 PASS/FAIL。判据脚本见 `/workspace/tools/r12_eval_worth_install.py`（可执行 artifact、0600、hash-lock）。

## §2h 技能拆分决策与架构评测(2026-12-12,R17 一手源 samber/cc-skills@skill-progressive-disclosure-design 5.2K installs 逐行读 + 本仓 PUA 自身结构对照)

> 一句话:**先分清"不触发"和"太占上下文"是两个病**——前者只由 description 决定,拆文件治不了;后者才轮到拆分决策。

- **触发 ≠ 披露**:触发=会不会调用技能,只看 YAML `description`;渐进披露=调用后加载什么(`SKILL.md` 正文必载 / `references/*` 仅在正文指明时读 / `scripts/*` 执行但不进上下文)。技能不触发→改 description,不要拆文件。
- **默认不拆**:单文件胜过拆分,除非满足其一——①`SKILL.md` >~400 行且内容有自然分支;②eval 轨迹实证模型在无关段落浪费上下文;③特定内容很大且只在窄条件下需要。拆分是权衡不是规则,要从取舍推到具体情形。
- **三种有效的拆分轴**:①**变体分支**(用户意图恰选其一;共享内容 >~60% 则抽象失效;意图含糊会同时加载多个变体,节省归零);②**流程 vs 查表数据**(杠杆最高:流程留正文,schema/错误码表/API 清单/配置矩阵进 refs;总量 <~50 行不值得拆;指针必须编码查找键);③**深度分层**(正文管 80% 常路径,`references/edge-cases.md` 管其余;**加载条件必须能从用户输入观察到**,否则不是"总是加载=浪费"就是"从不加载=死内容")。
- **无效拆分(反模式)**:①按主题拆但调用不按主题聚簇——真实任务跨 2-3 个主题,每次得多载几个文件;②为了凑行数目标而拆、没有真实分支条件——refs 并行/总是加载,还多出路由散文,总量更长;③**"罕见但关键"的内容放进 references**——refs 设计上就是可选的,模型可以跳过;"罕见"+"关键"同时出现通常说明该拆成两个技能;④装饰性拆分(`examples.md`/`notes.md`/`tips.md`)——没有加载条件,暗示了运行时不存在的的重要性层级。
- **指针卫生(指针=整个加载契约)**:①写用户可见信号("用户提到 snapshot tests 时")不写范畴词("测试相关内容见");②一个指针一句话,不在 `SKILL.md` 里复述 refs 内容;③**把加载条件编进文件名**(`go126-simd.md` 而非 `advanced.md`);④>300 行的 ref 文件顶部放目录;⑤多数运行中总是一起加载的两个 ref 应合并。
- **加载率三分法(硬阈值)**:跨真实调用估计该文件会被加载的比例——**<20%:内联或删除**(很少加载的 ref 挣不回路由开销);**20-80%:拆分甜点区**;**>80%:提升回 `SKILL.md`**(路由成本已超过加载节省)。
- **确定性的事用 `scripts/` 优先于 `references/`**:格式化/校验/schema 生成/重正则解析,脚本零上下文成本、可单测、可复用;代价是要运行时支持、失败更硬、用户不易定制。
- **架构 eval ≠ 输出 eval**:输出 eval 问"产出的东西对不对",架构 eval 问"**是否为对的缘故加载了对的文件、成本可接受**"。同一套 harness 跑两类指标;输出质量是地板,架构是地板上的优化。架构 eval 能抓死引用、死段落、误路由,并量化"这次拆分到底省没省 token";代价是评测集要覆盖所有声明路径,且容易为省 token 过度优化。
- **本仓对照(PUA 自身就是按这套结构长出来的,互证)**:91 模式=常驻(加载率 ~100%,不拆);行号/实验数据下沉 refs(加载率 <20%);`headroom-pua/tools/predict.py`=确定性判据用脚本不用散文。v7.8 的"知识下沉"与 v7.12 的"常驻护栏 > 按需 skill"分别对应本节的"流程 vs 数据"与"罕见但关键不下沉"。
- **同名异义消歧(R17 实测)**:`find-skills` 搜 "harness" 的 installs 最高技能 `trailofbits/skills@harness-writing`(6.9K)**是模糊测试 harness(`LLVMFuzzerTestOneInput`),不是 agent harness**——关键词命中不等于主题命中,判相关性必须读 description 的 `Use when`,与 §2g"正交性不用关键词命中"同源。
