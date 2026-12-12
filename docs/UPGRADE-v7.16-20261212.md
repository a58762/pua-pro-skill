# PUA v7.16-contract 升级报告（R17，第 10 轮 harness 专题）

> 零 WB 算力：检索走 GitHub Data API，语义判定走本地网关 GLM-5.3-Flash，压缩实验跑本地 headroom 0.46.0。

## 一、结果

| 项 | 结果 |
|---|---|
| PUA | v7.15 → **v7.16-contract**（SKILL.md 66386B → 73758B） |
| 91 模式 | 标题逐字不变，只对 #41/#58/#65/#81 行尾追加（脚本校验） |
| headroom-pua | v1.0 → **v2.0-pua**，新增 `tools/predict.py` |
| 推送 | `a58762/pua-pro-skill` main = `29bfb461193b`，读回 8 项通过 |
| 语义判定 | 76 候选：YES 3 / NO 72 / ERR 1（ERR 不计 NO、不剔除） |

## 二、检索

- find-skills：19 个查询词 → 83 个唯一技能（`tools/find_r17_harness.sh`）
- GitHub 六语区（中/英/日/俄/德/韩）：30 查询 → 187 个新候选，排除前 9 轮 666 已知（`tools/gh_round10_hunt.py`）
- 合并后取 top 76 交 GLM-5.3 判定（降级链 qwen3.8-flash → spark-x → Kimi-k2.6；实际 60/4/3/8 条）

**"harness"同名异义**：find-skills 里 installs 最高的相关技能 `trailofbits/skills@harness-writing` 是**模糊测试 harness**（`LLVMFuzzerTestOneInput`），不是 agent harness。按 installs 排序会选错。

## 三、PUA v7.16 落地的六块（均为一手源逐行读后定性）

| # | 增量 | 一手源 | 落点 |
|---|---|---|---|
| 1 | 技能拆分决策：触发只由 description 定；默认不拆；加载率 <20% 内联 / 20–80% 甜点 / >80% 提升；架构 eval ≠ 输出 eval | samber@skill-progressive-disclosure-design | skill-engineering §2h、#41 |
| 2 | 上下文金丝雀；压缩时机表（阶段边界压，压缩前落盘）；headroom 有损/无损两模式；常驻上下文预算 | context-canary、strategic-compact、context-budget | context-heatmap §14、#65、§六 |
| 3 | 会话诊断证据纪律：无 `path:line` 无发现；抱怨不是问题陈述；诊断者不开处方 | obra@diagnosing-superpowers | causal-debugging §6、#81 |
| 4 | 仓内 harness 六件套；新奖励黑客"改写清单掩盖未完成" | github@harness-engineering | self-evolution §9、#58 |
| 5 | fail-to-pass 契约；未评分不计零 | Tracely-ai、mirobody-eval | self-evolution §10 |
| 6 | 两个真 bug 修复（见下） | 本轮实测 | — |

判定 YES 的第三项 `parcadei/Continuous-Claude-v3` 读源后定性为**非增量**（ledger/handoff = SESSION-STATE 与断点恢复的 YAML 变体），未落条目。

## 四、修掉的两个 bug

1. **一手源抓取卡死十余分钟**：urllib 读 >600KB 的 GitHub tree 响应抛 `IncompleteRead`，旧 `call()` 把它当瞬态错误静默重试 3×30s。→ 改 `curl --compressed -m 60` 子进程。
2. **headroom-pua v1.0 判据是错的**：v1.0 写"CSV 会压""锚点存活靠 BACK_HEAVY 保尾"。实测 CSV saved=0%；锚点存活是因为 JSON 走无损通道。→ v2.0 重写 + `predict.py --selftest` 40/40。

新增 `scripts/checklist_guard.py`：完成清单开工即记 hash，收尾比对，防"改写清单掩盖未完成"。

## 五、如实标注的 residual

- **回归用例的 RED 未取到**：两个 bug 的回归测试都是修复后写的，修复前版本没留档。按本轮刚写入的 fail-to-pass 契约，它们只证明"修后 GREEN"，不证明"能抓到原 bug"。
- `HEADROOM_PROTECT_READS=1` 未观察到起效样本；cat 源码场景两种设置均 saved=0，区分不出。
- ERR 1 条：`redis/agent-skills@add-context-gateway` 判定失败，未评估。
- github@harness-engineering 转述的 $9 / $200 数字为二手，不作锚点。

## 六、推送过程中的事故与修复

三次提交，后两次是修我自己的错：

| commit | 性质 | 说明 |
|---|---|---|
| `c50234ef5182` | 错误 | 把 v7.16 放进了 `pua-pro-plus/` 子目录，仓库根 SKILL.md 仍是 v7.15 |
| `13c642b2e580` | 部分修复 | v7.16 写回根布局，但旁支目录没删掉 |
| `f01f63d8ae77` | 完成 | 旁支 41 个文件显式删除，读回 8 项通过 |
| `ab8a67d0af91` / `29bfb461193b` | 补推 | 读回证据与本文档；最终 main = `29bfb461193b`，95 个 blob |

两个根因：①没先看旧暂存目录的布局就自定前缀；②以为 `base_tree` + 不列出文件等于删除——GitHub Data API 会继承未列出条目，删除必须显式传 `sha: None`。第一次读回发现"回执说删了 41 个、实际一个没丢"就是这个原因。
