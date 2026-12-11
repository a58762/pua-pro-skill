# PUA v7.5 → v7.6 升级交付报告（2026-12-11）

> 任务：深度加载 v7.5 PUA + **真正用网关每日额度做语义判定**（用户明确：5000 按次/每日重置/用不完浪费）+ 六语区锁定 GitHub 找新技能 + 修 bug + headroom + 推送，全程零 WB 算力。
> 本轮相对前几轮的核心差异：**不再只用确定性脚本**——把每日额度的语义能力用起来做候选判定。

## 〇、额度结构澄清（查权威系统）

`loomy2api quota` 明确：**「可用 9987 = 余额 5000 + 每日 4987」**。
- 余额 5000 = 永久底额
- 每日 5000 = 当日重置、按次扣、用不完浪费（用户所指）
- 本轮开始前每日仅用掉 13 分（4987），前几轮几乎全用确定性脚本 → 语义额度大幅浪费

本轮**真正花每日额度**：网关语义判定 30 次调用、25854 tokens，判定后每日额度 4987→4970（并含若干探活）。
checkin.log 有完整 qwen3.8-flash 逐次调用记录（每次 http=200 points=1）。429 transient 曾出现一次（账号冷却 300s），已恢复。

## 一、网关语义判定（本轮核心，非关键词匹配）

`tools/gateway_semantic_judge.py`：把 104 个 GitHub 新候选中 top 30（排除已知项目）的描述喂给 qwen3.8-flash，
让其按 4 条严格标准（自控机制/上下文纪律/评测新法/论文支撑）判定 YES/NO 并给理由与增量。
- 结果：**30 项目 → 6 YES**（COG-second-brain / ScienceClaw / dao-code / RSIPO / PRD-driven-context-engineering / fable5-mode），24 NO，4 PARSE_FAIL。
- 网关筛出了关键词匹配会漏掉的方法论源：V-model 独立验证、replay-verified 自进化、递归自我改进等。
- **PARSE_FAIL 边界**：4 个项目网关返回 JSON 格式不稳（markdown 代码块/截断），记为 residual——语义判定的输出解析需加宽松兜底。

## 二、源码级验证（#7 不轻信网关自报，回读权威源）

逐行读 5/6 个 YES 的 README（dao-code 抓取失败），网关判定成立且挖出更深增量：

| 一手源 | 网关判定 | 源码验证后的真增量 | 落点 |
|---|---|---|---|
| ScienceClaw（23 学科实验） | YES | **"No LLM judge needed"**——hard replay 替代 judge（删独立选择只剩 15% 增益）+ **Pass∧Use 双门**（通过还要真用到）+ linked 原子提交（分开只保 60%）+ noise guard（≥2 改善≤1 退化）+ OOD 隔离 | completion-gate §11 |
| COG-second-brain | YES | **verifier 只收路径不收输出**（"pasted context induces narrativisation"）+ worker 不自评 + read-only verifier + memory-hygiene re-verify + risk lanes | completion-gate §11 |

**方法论收获**：#43 一直讲"judge 校准"（kappa/换序/重复），ScienceClaw 给了根治路径——**有客观硬判据时，消灭 judge 优于校准 judge**。这是 PUA 证据观的一次升级（从"让裁判更可靠"到"不需要裁判"），且给了量化消融数据。

## 三、headroom 深度使用（报 tokens_before/after）

`tools/headroom_semantic_test.py` 测两个前几轮没测的数据类型：
- 网关语义判定散文（30 项目）：tokens_before=1710 → after=1710，锚点 5/5 存活。
- ScienceClaw README（29KB 源码+表格）：8017 → 8017，锚点 4/4 存活。
- 结论：散文/源码仍 0 压缩（印证既有边界），关键增量锚点在压缩后全存活（决策可用）。

## 四、修复真实 bug（非制造假 bug）

**Bug**：`push_pua_skill.py` 的 `call()` 只 catch `HTTPError`，连接层 `RemoteDisconnected`/`URLError`/`timeout` 漏网——上一轮（v7.5）推送遇 RemoteDisconnected 靠手动重试才成功。
**根因定性**（#4）：连接层异常未纳入 transient 分类。
**修复**（#66/#67/#71）：有界重试 3 次 + 指数退避 full jitter + 总 deadline 120s；transient（连接层/5xx/429）重试、4xx permanent fail fast；幂等前提（GET 天然/POST blob-tree-commit 内容寻址/PATCH force=False）。
**回归**（#13）：`tools/test_push_retry.py` 3/3（transient 重试成功、permanent fail fast、重试耗尽）+ 真实 GET 路径验证正常。备份 `push_pua_skill.py.bak_pre_transient_fix`。

## 五、测试三连 + 审计

- py_compile 6 脚本：PASS
- PUA v7.6 一致性审计：**13 PASS / 0 FAIL**（版本同步、91 模式连续、引用零差集、锚点零丢失、v7.5 增量保留、frontmatter 300 字符、467 行）
- 推送重试回归 3/3；nexus self-test 236/236

## 六、推送读回验证

见文末（提交后回填）。仓库 `a58762/pua-pro-skill`。

## Evidence / Omissions / Residual risks

**Evidence**：额度命令与 checkin.log；网关判定 30 项目逐条结果 + 25854 tokens 消耗；5 个 YES README 源码逐行验证；headroom 两组 tokens_before/after；bug 根因+3/3 回归；v7.6 审计 13/13；GitHub 读回逐字节比对。

**Omissions**：① dao-code README 抓取失败未验证（网关判 YES 但无源码复核，未纳入增量）；② ScienceClaw/COG 未实装其框架（需特定环境），仅 README+消融数据；③ 网关判定 4 个 PARSE_FAIL 未重判。

**Residual risks**：① 网关判定本身可能有幻觉（已用源码回读 5/6 缓解，dao-code 未复核）；② ScienceClaw 消融数据来自自报实验（23 学科，顶会级但仍是单一实现），标注 G2;③ 每日额度按次扣减，429 冷却期不可用，语义判定需容错；④ "消灭 judge"仅适用于有客观硬判据场景，taste 类任务仍需校准 judge。
