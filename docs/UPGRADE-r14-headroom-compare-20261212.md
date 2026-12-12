# R14 装 VERIFIED 技能 + headroom 零算力对照报告（2026-12-12）

> 用户指令：「headroom 零算力，装值得装的，试试看区别」
> 全程 **WB 零算力**：headroom 本地 CLI（HEADROOM_OFFLINE=1 + 预热 tiktoken cache）、GitHub Data API 装配；**网关 0 调用**（checkin.log 14 时段无新记录）。

## 1. 装值得装的（按 R13 eval 三值门，不凭印象）
`r12_eval_artifact.json` 三值结论：`memory-forensics=VERIFIED`、`ctf-pwn=NOT-EARNED`、`ctf-malware=UNVERIFIABLE`。按验收托管纪律，**只装 VERIFIED**。

| 项 | 结果 |
|---|---|
| 技能 | `wshobson/agents@memory-forensics`（Volatility 3 内存取证） |
| 文件 | SKILL.md 8426B + references/details.md 2721B，共 2 文件 11KB |
| 通道 | GitHub Data API base64（raw.githubusercontent 上一轮卡死 4min，#1 换通道） |
| 落地 | `/root/.agents/skills/` + `/root/.codebuddy/skills/` 双发现目录 |
| 读回(#23) | name/description/依赖 details.md/跨 root 逐字节一致 **全 PASS** |
| 未误装 | ctf-pwn / ctf-malware 目录均不存在 ✓ |

脚本 `tools/install_memory_forensics_r14.py`，结果 `r14_install_result.json`。

## 2. headroom 对照实验：「试试看区别」
`tools/headroom_r14_compare.py`，14 场景，报 token 绝对值（PUA #9）。
三类真实数据 × 工具路由：
- **A** 已向下沉过的技能正文（memory-forensics SKILL 8426B + details 2719B）
- **B** 未下沉的散文大正文（ctf-pwn 20918B）
- **C** 结构化 JSON（R13 eval artifact 5672B）
- **D** 精确标识符放结构化清单 vs 埋进长散文（v7.10 内容类型竞争）

### 2.1 先做 #4 根因定性：5 处"异常"全查清，不把假警报当工具 bug
初版有 4 处"锚点丢失"+1 个无效场景，逐字读回一手源原文后**全部定性为测试脚本自身 bug**（与 v7.14 的 R9 记录同类）：

| 现象 | 真因 |
|---|---|
| `chain of custody` 丢 | 原文是 `Chain of custody`（大小写假警报） |
| `profile` 丢 | 原文根本没有（Volatility 3 无 profile 概念，是 v2 的；我臆造了锚点） |
| `hash-lock` 丢 | eval JSON 里没这个字面（我写在脚本注释里，锚点不在输入） |
| D3 纯散文 0/8 | 构造时精确标识符**压根没写进输入** = 无效场景，违反 §16「弱断言」纪律 |
| C2 saved 23.7% | 唯一真差异，转源码级定性（下节） |

修复：锚点全部换成一手源里逐字存在的字面（先 grep 确认），D3 把锚点真嵌进散文句子，加 `assert all(a in input)` 保证输入确实含锚点，py_compile 语法门通过后重跑 → **14/14 场景全锚点存活**。

### 2.2 真区别（源码级因果，不靠数值巧合）
| 组 | 内容 | 工具路由 | saved | 锚点 |
|---|---|---|---|---|
| A1-A4 | 已下沉正文 | read_file/logs/合并 | **全部 0%** | 8/8、4/4 |
| B1-B3 | 散文大正文 | read_file/logs/bash | **全部 0%** | 8/8 |
| C1 | eval JSON | read_file | 0% | 8/8 |
| **C2** | **eval JSON** | **logs** | **578 tok / 23.7%** | **8/8 仍存活** |
| D1-D4 | 清单/散文+清单/埋散文/logs | — | 0% | 全 8/8 |

**12/13 场景 saved=0**：结构化一手源正文（SKILL/JSON）被整条 SKIP 逐字节保全，无论 8426B 还是 20918B——再次证伪「行数阈值」，坐实 v7.10 的「内容类型竞争」。

**唯一真差异 C2 的源码因果链**（同一内容、同一字节数，仅工具名不同）：
1. `headroom/compress.py:118-120` 明写「JSON、log、text tool payloads **不受 `protect_recent` 保护**」——结构化内容也可能进入压缩通道；
2. `headroom/transforms/content_detector.py` 检测顺序为 `json→diff→html→git_status→search→log→tabular→config→code`，各带 confidence 阈值；
3. `headroom/transforms/anchor_selector.py` 定义 `DataPattern.LOGS` 与 `AnchorStrategy.BACK_HEAVY`（尾重锚点），logs 路由触发激进压缩但保最近条目 → 故 saved 23.7% 且关键锚点 8/8 存活。

**结论**：压缩与否由「工具名白名单 + 内容类型竞争 + 锚点策略」共同决定，不是行数、不是体积。D 组进一步证明：只要精确标识符进了结构化清单或在正文里明确写出，压缩不会丢；真正危险的是把标识符只留在泛化叙述/日志消息里（R9 结论互证）。

## 3. 证据包 / omissions / residual
- **证据**：`tools/install_memory_forensics_r14.py`、`r14_install_result.json`、`tools/headroom_r14_compare.py`、`r14_headroom_compare.json`、源码行号（compress.py:118-120 / content_detector.py:210-262 / anchor_selector.py:86-102）；py_compile 全 PASS；最终读回核验 7/7 全绿。
- **omissions**：①本轮未调网关做语义判定（用户要求零算力，实验纯确定性）；②未实跑 memory-forensics 技能触发一次真实取证任务（缺 RAM dump 样本）；③未重判 R11 遗留 2 个 429 ERR。
- **residual**：①`firmware-pentest`（真姐妹里唯一真增量）仍缺 `precedent-pentest.md` 依赖未装；②`ctf-pwn` 1.15MB / 43 篇 writeups 的裁剪方案待用户明确；③两个 `user-invocable:false` 技能即使装了也需按名/总控加载。

## 4. 全程零算力核对
网关 checkin.log 14 时段 0 条新调用；无 WB 内置模型/WebSearch/子 agent 调用；headroom 走本地 venv + 离线标志；安装走 GitHub Data API（token 仅用于读公开仓库）。
