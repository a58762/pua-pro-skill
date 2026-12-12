# 各国常用社区清单与适配策略

> 覆盖逻辑：语种 → 本地搜索引擎 + 该国主流社区。所有通道以 `probe` 实测为准。
> v3.6 全站化：全球通用轴(代码托管×2/包生态×3/文档×1/学术×3) + 各语区本土社区轴（见 nexus.py LANG_ENGINE）。

## 一、按国家/语区映射

| 语区 | 本地引擎（必用） | 主流社区/平台 | 本引擎适配器 |
|---|---|---|---|
| 中国 zh | baidu / sogou | 掘金、CSDN、思否、V2EX、Gitee、知乎(403)、B站(412)、微博 | JSON API×4 + segmentfault 专属解析 + gitee issues + parse_html_links(weibo) |
| 英文 en | bing / ecosia | Reddit、StackExchange、HackerNews、GitHub、**GitLab、dev.to、MDN、arXiv**、Quora(无API)、npm/pypi/crates.io/maven/rubygems | JSON API×16 + lemmy/pullpush |
| 日本 ja | bing / naver | **Qiita、Zenn**、Niconico(断)、2ch/5ch(断)、Yahoo JP(断) | qiita/zenn JSON API；其余靠引擎索引 |
| 韩国 ko | naver | **Velog**、Naver 博客/知问 | velog GraphQL + naver/naver_post |
| 俄语 ru | yandex | **Habr**(派生)、VK(无API)、Dzen | searxng site:habr.com + ru.stackoverflow |
| 德语 de | ecosia / bing | **heise.de**(派生) | searxng site:heise.de |
| 法语 fr | ecosia / bing | **Developpez**(派生) | searxng site:developpez.net |
| 西/葡 es/pt | ecosia / bing | StackOverflow es/pt 分站 | stackexchange {site} 参数化 |
| 学术 | — | Crossref / OpenAlex / **arXiv**(预印本) | JSON/Atom API 适配器（无需 key） |
| 代码托管 | — | GitHub / **GitLab** / **Gitee**(中文issues) | JSON API 适配器 |
| 包/容器生态 | — | npm / pypi / **crates.io / Maven Central / RubyGems**(DockerHub被污染) | JSON API 适配器 |
| 开发者文档 | — | **MDN Web Docs**(偶发502重试) | JSON API 适配器 |

## 二、社区适配器说明

引擎用 `parse_json_api()` 统一处理 JSON 社区 API：

- **github**：`items[].html_url` + `full_name` + `description`
- **hackernews**：`hits[].url` + `title`，无 url 时拼 `news.ycombinator.com/item?id=`
- **stackexchange**：`items[].link` + `title`
- **crossref**：`message.items[].URL` + `title[0]`
- **openalex**：`results[].doi/id` + `title`
- **npm**：`objects[].package.links.npm` + `name` + `description`

HTML 社区（reddit_web/weibo/baidu/sogou/naver/yandex）用 `parse_html_links()`：
- 过滤引擎自有域名 + 备案页噪声
- 还原百度跳转链接
- tidy Bing 面包屑锚文本
- 过滤韩语 UI 噪声（새 창 열림 / NAVER Corp）

## 三、视频ID硬门（#29）

所有来源提取的 YouTube ID 必须经 `noembed` 独立确认（标题+频道非空）才进入 `video_ids`，
未通过的 ID 剔除并记入 omissions。避免空元数据/失效链接被当有效候选。

- 支持四种 URL：watch?v= / youtu.be/ / embed/ / shorts/
- 拒绝非 11 位 ID
- B站/Niconico 等无 YouTube ID 的平台以"线索"形式保留在 findings，需单独核验
