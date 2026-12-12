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
