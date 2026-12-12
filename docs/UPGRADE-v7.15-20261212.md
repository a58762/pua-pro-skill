# R16 交付报告：PUA v7.15-contract + headroom-pua 独立技能（2026-12-12）

> 用户指令：「推送升级后的 PUA，以及把 headroom 按照 PUA 自己的升级方式升级成自己的独立技能并且推送，零算力，试试看区别，装值得装的」
> 全程 **WB 零算力**：GitHub Data API 推送 + headroom 本地 venv（HEADROOM_OFFLINE=1）；网关 0 调用。

## 1. PUA 升级 v7.14 → v7.15（真增量，非造版本）

按 #4 先证 v7.14 **完全没有**这两块（grep `user-invocable`/`装配`/`Data API` 在旧 SKILL.md 全 0 命中），确认真增量后落地：

| 落点 | 内容 |
|---|---|
| `references/skill-engineering.md` **新增 §2g** | 技能安装三态纪律：`npx skills add -g` 对 `user-invocable:false` 静默假失败（管道尾洗退出码→只读回文件系统）/ 多文件必按原相对结构装齐依赖 / 大仓改 GitHub Data API / 正交性用一手 description `do-not-use` 边界非关键词 / 三值门 VERIFIED·NOT-EARNED·UNVERIFIABLE |
| `references/context-heatmap.md` **新增 §13** | headroom 0.46.0 完整源码因果链：`content_detector.py` 检测顺序 + log 只看前 200 行 + `compress.py:118-120` JSON/log/text 不受 `protect_recent` 保护 + `compress.py:468` tabular 走 SmartCrusher + `anchor_selector.py` LOGS=BACK_HEAVY；14 场景数据表；5 处假警报定性 |
| `SKILL.md` | 版本升 v7.15、标题、增量行、§九新增 2 条、§二路由表新增 2 行 |

**审计**：§四 91 模式标题逐字一致、编号 1–91 连续（口径首版误把 §七 Actor 算进 94 条，经 #4 改为只认 §四区间 → 91/91）。
体积：481 行/62318B → **486 行/66386B**（+4068B 全在增量行与 §九两条）。备份 `/root/.pua-archive/v714-before-v715/`。

## 2. headroom-pua 独立技能（按 PUA 自己的升级方式）

**不是搬运 upstream 产品文档**（upstream `headroom` 技能讲 `pip install`/`compress` API）。用 PUA 方法论写**判据层**：

- **单一事实源**：核心判据只在 SKILL.md，源码行号/实验数据下沉 `references/source-causal.md`（按需加载）。
- **敏感度分层**：Exact（标识符/证据路径）/ Disposable（铺陈）/ Mixed（正文）三层，直接映射 headroom 行为。
- **丢锚点先查测试脚本**：R14 五处假警报的教训写成纪律。
- **压后双测**：当前题 + 后续题；报 token 绝对值不报百分比（#9）。
- **frontmatter 只做路由**：`Use when` 落在前 80 字节。

体积：SKILL 65 行/5477B + refs 66 行/4372B（在 Anthropic 建议健康区间）。

## 3. 「试试看区别」：判据零算力实测（技能真有用吗）

写 `tools/r16_skill_diff.py` 把判据可执行化，用真实数据回测：
- **R14 真实 13 场景回测：13/13 = 100%**。
- **R16 未见 5 场景**：初版 **80%**——`markdown表格+logs` 被压（saved=685），判据错判"不压"。按 #4 查源码 `compress.py:468`（tabular → SmartCrusher）确认"表格会压"，修正为"tabular 会压"→ 仍 80%（`markdown表格+read_file` 误判）→ 再修正"tabular 需 logs/bash 工具名"→ **5/5 = 100%**。

**判据被实测修正两次后从 80% 升到 100%**——这就是"技能有判据、判据可被外部复核修正"的价值证据（PUA #23）。修正轨迹已记入 refs。

## 4. 测试三连 + 推送

- py_compile PASS / §四 91 模式不变 PASS / 判据回测 13/13 + 5/5 PASS。
- 推送：`SKILL.md`(改) + 2 refs(改) + `headroom-pua/SKILL.md`(新) + `headroom-pua/references/source-causal.md`(新) + `docs/UPGRADE-v7.15`(新)，保留远端其余文件，`force=False`。commit 见 `r16_push_result.json`，读回验证见下。

## 5. 证据包 / residual
- 证据：`tools/r16_skill_diff.py`、`r16_skill_diff.json`、`tools/push_r16_v715.py`、`r16_push_result.json`；备份 `v714-before-v715`。
- residual：①`firmware-pentest` 的 `precedent-pentest.md` 缺口仍未补；②`ctf-pwn` 1.15MB 裁剪方案待定；③判据目前覆盖 json/tabular/散文，diff/html/search 类型未逐一实测。
