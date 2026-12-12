# headroom 压缩源码因果链与实验数据（按需加载）

> 来源：headroom 0.46.0 源码逐行读（R14，2026-12-12）+ 9 轮对照实验（R6–R14）。
> 本文件是 `SKILL.md` §六 的展开；主判据不在这里重复（单一事实源在 SKILL.md）。

## 1. 三道门串联（缺一不压）

### 门 1：内容类型检测 `headroom/transforms/content_detector.py`（第 210–262 行）
`detect_content_type(content)` 按固定顺序试判，先命中且过阈值者定类型：
```
json → diff(≥0.7) → html(≥0.7) → git_status → search(≥0.6) → log(≥0.5)
→ tabular(≥0.6) → structured_config(≥0.6) → code(≥0.5) → fixed_width
```
- `log` 检测**只看前 200 行**；confidence = `0.3 + (log行/非空行)×0.5 + error行×0.05`。
- ⇒ 结构化前缀会**稀释 log 占比**，使 conf 跌破 0.5，类型从 log 翻到 tabular → 不压。这解释"120/121 行"翻转（v7.9 以为是行数阈值，v7.10 源码证伪为内容类型竞争）。

### 门 2：通道与保护 `headroom/compress.py`（第 118–120 行）
源码注释原文：
> "Applies only to content detected as source code; **JSON, log and text tool payloads are not shielded by it**."
- `protect_recent` 只保护被识别为 **code** 的近期消息；JSON/log/text 载荷照样进压缩。
- ⇒ 同一份 JSON，`read_file` 下可能不压、`logs` 下压，差异来自类型检测+通道，不是内容本身。

### 门 3：锚点策略 `headroom/transforms/anchor_selector.py`（第 84–115 行）
```
DataPattern: SEARCH_RESULTS / LOGS / TIME_SERIES / GENERIC
AnchorStrategy: FRONT_HEAVY(search) / BACK_HEAVY(logs) / BALANCED(time)
```
- `LOGS → BACK_HEAVY`：保尾部最近条目。故日志类压缩率高，尾部标识符可能幸存，但**前缀/中部照样丢**，不能依赖"放尾部就安全"。
- 低于 token 阈值不切分时用 fallback 策略。

### 门 3.5：tabular 走 SmartCrusher 也会压（R16 实测修正）
`compress.py:468` 提及"the tabular compressor (CSV → SmartCrusher, lossless-first + lossy CCR)"。
⇒ **markdown 表格 / CSV 会被 detect 成 tabular 并进入 SmartCrusher 压缩**，与工具名无关。
R16 实测：markdown 表格 + logs 路由 saved=685（**证伪"tabular 不压"**）；但 markdown 表格 + read_file 路由 saved=0。
⇒ **tabular 压缩需"是表格 AND 日志类工具名(logs/bash)"两个条件同时成立**，read_file 下表格不压。
区分：结构化 **markdown 正文（SKILL 类，非表格）** 检测为 tabular/code 但未达压缩阈值 → saved=0；
**数据表格 + logs/bash** 会被 SmartCrusher 压。故"表格=安全"是错的，数据表里的精确值同样要"会压的情形单独成消息 + 压后验锚点"。
**判据修正轨迹（技能自证价值）**：v1.0 判据 80%（tabular 当不压）→ 修正"tabular 会压"→ 100% 回测但 markdown表格+read_file 仍误判 → 再修正"tabular 需 logs/bash 工具名"→ **未见场景 5/5 全中**。

## 4b. 判据可执行化（R16 `tools/r16_skill_diff.py`）
```
pred_will_compress(content, tool):
  json 且 tool∈{logs,bash}        → 压
  markdown表格/CSV 且 tool∈{logs,bash} → 压（SmartCrusher）
  其余                              → 不压
```
该函数在 R14 真实 13 场景回测 100%、R16 未见 5 场景 100%。这是"技能判据可被外部复核"的可执行证据（PUA #23）。

## 2. 14 场景对照实验（R14，零算力，报 token 绝对值）

| 组 | 内容 | 工具 | before→after | saved | 锚点 |
|---|---|---|---|---|---|
| A1 | memory-forensics SKILL 8426B | read_file | 2206→2206 | 0 | 8/8 |
| A2 | 同 A1 | logs | 2205→2205 | 0 | 8/8 |
| A3 | details.md 2719B | read_file | 735→735 | 0 | 4/4 |
| A4 | SKILL+details 合并 | read_file | 2901→2901 | 0 | 8/8 |
| B1 | ctf-pwn 散文 20918B | read_file | 5349→5349 | 0 | 8/8 |
| B2 | 同 B1 | logs | 5348→5348 | 0 | 8/8 |
| B3 | 同 B1 | bash | 5348→5348 | 0 | 8/8 |
| C1 | eval JSON 5672B | read_file | 2435→2435 | 0 | 8/8 |
| **C2** | **同 C1** | **logs** | **2434→1856** | **578 (23.7%)** | **8/8** |
| D1 | 锚点=结构化清单 | read_file | 100→100 | 0 | 8/8 |
| D2 | 散文+清单 | read_file | 381→381 | 0 | 8/8 |
| D3 | 锚点埋进长散文 | read_file | 691→691 | 0 | 8/8 |
| D4 | 同 D3 | logs | 690→690 | 0 | 8/8 |

**12/13 saved=0**：结构化一手源正文（8426B 与 20918B 同样）被整条 SKIP 逐字节保全。唯一压了的 C2 是"eval JSON + logs 路由"，且锚点仍 8/8（BACK_HEAVY 保尾生效）。

## 3. 早期轮次的关键实验（互证）
- **R6**：纯候选清单 0% 压、URL 48/48 存活；混入 600 行规整 INFO 后 99% 压、URL **0/48 全丢**——压缩粒度是整条 tool message，少量规整日志连带污染整段。
- **R11**：固定 log 150 行，结构化前缀 120 行 conf=0.50 压 / 121 行跌破→tabular 不压，翻转点精确复现。
- **R11 窗口饱和**：结构化前缀 ≥200 行占满 log 检测窗口（前 200 行）→ 后接 log 再多也不识别 → 整段不压 → 锚点 10/10 全保。
- **R12 多消息序列**：3 条纯日志 13586→187 锚点 0/3 存活；3 条结构化清单 3371→3371 锚点 10/10；混合序列日志 KEY 全丢、清单锚点全保。⇒ 标识符绝不进日志消息，压后跨全部消息验锚点。

## 4. R14 五个假警报（#4 二次实证）
| 现象 | 真因 |
|---|---|
| `chain of custody` 丢 | 原文 `Chain of custody` 大小写 |
| `profile` 丢 | 原文没有（Volatility 3 无 profile，是 v2 概念） |
| `hash-lock` 丢 | 字面不在 eval JSON 输入（写在脚本注释） |
| D3 纯散文 0/8 | 锚点没写进输入，无效场景 |
| C2 saved 23.7% | 真差异，非 bug——源码级因果已查实 |

结论：**"丢锚点"先查测试脚本与输入构造，不先怀疑工具或改契约。**
