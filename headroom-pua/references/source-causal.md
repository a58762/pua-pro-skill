# headroom 压缩源码因果链与实验数据（按需加载）

> 来源：headroom 0.46.0 源码逐行读（R14/R17，2026-12-12）+ 11 轮对照实验（R6–R17）。
> 本文件是 `SKILL.md` §九 的展开；主判据不在这里重复（单一事实源在 SKILL.md，可执行版在 `tools/predict.py`）。

## 0. R17 新发现（先读这节，它修正了 §3.5/§4b 的 v1.0 说法）

### 0.1 模式：默认有损 vs `mode="agent"` 无损（`compress.py:165-182, 273-279, 410`）
源码注释要点：`"agent"` = Lossless densification only — no CCR/removal, no ML text compression — so it is deterministic and prompt-cache-safe；any message that cannot be proven to round-trip is reverted to its original。`mode="agent"` 时强制 `cfg.verify_lossless = True`、`cfg.kompress_model = "disabled"`。

实测（同输入，token 绝对值）：

| 场景 | 默认 before→after (saved) | 默认锚点 | agent before→after (saved) | agent 锚点 | reverted |
|---|---|---|---|---|---|
| eval JSON × logs | 2427→1849 (578, 23.8%) | 6/6 | 2427→2427 (0) | 6/6 | 1 |
| CSV × logs | 3915→3915 (0) | 5/5 | 3915→3915 (0) | 5/5 | 0 |
| 规整日志 × logs | 7169→70 (7099, 99.0%) | **0/3** | 7169→7169 (0) | 3/3 | 1 |
| unified diff × logs | 4212→4212 (0) | 3/3 | 4212→4212 (0) | 3/3 | 0 |

⇒ 无损模式在本批输入上**基本不省**，它的价值是「保证不丢」而非「省 token」。

### 0.2 读保护 `HEADROOM_PROTECT_READS`（`content_router.py:710, 1986-2023`）
- 默认 `"0"` 关闭。开启后机制是 **protect by default, release only DATA**：`_read_output_should_be_protected` 在检测失败时保守保护（返回 True），仅 `_RELEASABLE_READ_TYPES`（JSON/SEARCH/BUILD/GIT_DIFF/HTML/TABULAR）放行，`format == "fixed_width"` 一律保护。
- 实测：`cat` 日志 7178→79（98.9%）锚点 0/3、`grep` 输出 5565→859（84.6%）锚点 0/3，**PROTECT_READS=0 与 =1 数值逐项完全相同**（属可释放 DATA）。
- `cat` 源码（内容×3）两种设置下均 saved=0——该场景**区分不出**读保护是否生效，不作为证据（如实记录：未观察到保护起效的样本，仅源码定性）。
- 单独调用验证：`_is_read_command('cat /tmp/app.log')` 返回 True、`_read_output_should_be_protected(源码)` 返回 True。

### 0.3 路由矩阵（默认模式，5 类型 × 4 工具名 = 20 条，`/workspace/tools/headroom_r17_matrix.py`）

| 内容 | 检测类型(format) | read_file | logs | bash | unknown_tool | 锚点 |
|---|---|---|---|---|---|---|
| CSV 220 行 | tabular(csv) | 0 | 0 | 0 | 0 | 2/2 |
| markdown 表 220 行 | tabular | 0 | 440 (14.4%) | 440 (14.4%) | 440 (14.4%) | 2/2 |
| JSON 数组 150 项 | json_array | 0 | 1789 (47.3%) | 1789 (47.3%) | 1789 (47.3%) | 3/3 |
| YAML 120 段 | structured_config | 0 | 0 | 0 | 0 | 2/2 |
| Python 90 函数 | source_code | 0 | 0 | 0 | 0 | 2/2 |

补测（`/workspace/tools/headroom_r17_compare.py` 组3）：diff 三路由均 0（锚点 3/3）；HTML 三路由均 0（3/3）；检索结果 read_file=0，logs/bash=4706 (84.8%) **锚点 0/3**。

**工具排除集**（`config.py:242` DEFAULT_EXCLUDE / `:302` VERBATIM / `:350` BYTE_EXACT）：Read/read/read_file/view/Glob/grep/Grep/Write/Edit/Skill/WebFetch/WebSearch/headroom_retrieve/caveman_retrieve 等。`config.py:355-364` 注释记录了一个反直觉坑：**把读工具加进 EXCLUDE 反而可能让它进「排除工具折叠」通道被改写**，保护读工具要「排除有损路径 + 不进折叠」两半都做。

### 0.4 v1.0 判据被修正的地方（判据修正轨迹，技能自证价值）
1. v1.0 写「markdown 表格 / CSV 会压」→ **CSV 实测不压**，只有 markdown 表压。
2. v1.0 写 C2「BACK_HEAVY 保尾生效」所以锚点存活 → 更准确的因果是 **JSON 走 lossless-first（值还在）**；BACK_HEAVY 只管日志类，而日志类标识符实测**全丢**。
3. v1.0 未覆盖 search/diff/html → 现已实测：search 走 logs/bash **丢标识符**，diff/html 不压。
4. R17 测试脚本自身又出一处锚点字面错（`port-8077` vs 原文 `port: 8077`），被 `assert` 拦下——第三次实证「丢锚点先查测试脚本」。

`tools/predict.py --selftest`：40/40（headroom 原生检测）；headroom 不可导入时降级引擎 37/40 并显式标注 `engine=degraded`。

### 0.5 抓取通道 bug（影响「拿一手源」这件事本身）
`urllib` 读 >600KB 的 GitHub tree 响应抛 `IncompleteRead`，旧脚本当瞬态异常静默重试 3×(30s 超时)→单仓卡死数分钟；限流正常（core 4947）。改 `curl --compressed` 后 2426 entries 的 tree 一次成功。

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

### 门 3.5：tabular 走 SmartCrusher 也会压（R16 实测修正；**R17 再修正：CSV 不压，见 §0.3/§0.4**）
`compress.py:468` 提及"the tabular compressor (CSV → SmartCrusher, lossless-first + lossy CCR)"。
⇒ **markdown 表格 / CSV 会被 detect 成 tabular 并进入 SmartCrusher 压缩**，与工具名无关。
R16 实测：markdown 表格 + logs 路由 saved=685（**证伪"tabular 不压"**）；但 markdown 表格 + read_file 路由 saved=0。
⇒ **tabular 压缩需"是表格 AND 日志类工具名(logs/bash)"两个条件同时成立**，read_file 下表格不压。
区分：结构化 **markdown 正文（SKILL 类，非表格）** 检测为 tabular/code 但未达压缩阈值 → saved=0；
**数据表格 + logs/bash** 会被 SmartCrusher 压。故"表格=安全"是错的，数据表里的精确值同样要"会压的情形单独成消息 + 压后验锚点"。
**判据修正轨迹（技能自证价值）**：v1.0 判据 80%（tabular 当不压）→ 修正"tabular 会压"→ 100% 回测但 markdown表格+read_file 仍误判 → 再修正"tabular 需 logs/bash 工具名"→ **未见场景 5/5 全中**。

## 4b. 判据可执行化（R16 `tools/r16_skill_diff.py`；**已被 R17 `tools/predict.py` 取代，见 §0.4**）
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

## §11 R18 真实语料复验 v2.0 判据（2026-12-12，"奎师那年/湿婆年"检索任务；零算力）

用途：v2.0 的 predict.py 判据在 R17 是用合成语料标定的；R18 用一次真实检索任务的语料复验，**判据 9/9 全对**（`tools/headroom_r18_test.py`，数据 `/workspace/r18_headroom_result.json`）。

| 场景 | detector 类型 | 有损 tok→tok / saved / 锚点 | 无损 tok→tok / saved / 锚点 | predict 预测 |
|---|---|---|---|---|
| nexus 裸 URL 列表（36 行） | text conf=0.50 | 516→516 / 0% / 3/3 | 516→516 / 0% / 3/3 lossless=True | skip ✅ |
| `path:line: url` 检索结果（60 行） | search conf=1.00 | 696→696 / 0% / 3/3 | 696→696 / 0% / 3/3 | skip ✅ |
| 60 行 markdown 表（本轮一手源） | tabular conf=0.95 | 517→383 / **25.9% / 3/3** | 517→517 / 0% / 0/3 reverted=1 | lossless 值全活 ✅ |
| Exact 锚点清单单独成消息 | text conf=0.50 | 104→104 / 0% / 3/3 | 104→104 / 0% / 3/3 | skip ✅ |
| 锚点+URL 混一条 | text conf=0.50 | 592→592 / 0% / 2/2 | 592→592 / 0% / 2/2 | skip ✅ |

**反直觉但已实测确认**：
1. **裸 URL 列表和 `path:line:` 检索结果都不压**（saved=0%）——R17 路由表说"grep 检索结果压 84.6%"成立的前提是**真实 grep 输出格式**；nexus 这种一行一个 `https://...` 的清单 detector 判 text、判 search 都 passthrough。所以"检索结果一定会压丢锚点"是过宽的印象，predict 按 detector 实判而非按印象。
2. **markdown 表走 lossless-first 验证过**：有损模式压 25.9%（md 表→`[60]{位,年名}\n1,Prabhava...` CSV 型），值全在；无损模式 round-trip 证明不了就 reverted=1 回退原文、saved=0%。v2.0 表里"markdown 表 14.4% 全活"方向对，本轮实测到 25.9%（表更规整，压缩更狠）。

**"丢锚点先查脚本"第三次应验（与 R14 port-8077、R17 port:8077 同类）**：
- 第 1、2 次误判：锚点写 `| 40 | Parabhava |` 等带 markdown 分隔符的字面串，压缩后表转 CSV 变成 `40,Parabhava`，字符串匹配失败被误报"锚点 0/3"。
- 第 3 次误判：search 场景锚点写 `results.md:120:`，但切片后只有 60 行，行号不存在。
- 修正：锚点用**压缩后仍稳定的纯值**（`Parabhava`/`30,Durmukhi`）而非带格式分隔符的字面串；引擎输出格式会变（md→CSV），**值不变**。这与 §0.4/§13 的教训是同一条：断言前先确认锚点在输入里、且用压缩不破坏的形态。

**真因源码佐证**：`headroom/transforms/content_router.py:354` 的 tabular descriptor 写 `lossless=False, recoverable=True`，content_types=`text/csv`；`compress.py:491-526` 的 `densify()`=`compress(mode="agent")` 强制 round-trip、不过则回退。所以无损模式 saved=0% 是设计使然，不是失效。
