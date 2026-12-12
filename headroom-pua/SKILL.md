---
name: headroom-pua
description: "压缩 LLM 上下文而不丢决策锚点(自研实战纪律版)。Use when: 工具输出/日志/JSON/检索结果太大撑爆上下文、要省 token 成本、要判断 headroom 会不会压掉关键标识符、压缩后验证锚点存活。Triggers on: 压缩、省token、上下文超限、锚点丢失、headroom、压缩率、标识符被抹。能力: 三道门判据、内容类型竞争、敏感度分层、锚点保全实操、压后双测、源码因果。"
metadata:
  version: "v1.0-pua"
  author: "self-evolved"
  spec: "agentskills.io"
---

# headroom 压缩实战纪律（PUA 自研版，非 upstream 产品文档）

> 定位：本技能不讲"怎么 pip install headroom"，讲**什么时候它会把决策依赖的东西压没，以及怎么防**。
> 产品 API 见 upstream `headroom` 技能；本技能是 PUA 在 9 轮对照实验 + 逐行读 0.46.0 源码后蒸馏的**判据层**。
> 单一事实源：核心判据只在本文件；源码行号/实验数据下沉 `references/source-causal.md`。

## 一、核心判据：压不压由「内容类型 + 工具名 + 锚点策略」决定，不由长度决定

**这是本技能最重要的一条，先记住它再读其余。**

- ❌ 错误直觉："内容长就压、短就不压""超过 120 行就压"——**已实测证伪**（行数阈值只是某次数据巧合）。
- ✅ 真实机制：headroom 先 `detect_content_type` 按固定顺序识别内容类型，再看工具名走哪条通道，最后按锚点策略决定保头/保尾/均布。
- **实操推论**：判断"这段会不会被压"，问自己两句就够了——**它会被 detect 成什么类型？走哪个工具名？** 不要看字节数。

## 二、敏感度分层（PUA §九 同款三层，直接映射到 headroom）

| 层 | 内容 | headroom 行为 | 你要做什么 |
|---|---|---|---|
| **Exact** | 项目全名/API 标识符/verdict/证据路径/硬数字 | 一旦进日志类消息**整条可能被抹** | 放结构化清单/表格、或单独一条消息，**绝不进日志消息** |
| **Disposable** | 论证铺陈/同义反复/历史叙述 | 该压，压了无损 | 放心让它压 |
| **Mixed** | 性原理/案例正文 | 结构性正文通常整条 SKIP（saved=0） | 压后**双测**：当前题 + 后续题都能靠它 |

> ⚠️ **别以为"表格/结构化就绝对安全"（R16 实测修正）**：markdown 表格 / CSV 会被 detect 成 `tabular`，
> 走 **SmartCrusher（lossless-first + lossy CCR, compress.py:468）**——**它也会压**（实测 markdown 表格
> +logs 路由 saved=685）。所以"结构化=不压"只在**结构化 markdown 正文（SKILL 类）**成立；**数据表会压**。
> 要保表里的精确值，同样靠"单独一条消息 + 压后验锚点"，不能靠"它是表格"。

## 三、"丢锚点"的第一反应：先查测试脚本，不是改工具（#4 已二次实证）

R14 首轮报 4 处"锚点丢失"，逐字读回原文**全是测试脚本自己的 bug**：
- `chain of custody` 实为 `Chain of custody`（大小写）
- `profile` 原文压根没有（Volatility 3 无此概念，是 v2 的臆造词）
- `hash-lock` 字面不在输入 JSON 里（写在脚本注释）
- D3 场景锚点根本没写进输入（无效场景，违反弱断言纪律）

**纪律**：报"丢锚点"前必须做三件事——① 锚点是一手源**逐字存在**的字面（先 grep 确认）；② `assert 锚点 in 输入` 保证它真在待压内容里；③ py_compile 语法门后再重跑。三者齐全还丢，才可能是工具问题。

## 四、压后双测（PUA §九 压缩后双测，落到 headroom）

1. **当前题**：压缩后当前任务的答案是否仍正确（锚点在不在输出里）。
2. **后续题**：压缩过的内容能否支撑**下一个**依赖它的任务（v7.0 A/B 证明：单次答对不算验收）。
3. **报 token 绝对值 + 锚点存活数，不报压缩率百分比**（#9）——13586→187 的超高压缩率恰恰是高风险（压掉了 KEY）。

## 五、工具选择：先查有没有确定性接口，别写自定义截断器

- Python 进程内：`from headroom import compress`（无网络、无 key、无模型下载）。
- CLI 侧：`headroom inspect`（原始 vs 压缩对照）、`headroom evals probes`（离线留存探针）、`headroom savings`（累计节省）。
- **优先用官方压缩器而非自己写 head/tail 截断**：它保错误行/栈/首尾项/离群点，且原始内容本地缓存可逆。
- 离线/CI：设 `HEADROOM_OFFLINE=1` + 预热 `TIKTOKEN_CACHE_DIR`（避免首次 tiktoken 下载 stall）。

## 六、源码因果链（摘要，细节见 references/source-causal.md）

三道门串联，缺一不压：
1. **内容类型检测**（`content_detector.py`）：json→diff→html→git→search→log→tabular→config→code 顺序，log 只看前 200 行，conf=0.3+占比×0.5。
2. **通道与保护**（`compress.py`）：JSON/log/text 载荷**不受** `protect_recent` 保护，会进压缩。
3. **锚点策略**（`anchor_selector.py`）：LOGS=BACK_HEAVY（保尾）→ logs 压缩率高，但**尾部幸存≠可依赖**。

## 七、交叉引用

- PUA 主契约：`pua-pro-plus` §九（压缩敏感度分层/压缩后双测/在线门控）+ `references/context-heatmap.md` §6–§13。
- 本技能与 `context-heatmap.md §13` 是同一事实源的两种视角：§13 是完整因果链，这里是**可操作判据**。
