# 现有搜索技能逆向报告

> 日期：2026-12-08　方法：逐一读取每个技能包的 SKILL.md / scripts / references，拆解其工作原理、独有能力、隐藏限制、可复用资产。
> 纪律：PUA #4 根因定性先于修复、#7 输出验证证据——一切基于实际文件内容，不凭记忆、不臆测。

## 一、被逆向的技能清单（共 8 个 + 自研 2 个）

| # | 技能 | 类型 | 核心定位 |
|---|---|---|---|
| 1 | firecrawl（主） | CLI 全能 | search/scrape/map/crawl/agent/monitor/interact/research |
| 2 | firecrawl-search | 子技能 | 语义搜索 + Alexandria 工具发现 |
| 3 | firecrawl-scrape | 子技能 | 读页/执行 provider + 大结果恢复 |
| 4 | firecrawl-agent/crawl/map/parse | 子技能 | 自主导航/批量抓/列URL/本地文件解析 |
| 5 | tavily-search | CLI 脚本 | 一个 key 打通 search/extract/crawl/map |
| 6 | perplexity-search | API 脚本 | AI grounded 答案 + 模型分级 |
| 7 | deep-research（规则） | 编排规则 | 查询三分 + 并行 subagent + 报告规范 |
| 8 | wechat-article-search | 脚本 | 搜狗微信公众号文章检索 |
| 9 | pua-pro-plus / search-tactics | 方法论 | 多语种穷尽 + 语区路由 + 关键词模板 |
| 10 | 自研 yt_search / hjl / deep-search-nexus | 自研脚本 | 通道降级 + 多语区 + 三件套 |

## 二、逐技能逆向拆解

### 1. firecrawl 主技能
- **工作方式**：`firecrawl --status` 先验鉴+看额度；按"search→inspect/scrape→map/scrape→crawl→monitor→interact"逐级升级；结果落 `.firecrawl/` 用 jq/grep 增量读。
- **独有能力**：
  - `research` 论文/生医文献库（~4300 万摘要）
  - `batch-scrape` 批量 URL 异步 job（省并发额度）
  - `find-tools` 先找现成数据入口再抓
  - `monitor --page --goal` 变更监测（避免重复 scrape）
  - `interact` 点击/表单/分页
  - `credit-usage` 额度可观测
  - `search-feedback` 首次反馈返 1 credit（2分钟窗口，每日上限100）
  - PDF `--max-pages` 额度闸门
- **隐藏限制**：keyless 按 IP 限额，额度会耗尽；高级命令未认证不可用；大结果易超 context 需 ID 恢复；feedback 有 2 分钟窗口。

### 2. firecrawl-search
- **独有能力**：Alexandria 工具目录——语义发现（按问题含义匹配工具）+ 域名匹配（网页结果关联工具）+ 渐进浏览（categories→providers→tools→contract）；`--scrape` 复用已抓内容省额度；`--sources news --tbs qdr:d` 时间过滤；`--highlights` 查询相关摘录。
- **关键设计**："工具发现 ≠ 执行"——先 `list <provider> <capability> --pretty` 读契约，再 `scrape --options` 执行，不猜参数。

### 3. firecrawl-scrape
- **独有能力**：`--only-main-content` 去导航页脚（正是我 nexus 解析器噪声的解法）、`--wait-for` JS 渲染、`--format markdown,links`、大结果 ID 恢复（避免重复请求）、`--max-pages` PDF 闸门、`--query` 页内定向问答（+5 credit）。
- **纪律**：优先 plain scrape 落盘后自己 grep，而非 `--query`（省 5 credit）。

### 4. firecrawl agent/crawl/map/parse
- agent：自主跨页导航抽结构化数据；crawl：整站/整节批量；map：`--search` 站内定位；parse：本地文件转 markdown。

### 5. tavily-search
- **独有能力**：`--answer` 综合答案、`--depth advanced`（更全更贵）、`--news --days`、`--include/--exclude` 域名白黑名单、结果 `score` 相关度、search/extract/crawl/map 四合一。
- **限制**：key 未配（历史实测）；score 不保证权威需回原文；免费额度按次计费（advanced 2 credit）。

### 6. perplexity-search
- **独有能力**：模型分级路由（sonar→sonar-pro→sonar-pro-search→sonar-reasoning-pro，按复杂度/成本）、带引用的 grounded 答案、查询四要素结构（Topic/Scope/Context/Output）、成本透明（$0.001–0.05/query）。
- **限制**：需 OpenRouter key + litellm；成本较高。

### 7. deep-research（规则）
- **独有能力**（最重要的编排层）：
  - 查询类型三分：Depth-first（深挖多视角）/ Breadth-first（拆分独立子问题）/ Straightforward
  - 并行 subagent 编排（1/3/5/10/20 按复杂度）、规划落盘当 north star
  - 微信公众号文章检索必用 + 时间参数强制
  - 引用格式强制 `[title](url)`、报告结构（Title/Executive Summary/Body/Analysis/Conclusion/Limitations/References）、字数分级、禁 emoji、表格用法
  - 边际收益递减即停（diminishing returns）
- **限制**：依赖多个工具/subagent 能力，重；对简单查询过重。

### 8. wechat-article-search
- **独有能力**：搜狗微信接口（weixin.sogou.com）——高质量中文信息源；`--days/--hours/--time-range` 时间筛选（尽力而为，冷门词会补旧文）；原文抓取；公众号/文章二分；随机 UA + SUV cookie + 0.5–1.5s 限频。

### 9. pua-pro-plus / search-tactics
- **独有能力**：按故障类型选首发语区的路由矩阵（平台故障→英/中/俄；学术→英/中；错误码→英SO+俄哈布+日Qiita）；5种关键词模板（错误码原文加引号/平台+行为/方法论文/反向排除 without/双语混编）；单通道重试≤2 反模式；通道=网络通道×服务。

### 10. 自研脚本
- yt_search：noembed 元数据硬门、firecrawl/naver 降级、三件套。
- hjl：名字变体×意图词矩阵、语义过滤（强/弱信号+权威白名单）、权威频道白名单。
- deep-search-nexus（我上轮做的）：17 通道、15 语区、磁盘缓存、统一引擎。

## 三、横向对比：独有能力矩阵

| 能力 | firecrawl | tavily | perplexity | deep-research | wechat | pua | 我的nexus |
|---|---|---|---|---|---|---|---|
| 零额度通道 | ✗ | ✗ | ✗ | ✗ | ✅ | ✅ | ✅ |
| 语义搜索 | ✅Alexandria | ✅ | ✅AI | ✅subagent | ✗ | ✗ | ✗ |
| 工具发现 | ✅ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| 模型/成本分级 | 部分 | ✅depth | ✅ | ✗ | ✗ | ✅预算 | 部分 |
| 查询类型编排 | ✗ | ✗ | ✗ | ✅三分 | ✗ | ✗ | ✗ |
| 并行subagent | ✗ | ✗ | ✗ | ✅ | ✗ | ✗ | 部分(线程) |
| 多语种穷尽 | ✗ | ✗ | ✗ | ✗ | ✗ | ✅ | ✅ |
| 语区路由矩阵 | ✗ | ✗ | ✗ | ✗ | ✗ | ✅ | 部分 |
| 关键词模板 | ✗ | ✗ | ✅四要素 | ✗ | ✗ | ✅5模板 | ✗ |
| 域名白/黑名单 | ✗ | ✗ | ✅ | ✗ | ✗ | ✗ | ✗ |
| 时间过滤 | ✅qdr | ✅days | ✅ | ✅ | ✅ | ✗ | ✗ |
| 页内问答 | ✅--query | ✗ | ✅ | ✗ | ✗ | ✗ | ✗ |
| 大结果恢复 | ✅ID | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| 额度返还 | ✅feedback | ✗ | ✗ | ✗ | ✗ | ✗ | ✅缓存 |
| 语义降噪 | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✅ |
| 元数据硬门 | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✅noembed |
| 微信公众号源 | ✗ | ✗ | ✗ | ✅规则 | ✅实现 | ✗ | ✗ |
| 引用格式规范 | ✗ | ✗ | ✅citations | ✅强制 | ✗ | ✅证据 | 部分 |
| 报告结构规范 | ✗ | ✗ | ✗ | ✅ | ✗ | ✗ | ✗ |
| 三件套输出 | ✗ | ✗ | ✗ | ✗ | ✗ | ✅ | ✅ |
| 通道预检 | ✅status | ✗ | ✅check | ✗ | ✗ | ✅ | ✅ |

## 四、融合方向（V2 要超越所有被融合者）

把上面 20 维能力中**当前 nexus 缺失的**补进来，形成"零额度为底座 + 编排智能为上层"的两层架构：

1. **查询类型路由器**（来自 deep-research）：Depth/Breadth/Straight 三分 → 决定单线程还是穷举矩阵
2. **故障类型语区路由**（来自 pua）：按 query 特征选首发语区（错误码/平台故障/学术/人物）
3. **关键词模板库**（来自 pua + perplexity）：5 模板 + 四要素结构，确定性生成查询
4. **域名白黑名单**（来自 tavily）：`--include/--exclude` 过滤，聚焦权威源
5. **时间过滤**（来自 firecrawl/tavily/wechat）：`--days/--tbs` + 结果二次过滤
6. **微信公众号源**（来自 wechat）：接入 sogou weixin 接口作为中文高质量源
7. **语义分层路由**（来自 perplexity）：简单查询走零额度，复杂才升级到 grounded/付费
8. **报告规范层**（来自 deep-research）：引用格式 + 报告结构 + 边际收益递减停
9. **额度返还纪律**（来自 firecrawl feedback + 我的缓存）：缓存复用 + feedback（如可用）
10. **大结果恢复**（来自 firecrawl）：落盘 + 增量读，不重复请求

验收（PUA #42 A/B）：新引擎必须在上述 20 维矩阵中覆盖 ≥90%，且保持 80+ 不变量测试全绿、零额度默认、真实烟测通过。
