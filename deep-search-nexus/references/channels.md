# 通道矩阵（实测锚点）

> 数据来源：2026-12-08 11:12–11:16 GMT+8 对本沙箱逐条 curl 实测。
> 纪律 #7：任何通道先实测再信；技能文档/历史记忆都会撒谎（Tavily 曾谎称 key 已配）。

## 一、零额度可用通道（probe 实测 HTTP 200）

| 通道 | 网络通道 | URL 模板 | 实测 | 强项 |
|---|---|---|---|---|
| bing | curl 直连 | `https://www.bing.com/search?q={q}` | HTTP200 len~110K | 全球通用，外链在 `li.b_algo h2 a` |
| baidu | curl 直连 | `https://www.baidu.com/s?wd={q}` | HTTP200 len~2.6K | 中文索引；跳转链接需还原 |
| sogou | curl 直连 | `https://www.sogou.com/web?query={q}` | HTTP200 len~3.9K | 中文/微信文章/PTT 转载 |
| naver | curl 直连 | `https://search.naver.com/search.naver?where=web&query={q}` | HTTP200 len~1MB | 韩国索引，实测能返回 YouTube ID；含 UI 噪声需过滤 |
| yandex | curl 直连 | `https://yandex.com/search/?text={q}` | HTTP200 len~42K | 俄语/东欧索引 |
| ecosia | curl 直连 | `https://www.ecosia.org/search?q={q}` | HTTP200 len~15K | Bing 后端，欧洲语境；页脚备案噪声需过滤 |
| hackernews | curl 直连 | `https://hn.algolia.com/api/v1/search?query={q}&tags=story` | HTTP200 len~34K | 技术新闻 JSON |
| stackexchange | curl 直连 | `https://api.stackexchange.com/...&site=stackoverflow` | HTTP200 | 技术问答 JSON（gzip） |
| crossref | curl 直连 | `https://api.crossref.org/works?query={q}&rows=5` | HTTP200 | 学术元数据 JSON |
| openalex | curl 直连 | `https://api.openalex.org/works?search={q}&per-page=5` | HTTP200 | 开放学术图谱 JSON（无 key 可用） |
| npm | curl 直连 | `https://registry.npmjs.org/-/v1/search?text={q}&size=5` | HTTP200 | JS 包生态 JSON |
| pypi | curl 直连 | `https://pypi.org/pypi/{q}/json` | HTTP200 | Python 包（需精确包名） |
| noembed | curl 直连 | `https://noembed.com/embed?url=<编码URL>` | HTTP200 len~800 | 已知视频ID 秒读标题/频道；不含播放量/日期 |
| reddit_web | curl 直连 | `https://www.bing.com/search?q=site%3Areddit.com+{q}` | HTTP200 | Reddit 直连断，走 Bing 公开索引读标题 |
| weibo | curl 直连 | `https://s.weibo.com/weibo?q={q}` | HTTP200 len~9K | 中文社交舆情 |
| pullpush | curl 直连 | `https://api.pullpush.io/reddit/search/submission/?q={q}&size=8` | HTTP200 21-41KB | Reddit 存档(pushshift继任)，间歇空响应需容错 |
| lemmy | curl 直连 | `https://lemmy.world/api/v3/search?q={q}&type_=Posts&limit=8` | HTTP200 12KB | 去中心化社区；CJK 语区空 |
| google(searxng) | ECS-DoH直连 | 实例池 12 个(见 nexus.py) | HTTP200 100K+ | 全球聚合主路，videos 专用池 |
| zenn | curl 直连 | `https://zenn.dev/api/articles?q={q}&count=5` | HTTP200 5KB | 日本第二大技术社区 JSON |
| velog | curl POST | `https://velog.io/graphql` searchPosts | HTTP200 | 韩国最大博客平台 GraphQL(字段名靠schema纠错破出) |
| juejin | curl 直连 | `https://api.juejin.cn/search_api/v1/search?query={q}&id_type=2` | HTTP200 84KB | 掘金中文技术社区 JSON |
| csdn | curl 直连 | `https://so.csdn.net/api/v3/search?q={q}&t=blog` | HTTP200 113KB | CSDN 博客搜索(t=blog 才有 result_vos) |
| sov2ex | curl 直连 | `https://www.sov2ex.com/api/search?q={q}&size=5` | HTTP200 12KB | V2EX 全文搜索(社区维护) |
| segmentfault | curl 直连 | `https://segmentfault.com/search?q={q}` | HTTP200 63KB | 思否；专属解析(a+/h5)，通用正则被导航a吞噬 |
| habr/heise/developpez | searxng派生 | `site:{域} {q}` 走 google 实例池 | HTTP200 100K+ | ru/de/fr 本土最大社区；直连被污染/JS壳 |
| gitlab | curl 直连 | `https://gitlab.com/api/v4/projects?search={q}&order_by=star_count` | HTTP200 5.9KB | 国际第二大代码托管 JSON |
| gitee | curl 直连 | `https://gitee.com/api/v5/search/issues?q={q}&per_page=5` | HTTP200 26KB | 中文代码托管；**repositories 端点返空**，走 issues |
| cratesio | curl 直连 | `https://crates.io/api/v1/crates?q={q}&per_page=5` | HTTP200 5KB | Rust 包生态 JSON |
| maven | curl 直连 | `https://search.maven.org/solrsearch/select?q={q}&rows=5&wt=json` | HTTP200 3KB | Maven Central Solr JSON |
| rubygems | curl 直连 | `https://rubygems.org/api/v1/search.json?query={q}` | HTTP200 26KB | RubyGems；size 参数无效返回 30 条取前 5 |
| mdn | curl 直连 | `https://developer.mozilla.org/api/v1/search?q={q}&size=5` | HTTP200 11KB | MDN 文档(偶发 502 重试即可) |
| arxiv | curl 直连 | `https://export.arxiv.org/api/query?search_query=all:{q}&max_results=5` | HTTP200 Atom | arXiv 预印本；kind=atom 专门解析 |

**github**：`api.github.com/search/repositories?q=` 实测中有 HTTP200 也有偶发 403（限流），降级链已含其它社区通道，不把 403 当永久故障。

## 二、限额增强通道（非默认）

| 通道 | 调用 | 何时用 |
|---|---|---|
| firecrawl search | `firecrawl search '{q}' -o x.json --json` | 零额度通道全失败且用户明确要更多时，显式 `--channels firecrawl` |
| firecrawl scrape | `firecrawl scrape '<video_url>' -o x.json --json` | 要播放量/日期/时长/字幕——唯一真正需要额度的动作，放最后 |

## 三、已排除通道（实测失败，别重试）

| 通道 | 实测结果 |
|---|---|
| Reddit 直连（www/api/old/redlib） | HTTP 0 / Network unreachable |
| Wikipedia 全系（zh/en/ja/rest/mobile/wikimedia） | HTTP 0（DNS 污染：解析到 Twitter/Facebook 段假 IP） |
| DuckDuckGo（html/lite/api） | HTTP 0 |
| Brave / Startpage / Mojeek / SearXNG(裸) | 0 / 403 / 空壳 |
| Bilibili search API | HTTP 412 |
| 知乎 / 百度百科 | HTTP 403 |
| 5ch / Niconico / Yahoo JP | 403 / 0 / 0 |
| Jina Reader / Invidious / Piped / yt-dlp 直连 | 全断 |
| 网页代理（CroxyProxy 等） | 521/401/拦截 |
| teratail | v1 API 404；搜索页为 Recoil 状态树深嵌套(v3.5 实测) → 砍掉 |
| dockerhub | DNS 污染超时(解析到 SoftLayer/Facebook 段, v3.6 实测) |
| hashnode | GET 301 → announcements 页；公开搜索受限(v3.6 实测) |
| oschina | 200 但 692B JS 壳(v3.6 实测) |
| cnblogs zzk | GET/POST 均 302(需登录 cookie, v3.6 实测) |
| semanticscholar | 429 限流无 key；学术轴已有 crossref/openalex/arxiv 三通道替代(v3.6) |
| lobsters | DNS 污染(Facebook 段 IPv6, v3.5 实测) |

## 四、反推原文技巧（SOP 血泪教训）

1. **音译名必须还原原文**。"马鲁奇"=`まるっちーの`，搜 `マルキ/マルク` 十几轮零命中——中文二次译名索引里没有。从封面/截图大字反推。
2. **封面大字 ≠ 正式标题**。「悪夢の様な駄作!?」是缩略图文案，正式标题是「仮面ライダーゼッツ徹底批判！…」，前者只能当特征词。
3. **多语种 ≠ 换语言搜同一答案**。15 语区搜下来答案高度同质——真正增量来自"各本地搜索引擎（Naver/Yandex）"和"原文反推"，不是更多前端。
4. **通道 = 网络通道 × 服务**。curl 断的服务 WebFetch 有时能连，反之亦然（但 YouTube 主站两条都断）。
5. **search 返回未必是目标**。用播放量/上传日期/时长三项交叉核对，别拿第一条交差。
6. **公开 API 会变**。2026 年公开前端大幅萎缩且对数据中心 IP 上验证码；本矩阵随 probe 刷新，`probe` 是权威源。
