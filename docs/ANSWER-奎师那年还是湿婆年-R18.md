# "今年是奎师那年还是湿婆年？"—— 零算力深度检索定性 + 新技能压缩实测

> 2026-12-12 · PUA v7.16 · 网关 GLM-5.3 算力（WB 零算力）· deep-search-nexus 零额度

## 直接回答

**都不是。** "奎师那年""湿婆年"不是印度历法里的正规年份名——60 年循环（Samvatsara）的 60 个年名里既没有 Krishna（奎师那）也没有 Shiva（湿婆）。这是网络梗、误传或某部作品的设定，不是正统纪年。

按印度历法，公历 **2026-2027 年是 Parabhava（帕罗巴瓦）年**。

## 怎么定性的（不靠印象，靠一手源）

| 步骤 | 做法 | 结果 |
|---|---|---|
| 1 定性技术失败 | 维基直连超时、Britannica 403 → 定性为环境限制，不是"概念不存在"的证据，换通道 | 未把网络问题当结论 |
| 2 网关生成查询词 | GLM-5.3 生成英/印地/德/俄/日/中六语区地道检索词 | 12 条本地化查询 |
| 3 多语种穷尽检索 | nexus 零额度，16 查询（含年名列表专项） | 287 条线索，六语区通道全通 |
| 4 一手源核对 | 抓到 60 Samvatsara 年名列表全文并提取全部 60 个 | 无 Krishna、无 Shiva |
| 5 算年名 | 双锚点：2016-17=Durmukhi(30)、2017-18=Hevilambi(31) → 2026-27=第40位 Parabhava | 两个独立锚点算出同一结果 |
| 6 交叉验证 | mypanchang.com、vistaranainfo.com、onlinejyotish.com 独立命中 | 均写 2026 = Parabhava |

**被推翻的模型自报**：网关一度说 2026 是 Vyaya / Ishvara（第20/11位），#23 读回一手源后推翻为 Parabhava。这正是"模型说的不算，读回权威源才算"。

> 那 60 个年名是 Prabhava、Vibhava、Shukla … Durmukhi、Hevilambi、Vishvavasu、Parabhava … Akshaya，全是梵文词，没有一位以神名命名。文中唯一的 "Shiva Krishna" 是一位留言者的用户名，不是年名。

## 新技能压缩实测（headroom-pua v2.0）

用本次检索的真实语料跑 9 场景对照，**predict.py 判据 9/9 全对**，token 绝对值如下：

| 场景 | 检测类型 | 有损 tok / saved / 锚点 | 无损模式 |
|---|---|---|---|
| nexus 裸 URL 列表 | text | 516→516 / 0% / 3/3 | 0% |
| `path:line:` 检索结果 | search | 696→696 / 0% / 3/3 | 0% |
| 60 年名 markdown 表 | tabular | 517→383 / **25.9% / 3/3 值全活** | 回退原文(reverted=1) |
| Exact 锚点清单 | text | 104→104 / 0% / 3/3 | 0% |
| 锚点+URL 混一条 | text | 592→592 / 0% / 2/2 | 0% |

**反直觉结论**：这批"检索结果"其实一个都不压——因为 detector 把裸 URL 判成 text、把 path:line 清单判成 search，都走 passthrough。"检索结果一定会压丢锚点"是过宽的印象，v2.0 判据按真实 detector 走，没按印象走。

**第三次应验"丢锚点先查脚本"**：中途两次报"锚点 0/3"，原因是 markdown 表压缩后从 `| 40 | Parabhava |` 变成 `40,Parabhava`，我脚本的锚点带了 `|` 分隔符；还有一次锚点行号写 120 但切片只有 60 行。改成纯值锚点后全部 3/3。这是技能里写死的教训第一次在真实任务里连续生效。

## 验证与残留

- 测试：py_compile 全过 · 回归 4/4 · predict selftest 40/40
- 新证据已写入 `headroom-pua/references/source-causal.md §11`，备份在 `/root/.pua-archive/headroom-pua-before-r18/`
- 残留：维基/Britannica 正文直连不可达，定性靠搜索摘要 + 可达一手站交叉；网关第二次调用返回空内容（已知问题）；§11 改动尚未推送到仓库。
