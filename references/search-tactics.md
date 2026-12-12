# 多语种搜索战术手册(search-tactics)

> SKILL.md §四.3 的操作级展开。十轮实战验证(本项目 2026-11 期间)。

## 语区路由矩阵(按故障类型选首发语区)

| 故障类型 | 首发 | 次发 | 理由 |
|---|---|---|---|
| 平台级故障(GH Actions/云服务) | 英(GitHub Community/官方 blog) | 中+俄 | 官方 issue 与社区反馈首发在英文 |
| 学术方法/论文 | 英(arXiv/NeurIPS 解读) | 中(CSDN 落地解读) | 原文英文,中文社区有工程化转译 |
| 工具实战经验 | 英(dev.to/HN/Reddit) | 日(shshell 类教程站)+ 中(CSDN/知乎) | 英语教程质量密度最高 |
| 错误码类(GnuTLS/HTTP) | 英(SO)+ 关键词含错误码原文 | 俄(Хабр)/日( Qiita/Zenn) | 错误码本身无语言,解法散布各区 |
| 编码类 agent 经验 | 英(vibecoderdaily 类) | 多语混合 | 案例不挑语区 |

## 关键词模板

1. **错误码原文先行**:`"GnuTLS recv error (-110)" git push fix`——错误码加引号精确匹配
2. **平台+行为**:`GitHub Actions scheduled workflow delayed skipped trigger`
3. **方法论文**:`agent reliability retries guardrails production lessons`
4. **反向排除**:`workaround without <工具名>`(找绕过工具本身的方案,如
   `git push without git protocol contents API`)
5. **双语混编**:俄语问题可用英语关键词 + 俄语平台名(Хабр телеграм)

## 实战判例(全部命中过关键证据)

| 查询 | 命中 |
|---|---|
| 英:scheduled workflow delayed | GitHub Community #213425/#210888 + devactivity 实测——定性 GH 丢班 |
| 英:`git push without git protocol contents API` | agenshive Git Data API 四连——沙箱同构方案 |
| 英/中/俄三语种并行 GH 丢班 | 多源交叉验证 scheduler best-effort |
| 英:agent reliability 英区六轮 | Reflexion/Anthropic 官方/SRE 体系全谱 |
| 日:リトライ戦略 運用で学んだ | shshell 三类重试分类 |
| 西葡:agentes IA confiabilidad | Islands 四大失败模式 + CARE 透镜 |

## 通道矩阵(搜索之外的并行通道)

| 需求 | 通道 1 | 通道 2 | 通道 3 |
|---|---|---|---|
| git 推送 | git push(PAT URL) | git_data_api_push.py(REST 四连) | SSH over 443(需 scope) |
| GH Release 下载 | ghfast.top(实测 64×) | gh.ddlc.top(31×) | ghproxy.net(2.7×) |
| 文档抓取 | 直连原文 | IMA import_urls 转存 | 全文落盘 /workspace |
| 平台 API | 直接调用 | 查 UA/风控头 | --query 只读降级 |

## 单通道预算纪律

- 同通道无脑重试 >2 次 = 反模式(用户点名批评过的行为)
- 首败 → 换通道前先通道预检(一次性测全部候选连通性)
- sleep 循环等待 = 无效;等外部事件用检查命令,不用重试循环

## 多语种锁 GitHub 的硬边界(对照实验,2026-12-11)

用户要求"多语种锁定 GitHub"时的诚实结论——**GitHub 一手源只能通过英文查询触达,非英语种对 GitHub 无效**:
- **LANG_ENGINE 配置层**:nexus 只给 en/zh 配了 github 通道,ja/ko/de/ru 引擎列表无 github(nexus.py 415-417 行)。曾以为是配置 bug,按 #4 根因定性做对照实验推翻。
- **对照实验(绕过 LANG_ENGINE 直查)**:用 `nexus.py search <原生变体> --channels github --langs {ja,ko,de,ru}` 直连 GitHub API——ja「AIエージェント スキル評価」/ko「AI 에이전트 스킬 평가」/de「AI Agent Fähigkeiten Evaluierung」/ru「оценка навыков AI агента」**全部 0 命中**。根因不是通道配置,是 GitHub 仓库搜索索引对非英文查询无结果。
- **修正动作**:不要给 ja/ko/de/ru 补 github 通道配置(补了也没用,API 返回 0)。正确的多语种分工=**英文查询锁 GitHub 一手源**(实测 45 个一手项目),**非英语种走本土社区**(zh 变体实测 juejin/csdn/segmentfault 等 14 通道真跑,evidence.lang 全 zh)。
- **dogfooding**:本轮用上一轮修复的 `--channels github`(deep 模式已生效)真跑,是 bug 修复的正向验证。
- 对口 PUA #3 多语种穷尽 + #4 根因先于修复:差点误修一个"不是 bug 的 bug",对照实验阻止了无效修改。

## 最高强度检索升级:objective 查询 + 结构化落盘(2026-12-12,R18b find-skills 一手源)
find-skills 多查询实测最强搜索技能:`vercel-labs@find-skills` 4.8M installs(元工具)、`parallel-web@parallel-web-search` 15.7K、`parallel-web@parallel-deep-research` 17K、`affaan-m/ecc@deep-research` 14.4K。读 parallel-web-search 的 SKILL.md 原文(skills.sh 页面可达)提炼可复用方法论,不依赖其付费 CLI:
1. **objective 优先于关键词堆砌**:先用一句自然语言描述"要找什么"(objective),再用关键词补特定面。对照本仓 nexus:以往只丢关键词,应改成"目标句 + 关键词变体"双轨——`nexus deep` 的 intents/variants 参数正是此意,要用满。
2. **结构化落盘**:结果写 JSON,标题/URL/日期/excerpt 分离,便于 follow-up 与交叉核对,不靠上下文一堆裸链接。
3. **强制引用纪律**:每条 claim 带内联链接 + 结尾 Sources 段带 URL 与日期(=#36 验收证据包检索侧变体)。
4. **专域技能**:`jwd83/skills@local-wikipedia-search`、`hugobowne/...@wikipedia-discovery` 专治维基检索。安装走 `npx skills add` 会进交互菜单(加 -g 也跳不过),非交互环境**直接抓 skills.sh/<owner>/<repo>/<skill> 页面读 SKILL.md**,比强装可靠。

## 一手源域名整体封锁时的分层解法(2026-12-12 R18b,"维基不可达"的正解)
**根因定性(#4)**:本环境整个 Wikimedia 域名系(en/zh/de/ja/hi/sa.wikipedia.org、en.m.wikipedia.org、api.wikimedia.org、wikidata.org、query.wikidata.org、dbpedia.org、wikizero/wikiless 镜像)**全部 HTTP=000 直连超时**——是出口层对域名系整体封锁,不是"没找到镜像"。用户"不可能人人有代理"成立,解法不能靠代理,按可靠性递增分层:
0. **官方 dump 域名离线全量数据(最强,R19 新增 20261212)**:`dumps.wikimedia.org` **未被封锁**——实测 `https://dumps.wikimedia.org/zhwiki/latest/` HTTP=200 且列出 `zhwiki-latest-pages-articles-multistream-*` 全量 dump,.Range 分段下载实测 HTTP=206(大文件可切片拉取);对照在线 `en.wikipedia.org/wiki/Test` HTTP=000。**这是"人人可用、不需代理"的正解**:下载官方离线 dump + 倒排索引(一手源 `saiakarsh193/WikiDump-Indexer-and-Search` README:80GB 英文 dump → 17GB 倒排索引,~5h 建索引;小样本 40MB 起步),即得完整正文且天然覆盖各语种(enwiki/zhwiki/jawiki/dewiki/...)。适用需反复查正文/批量核对的场景;一次性核对用下面 1/2 层更快。
1. **搜索引擎缓存摘要(次强)**:nexus 通道能返回维基条目**标题+URL**(如 `http://en.wikipedia.org/wiki/Kollam_era` 指向"Malayalam calendar - Wikipedia"),抓不到正文但标题已能定性条目存在性与主题归属。精确短语检索让引擎摘要替你读正文。
2. **可达垂直一手站(次可靠)**:本轮 `vedaword.com/zh/calendar` HTTP=200 抓到全文(毗湿奴派历法,含规则版本 vaishnava-gaudiya-v1、地点、与 ISKCON 历法相同声明),且给实时计算结果(高拉纪元 540 年 = 2026-12-12),直接当权威读回(#23)。**专门领域站比综合百科更可能直连**。
3. **网关内化知识(仅生成查询词与定性框架,禁作事实源)**:同一 GLM-5.3 三次回答自相矛盾——先说 2026=Vyaya/Ishvara,再说 Vishvavasu 是"第1位/2024-25",又说"没有 Shubhakrishna 年"(这次对)。**具体数字全被一手源推翻**。网关只用于①地道多语种查询词②概念框架③交叉线索,**具体年份/数字/位序必须读回权威系统**。

## 用户纠正"你没找到"时的处理纪律
用户两次纠正("不可达是因为没穷尽方法""有毗湿奴年的说法是你没找到"),两次都是**用户对的**:第一次漏 Vishvavasu(2025-26 年名),第二次漏高拉纪元(Gaurabda,毗湿奴派专属纪年,1486 起点,2026=540 年)。教训:①用户给具体线索时先假设存在并穷尽检索,不要先否定;②模型自报否定用户的依据若本身是另一模型输出(=二手)须降级"待核查";③否定性结论("没有 X")举证责任重于肯定性,必须穷尽多语区+一手源才能下。
