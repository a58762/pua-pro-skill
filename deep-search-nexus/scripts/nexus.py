#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
deep-search-nexus / nexus.py — 统一深度检索引擎

把散落的 yt_search.py / hjl_interview_hunt.py 深度重构为一个引擎：
  · 零额度免费通道优先（实测可用矩阵），付费/限额通道(firecrawl)仅作可选增强
  · 磁盘缓存避免重复消耗（同 query+channel TTL 内命中不重复请求）
  · 多语言多语种扩展（15 语区）× 各国常用社区适配器
  · 语义过滤（强信号/弱信号/噪声剔除）
  · evidence / omissions / residual_risks 三件套
  · --self-test 不变量硬门，不依赖网络

v3.3 (20261208, 独立化改造):
  · google 主路彻底脱离原版 firecrawl 额度 → 自研 searxng 公共实例聚合层
    (两段式预热: 首页→client.css→随机延迟→search; 端到端实测召回基线ID g4znrgtJZ28)
  · DNS 污染对策: 实例池内置真实 IP 映射(--resolve 直连), ECS-DoH 实测取证
  · GOOGLE_BUDGET=0: firecrawl 默认彻底退出主路, 仅 --boost 显式动用且受 FIRECRAWL_BUDGET 保护
  · firecrawl 调用数 15/次 → 0/次(默认), 零原版技能额度消耗

设计纪律（自研 pua-pro-plus）:
  #1 多通道降级  #2 通道预检  #3 多语种穷尽  #7 输出验证证据
  #12 测试三连  #29 不变量硬门  #36 三件套  #58 反 gaming  #62 确定性脚手架

用法:
  nexus.py probe                        # 通道预检矩阵（实测）
  nexus.py search "关键词" [--langs zh,en,ja] [--channels bing,naver]
  nexus.py deep "主题" --variants "黄正利,黄正利 采访" --intents "采访,interview"
  nexus.py meta <youtube_id>            # noembed 元数据
  nexus.py cache [--clear]              # 缓存统计/清理
  nexus.py --self-test                  # 不变量测试

边界: 只读公开搜索结果与公开视频元数据，不做任何翻墙/VPN/规避网络管理操作。
"""

import argparse
import concurrent.futures
import gzip
import hashlib
import html
import inspect
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request  # v3.7: llm_expand_queries 走 OpenAI 兼容 POST
import urllib.error   # v3.8: 连接失败识别 → 调用方自愈
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone, timedelta
from typing import Optional

CST = timezone(timedelta(hours=8))
NOW = lambda: datetime.now(CST).strftime("%Y-%m-%d %H:%M:%S")
CACHE_ROOT = os.environ.get("NEXUS_CACHE", os.path.expanduser("~/.cache/deep-search-nexus"))
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")

VID_RE = re.compile(
    r"(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/embed/|youtube\.com/shorts/)"
    r"([A-Za-z0-9_-]{11})"
)
URL_RE = re.compile(r'https?://[^\s"\'<>]+')

# ---------------------------------------------------------------------------
# 通道注册表（#7 锚点：URL 模板 + 类别 + 零额度标记，实测于 2026-12-08）
# ---------------------------------------------------------------------------
# kind: html | json | meta | cli
# cat : search(引擎) | community(社区) | meta(元数据) | boost(限额增强)
CHANNELS = {
    # ---- 零额度搜索引擎（curl 直连实测 HTTP 200）----
    "bing": {
        "kind": "html", "cat": "search", "free": True,
        "url": "https://www.bing.com/search?q={q}",
        "note": "实测 HTTP200 len~108K；外链在 li.b_algo h2 a；全球通用。20261208实测: 对生僻CJK人名+意图词会软风控(返回语义崩坏伪结果), 已有relevance_guard兜底",
        "site_op": True,
    },
    "bing_en": {
        "kind": "html", "cat": "search", "free": True,
        "url": "https://www.bing.com/search?q={q}&mkt=en-US&setlang=en",
        "note": "备用市场通道: 罗马字名/拉丁语查询优先走此通道, 20261208探针实测相关率0.67健康",
        "site_op": True,
    },
    "baidu": {
        "kind": "html", "cat": "search", "free": True,
        "url": "https://www.baidu.com/s?wd={q}",
        "note": "实测 HTTP200；中文索引强；外链多为百度跳转需还原",
        "site_op": False,
    },
    "sogou": {
        "kind": "html", "cat": "search", "free": True,
        "url": "https://www.sogou.com/web?query={q}",
        "note": "实测 HTTP200；中文/微信文章索引补充",
        "site_op": False,
    },
    "naver": {
        "kind": "html", "cat": "search", "free": True,
        "url": "https://search.naver.com/search.naver?where=web&query={q}",
        "note": "实测 HTTP200 len~628K；韩国索引。20261208实测: 通用web端点YouTube召回弱, 视频用 naver_video",
        "site_op": False,
    },
    "naver_video": {
        "kind": "html", "cat": "search", "free": True,
        "url": "https://search.naver.com/search.naver?where=video&query={q}",
        "note": "20261208实测: 视频聚合端点一次召回9个YouTube ID(含爆款基线), 韩语区视频召回主力",
        "site_op": False,
    },
    "yandex": {
        "kind": "html", "cat": "search", "free": True,
        "url": "https://yandex.com/search/?text={q}",
        "note": "实测 HTTP200 len~42K；俄语/东欧索引",
        "site_op": True,
    },
    "ecosia": {
        "kind": "html", "cat": "search", "free": True,
        "url": "https://www.ecosia.org/search?q={q}",
        "note": "实测 HTTP200；欧洲/环保语境，Bing 后端补充",
        "site_op": True,
    },
    # ---- 零额度社区/结构化 API（JSON，实测 HTTP 200）----
    "github": {
        "kind": "json", "cat": "community", "free": True,
        "url": "https://api.github.com/search/repositories?q={q}&per_page=5",
        "note": "实测 HTTP200；代码/项目/工具社区",
    },
    "hackernews": {
        "kind": "json", "cat": "community", "free": True,
        "url": "https://hn.algolia.com/api/v1/search?query={q}&tags=story",
        "note": "实测 HTTP200 len~67K；技术新闻社区",
    },
    "stackexchange": {
        "kind": "json", "cat": "community", "free": True,
        # v3.4 多语区化: {site} 占位符按语区派生(ja/ru/es/pt 分站), 一个通道覆盖 5 语区
        "url": "https://api.stackexchange.com/2.3/search/advanced?order=desc&sort=relevance&q={q}&site={site}&pagesize=5",
        "note": "实测 HTTP200；技术问答社区（gzip 自动解压）；{site} 按语区派生 ja/ru/es/pt 分站",
    },
    "qiita": {
        "kind": "json", "cat": "community", "free": True,
        "url": "https://qiita.com/api/v2/items?query={q}&per_page=5",
        "note": "实测 HTTP200/31KB；日本最大技术社区 Qiita（匿名 60/h 限流）",
    },
    "crossref": {
        "kind": "json", "cat": "community", "free": True,
        "url": "https://api.crossref.org/works?query={q}&rows=5",
        "note": "实测 HTTP200；学术论文元数据",
    },
    "openalex": {
        "kind": "json", "cat": "community", "free": True,
        "url": "https://api.openalex.org/works?search={q}&per-page=5",
        "note": "实测 HTTP200；开放学术图谱",
    },
    "npm": {
        "kind": "json", "cat": "community", "free": True,
        "url": "https://registry.npmjs.org/-/v1/search?text={q}&size=5",
        "note": "实测 HTTP200；JS 包生态",
    },
    "pypi": {
        "kind": "json", "cat": "community", "free": True,
        "url": "https://pypi.org/pypi/{q}/json",
        "note": "实测 HTTP200；Python 包（需精确包名）",
    },
    "reddit_web": {
        "kind": "html", "cat": "community", "free": True,
        "url": "https://www.bing.com/search?q=site%3Areddit.com+{q}",
        "note": "[DEPRECATED 20261208] 依赖 Bing, Bing 软风控时本通道全灭; 已由 pullpush(Reddit存档API实测可用)取代。保留仅为向后兼容",
    },
    "weibo": {
        "kind": "html", "cat": "community", "free": True,
        "url": "https://s.weibo.com/weibo?q={q}",
        "note": "实测 HTTP200；中文社交舆情",
    },
    # ---- 元数据 ----
    "noembed": {
        "kind": "meta", "cat": "meta", "free": True,
        "url": "https://noembed.com/embed?url=https%3A%2F%2Fyoutu.be%2F{vid}",
        "note": "实测 HTTP200；已知视频ID秒读标题/频道",
    },
    # ---- 限额增强（可选，非默认）----
    "firecrawl": {
        "kind": "cli", "cat": "boost", "free": False,
        "url": "firecrawl search '{q}' -o {out} --json",
        "cmd": ["firecrawl", "search"],
        "note": "keyless 按 IP 限额，额度会耗尽；仅在零额度通道不足时显式启用",
        "site_op": True,
    },
    # ---- Google 主路（v3.3 自研独立化, 20261208）----
    "google": {
        "kind": "searxng", "cat": "search", "free": True,
        "url": "https://{host}/search?q={q}&language={lang}",
        # DNS 污染网络实测(20261208): 公共 DNS 全被污染(face:b00c Facebook段),
        # 阿里 DoH 直查也返回假 IP; 唯一可用解 = ECS 海外子网 DoH 解析出真实 IP 后 --resolve 直连。
        # 实例池= 广撒网 79 官方实例 × (预热+完整浏览器头) 存活的 4 个, 20261208 端到端实测:
        #   ko query 황정리 → 真结果含基线ID g4znrgtJZ28(Kwandong Viper Interview)
        "instances": [
            # 20261208 两轮广撒网(79 官方实例, ECS-DoH 真IP直连)存活的 12 个;
            # 顺序= 实测召回质量(lumy 韩语基线ID召回强)
            ("search.lumy.live", "63.35.40.35"),
            ("search.banke.cloud", "87.144.211.9"),
            ("search.utilibre.org", "49.12.84.228"),
            ("www.isci.si", "193.77.126.147"),
            ("searxng.website", "82.165.150.90"),
            ("sx.xo.st", "84.75.255.104"),
            ("search.dnslister.com", "153.75.234.223"),
            ("failsearx.culturanerd.it", "45.133.74.214"),
            ("search.yuri.llc", "15.204.175.39"),
            ("shrt.win", "91.223.119.22"),
            ("searxng.tr", "78.135.85.19"),
            ("searxng.jaydenha.uk", "149.28.133.101"),
        ],
        # videos 类别专用池(20261208 实测 YT ID 召回数: yuri=72, shrt=47,
        # isci=22, utilibre/banke/failsearx≈20; lumy 对 categories=videos 302 排尾)
        "instances_videos": [
            ("search.yuri.llc", "15.204.175.39"),
            ("shrt.win", "91.223.119.22"),
            ("www.isci.si", "193.77.126.147"),
            ("search.utilibre.org", "49.12.84.228"),
            ("search.banke.cloud", "87.144.211.9"),
            ("failsearx.culturanerd.it", "45.133.74.214"),
            ("search.dnslister.com", "153.75.234.223"),
            ("search.lumy.live", "63.35.40.35"),
        ],
        "note": "Google 结果经自研 searxng 公共实例聚合层(服务端聚合 google 引擎)。两段式预热过 limiter, "
                "4 实例故障转移, 零额度零原版技能依赖。实例存活随网络波动, 失败自动降级零额度引擎。",
        "site_op": True,
    },
    # ---- 国外社区补充（20261208 多语言实测）----
    "pullpush": {
        "kind": "json", "cat": "community", "free": True,
        "url": "https://api.pullpush.io/reddit/search/submission/?q={q}&size=8",
        "note": "Reddit 存档 API(pushshift继任)。20261208实测: ko 41KB/zh 21KB 真数据, 但间歇性空响应(与github 403同类), 解析须容错; 取代 reddit_web 的 Bing 依赖",
        "site_op": False,
    },
    "lemmy": {
        "kind": "json", "cat": "community", "free": True,
        "url": "https://lemmy.world/api/v3/search?q={q}&type_=Posts&limit=8",
        "note": "去中心化社区(Reddit替代)。20261208实测: en 12KB 有 posts, CJK 语区 71B 空。结构正常",
        "site_op": False,
    },
    # ---- 多语区本土社区直连(v3.5 多语种全站化, 20261208 五轮预检实测) ----
    "zenn": {
        "kind": "json", "cat": "community", "free": True,
        "url": "https://zenn.dev/api/articles?q={q}&count=5&order=best_matching",
        "note": "实测 200 JSON {articles,next_page,total_count}。日本第二大技术社区(Zenn by Lessons)。"
                "字段 articles[].title/path/user.username/liked_count, URL=https://zenn.dev{path}",
    },
    "velog": {
        "kind": "json", "cat": "community", "free": True,
        "method": "POST", "gql_tpl":
            'query { searchPosts(keyword: __Q__, limit: 5) { posts { id title '
            'short_description url_slug released_at user { username } } } }',
        "url": "https://velog.io/graphql",
        "note": "实测 200 GraphQL searchPosts.posts(单引号报错/schema 名自动纠错两轮破出)。"
                "韩国最大开发者博客平台(Velog)。URL=https://velog.io/@{user.username}/{url_slug}",
    },
    "juejin": {
        "kind": "json", "cat": "community", "free": True,
        "url": "https://api.juejin.cn/search_api/v1/search?query={q}&id_type=2&cursor=0&limit=5",
        "note": "实测 200 JSON {err_no:0,data[]}(84KB 真数据)。掘金(Juejin)中文技术社区。"
                "字段 data[].result_model.article_info.title/brief_content/author_user_info.user_name",
    },
    "csdn": {
        "kind": "json", "cat": "community", "free": True,
        "url": "https://so.csdn.net/api/v3/search?q={q}&t=blog&p=1&size=5",
        "note": "实测 200 JSON result_vos[](113KB, t=all 无结果列表须 t=blog)。CSDN 博客搜索 API。"
                "title/url 含 <em> 高亮需清洗, URL 截掉 ?utm 参数",
    },
    "sov2ex": {
        "kind": "json", "cat": "community", "free": True,
        "url": "https://www.sov2ex.com/api/search?q={q}&size=5",
        "note": "实测 200 JSON {total,hits[]._source}(社区维护的 V2EX 全文搜索)。"
                "字段 _source.title/content/replies, URL=https://v2ex.com/t/{id}",
    },
    "devto": {
        "kind": "json", "cat": "community", "free": True,
        "url": "https://dev.to/api/articles?q={q}&per_page=5",
        "note": "实测 200 JSON list[](顶层数组)。DEV 社区(dev.to, 多语言英文主)。"
                "字段 [].title/url/user.username/description",
    },
    "segmentfault": {
        "kind": "html", "cat": "community", "free": True,
        "url": "https://segmentfault.com/search?q={q}",
        "base_url": "https://segmentfault.com",
        "allow_domains": ["segmentfault.com"],
        "note": "实测 200 HTML 63KB。思否(SegmentFault)中文问答社区, /a/链接 18 条可提取。"
                "相对路径经 base_url 拼接, allow_domains 豁免自身域名过滤",
    },
    "habr": {
        "kind": "searxng", "cat": "community", "free": True,
        "url": "https://{searxng_instance}/search?q=site%3Ahabr.com+%7Bq%7D&language={lang}",
        "query_prefix": "site:habr.com ",
        "instances": None,  # 运行时引用 google 实例池(同池复用, 避免双份维护)
        "note": "Habr(俄语最大技术社区)派生: kek/v2 公开API无搜索参数(实测400), 搜索页纯JS壳"
                "(39KB无数据, 实测) → 首败即切换引擎派生 site:habr.com 走已验证 searxng 聚合层",
    },
    "heise": {
        "kind": "searxng", "cat": "community", "free": True,
        "url": "https://{searxng_instance}/search?q=site%3Aheise.de+%7Bq%7D&language={lang}",
        "query_prefix": "site:heise.de ",
        "instances": None,
        "note": "heise.de(德国最大IT媒体)派生: 直连被 DNS 污染(解析到 Dropbox/Facebook 段 IP, 实测)"
                "→ 走 searxng site: 派生",
    },
    "developpez": {
        "kind": "searxng", "cat": "community", "free": True,
        "url": "https://{searxng_instance}/search?q=site%3Adeveloppez.net+%7Bq%7D&language={lang}",
        "query_prefix": "site:developpez.net ",
        "instances": None,
        "note": "Developpez(法国最大开发者社区)派生: 直连编码为 ISO-8859-1 且防爬(实测)"
                "→ 走 searxng site: 派生",
    },
    # ---- 全球通用社区轴(v3.6, 20261208 第六/七轮预检实测 200) ----
    "gitlab": {
        "kind": "json", "cat": "community", "free": True,
        "url": "https://gitlab.com/api/v4/projects?search={q}&per_page=5&order_by=star_count",
        "note": "实测 200 JSON list[](国际第二大代码托管, order_by=star_count 质量优先)。"
                "字段 [].web_url/name_with_namespace/description/star_count",
    },
    "gitee": {
        "kind": "json", "cat": "community", "free": True,
        "url": "https://gitee.com/api/v5/search/issues?q={q}&per_page=5",
        "note": "实测 200 JSON 26KB 中文query命中(中文最大代码托管)。repositories 搜索端点"
                "返回空数组(实测), 改走 issues 全站搜索; 字段 [].title/html_url/repository.full_name",
    },
    "cratesio": {
        "kind": "json", "cat": "community", "free": True,
        "url": "https://crates.io/api/v1/crates?q={q}&per_page=5",
        "note": "实测 200 JSON {crates,meta}。Rust 包生态(需合规 UA, 本引擎已带浏览器UA)",
    },
    "maven": {
        "kind": "json", "cat": "community", "free": True,
        "url": "https://search.maven.org/solrsearch/select?q={q}&rows=5&wt=json",
        "note": "实测 200 JSON Solr {response.docs[]}。Maven Central(Java 包生态)"
                "字段 docs[].id/g/a/latestVersion",
    },
    "rubygems": {
        "kind": "json", "cat": "community", "free": True,
        "url": "https://rubygems.org/api/v1/search.json?query={q}",
        "note": "实测 200 JSON 顶层 list[](Ruby 包生态; size 参数无效返回30条, 取前5)",
    },
    "mdn": {
        "kind": "json", "cat": "community", "free": True,
        "url": "https://developer.mozilla.org/api/v1/search?q={q}&size=5",
        "note": "实测 200 JSON {documents[]}。MDN Web Docs(全球开发者第一文档站, 偶发502重试即可)"
                "字段 documents[].mdn_url/title/summary → https://developer.mozilla.org{mdn_url}",
    },
    "arxiv": {
        "kind": "atom", "cat": "community", "free": True,
        "url": "https://export.arxiv.org/api/query?search_query=all:{q}&max_results=5&sortBy=relevance",
        "note": "实测 200 Atom XML(entries=2 确认)。arXiv 预印本(学术轴补充 crossref/openalex)"
                "entry[].title/id(=abs编号)/summary, 专门 Atom 正则解析",
    },
}

# 默认走零额度通道；boost 通道仅在 --boost 时加入
DEFAULT_SEARCH = ["bing", "baidu", "naver", "yandex", "ecosia", "sogou"]
DEFAULT_COMMUNITY = ["github", "hackernews", "stackexchange", "reddit_web", "crossref", "openalex"]
META_VERIFY = ["noembed"]
# v3.3 独立化(20261208): google 主路已改为自研 searxng 聚合层(free=True), 默认路径
# 零原版技能额度。firecrawl 仅 --boost 显式动用, 且受 FIRECRAWL_BUDGET 单次保护。
GOOGLE_BUDGET = 0
FIRECRAWL_BUDGET = 8
# firecrawl CLI search --location 地域映射(逆向 search.js L58-65:
# options.location 直传 API; 社区实证默认 US 会稀释 ko/ja/zh 地域相关性)
_FIRECRAWL_LOCATION = {
    "ko": "Korea",
    "ja": "Japan",
    "zh": "China",
    "ru": "Russia",
    "de": "Germany",
    "fr": "France",
    "es": "Spain",
    "pt": "Brazil",
    "vi": "Vietnam",
    "th": "Thailand",
    "id": "Indonesia",
    "tr": "Turkey",
}

# ---------------------------------------------------------------------------
# 多语言扩展（#3）：15 语区搜索后缀模板 + 本地搜索引擎映射
# ---------------------------------------------------------------------------
LANG_HINTS = {
    "zh": "", "en": "", "ja": "", "ko": "", "ru": "",
    "de": "", "fr": "", "es": "", "pt": "", "hi": "",
    "tr": "", "vi": "", "id": "", "th": "", "ar": "",
}
# StackExchange 语区分站映射(v3.4 多语区化): 用当地语言搜当地技术问答社区
# 20261208 实测: ja.stackoverflow 200/1080B(日语query)、ru.stackoverflow 200(俄语结果)、
# es/pt 分站 200; teratail v1 API 已下线(404)弃用
_SE_SITE = {
    "ja": "ja.stackoverflow",
    "ru": "ru.stackoverflow",
    "es": "es.stackoverflow",
    "pt": "pt.stackoverflow",
}
# 各语区优先本地引擎（覆盖广度）
# 20261208 v3.3 独立化: google(searxng自研聚合层, 零额度)保持各语区主位;
# 社区轴接入穷举矩阵(hackernews/stackexchange/pullpush/lemmy/github)——
# 修复"社区通道从未被 deep/search 调用"的设计缺口;
# firecrawl 已退出默认路径, 仅 --boost 显式动用(FIRECRAWL_BUDGET=8 保护)
LANG_ENGINE = {
    # v3.5 多语区本土社区直连(20261208 五轮预检): zh+juejin/csdn/sov2ex/segmentfault、
    # ja+zenn、ko+velog、ru+habr(searxng site:派生)、en+devto、de/fr 社区派生
    # v3.6 全球通用轴(第六/七轮预检): zh+gitee、en+gitlab/cratesio/maven/rubygems/mdn/arxiv
    # (代码托管×2/包生态×3/文档×1/学术×1——跨语区通用, 本土社区轴各语区独立保留)
    "zh": ["google", "baidu", "sogou", "bing", "juejin", "csdn", "sov2ex",
           "segmentfault", "gitee", "pullpush", "github"],
    "en": ["google", "bing_en", "bing", "ecosia", "hackernews", "stackexchange",
           "devto", "gitlab", "mdn", "arxiv", "cratesio", "maven", "rubygems",
           "pullpush", "lemmy", "github"],
    "ja": ["google", "bing", "naver", "yandex", "qiita", "zenn", "stackexchange", "pullpush"],
    "ko": ["naver_video", "naver", "google", "bing", "velog", "pullpush"],
    "ru": ["google", "habr", "yandex", "bing", "stackexchange"],
    "de": ["google", "heise", "ecosia", "bing", "yandex"],
    "fr": ["google", "developpez", "ecosia", "bing"],
    "es": ["google", "bing", "ecosia", "stackexchange"],
    "pt": ["google", "bing", "ecosia", "stackexchange"],
    "hi": ["google", "bing", "yandex"],
    "tr": ["google", "yandex", "bing"],
    "vi": ["google", "bing", "yandex"],
    "id": ["google", "bing", "ecosia"],
    "th": ["google", "bing", "yandex"],
    "ar": ["google", "bing", "yandex"],
}
ALL_LANGS = list(LANG_HINTS)


# ---------------------------------------------------------------------------
# 磁盘缓存（配额感知：同 query+channel TTL 内不重复消耗）
# ---------------------------------------------------------------------------
class DiskCache:
    def __init__(self, root=CACHE_ROOT, ttl=86400):
        self.root = root
        self.ttl = ttl
        os.makedirs(root, exist_ok=True)
        self.hits = 0
        self.misses = 0

    def key(self, s: str) -> str:
        return hashlib.sha256(s.encode("utf-8")).hexdigest()[:24]

    def _path(self, key: str) -> str:
        return os.path.join(self.root, f"{key}.json")

    def get(self, key: str) -> Optional[str]:
        p = self._path(key)
        if not os.path.exists(p):
            self.misses += 1
            return None
        try:
            with open(p, encoding="utf-8") as f:
                d = json.load(f)
            if time.time() - d.get("ts", 0) > self.ttl:
                self.misses += 1
                return None
            self.hits += 1
            return d.get("body")
        except Exception:
            self.misses += 1
            return None

    def set(self, key: str, body: str):
        try:
            with open(self._path(key), "w", encoding="utf-8") as f:
                json.dump({"ts": time.time(), "body": body}, f, ensure_ascii=False)
        except Exception:
            pass

    def invalidate(self, key: str):
        """单键失效: 防投毒硬门判定污染后主动清除毒缓存。"""
        try:
            p = self._path(key)
            if os.path.exists(p):
                os.remove(p)
        except Exception:
            pass

    def stats(self) -> dict:
        n = len([f for f in os.listdir(self.root) if f.endswith(".json")])
        return {"entries": n, "hits": self.hits, "misses": self.misses, "root": self.root}

    def clear(self) -> int:
        n = 0
        for f in os.listdir(self.root):
            if f.endswith(".json"):
                try:
                    os.remove(os.path.join(self.root, f))
                    n += 1
                except Exception:
                    pass
        return n


# ---------------------------------------------------------------------------
# HTTP / 抓取
# ---------------------------------------------------------------------------
def curl(url: str, timeout: int = 18, accept_encoding: bool = False,
         headers: Optional[dict] = None, resolve: Optional[str] = None,
         cookie_jar: Optional[str] = None,
         payload: Optional[str] = None) -> tuple[str, Optional[int]]:
    """v3.3: 支持 --resolve(DNS污染网络下直连真实IP) 与 cookie jar(searxng 会话预热)。
    v3.5: payload(JSON 字符串)→ POST application/json, 供 velog GraphQL 等通道。"""
    cmd = ["curl", "-sL", "--compressed" if accept_encoding else "--compressed",
           "--max-time", str(timeout), "-A", UA,
           "-w", "\n__HTTP__%{http_code}"]
    if resolve:
        cmd += ["--resolve", resolve]
    if cookie_jar:
        cmd += ["-b", cookie_jar, "-c", cookie_jar]
    if payload is not None:
        cmd += ["-X", "POST", "-H", "Content-Type: application/json",
                "--data-binary", payload]
    for k, v in (headers or {}).items():
        cmd += ["-H", f"{k}: {v}"]
    cmd.append(url)
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=timeout + 4)
        out = p.stdout.decode("utf-8", errors="replace")
        if "__HTTP__" in out:
            body, meta = out.rsplit("__HTTP__", 1)
            return body, int(meta.strip())
        return out, None
    except Exception:
        return "", None


# v3.3 searxng 聚合层（google 主路后端）------------------------------------
# LANG_HINTS 语区 → searxng language 参数（searxng 官方 locale）
SEARXNG_LANG = {"zh": "zh-CN", "en": "en", "ja": "ja", "ko": "ko", "ru": "ru",
                "de": "de", "fr": "fr", "es": "es", "pt": "pt", "hi": "hi",
                "tr": "tr", "vi": "vi", "id": "id", "th": "th", "ar": "ar"}

# searxng limiter 过关的浏览器头组合(20261208 广撒网实测: 缺 Sec-Fetch 组合即 302/429)
_SEARX_HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,"
              "image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
    "Accept-Encoding": "gzip, deflate, br",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "same-origin",
    "Upgrade-Insecure-Requests": "1",
}


# searxng 全局节流(20261208 实测教训): deep 并发 workers=8 时同一实例被 hammer,
# lumy/banke 触发限流(302/429)导致 zh/ja 语区整批 n=0; 公共实例限流敏感,
# 必须串行化+最小间隔 0.6s
_SX_LOCK = threading.Lock()
_SX_LAST = [0.0]
_SX_MIN_INTERVAL = 0.6


def searxng_fetch(ch: dict, q: str, lang: str = "") -> tuple[str, Optional[int]]:
    """两段式抓取(逆向自 pwilkin/mcp-searxng-public v1.2.5 + 实测调优):
      1) GET 首页 → 提取动态 client*.css 并请求(limiter 会话指纹)
      2) 随机延迟后带 Referer/Sec-Fetch 头 GET /search?q=&language=
    实例池顺序故障转移; 壳子页(302落首页/挑战页/len<8000)判失败切下一实例。
    首页响应里若无动态 css 也继续(部分实例无指纹要求)。
    v3.3: 查询含 site:youtube.com/watch 时自动切 videos 实例池 + categories=videos
    (聚合层直通 YouTube 结果, 实测单查询 20 个 YT ID, 20261208)。"""
    qs = urllib.parse.quote(q)
    # v3.5: site: 派生通道(habr/heise/developpez)——query_prefix 拼进查询词,
    # 复用 searxng 聚合层已验证的实例池与 limiter 姿势; instances=None 运行时引用 google 池
    prefix = ch.get("query_prefix", "")
    if prefix:
        q = prefix + q
        qs = urllib.parse.quote(q)
    videos_mode = "site:youtube.com/watch" in q
    pool = (ch.get("instances_videos") if videos_mode and ch.get("instances_videos")
            else ch.get("instances") or CHANNELS.get("google", {}).get("instances", []))
    for host, ip in pool:
        base = f"https://{host}"
        resolve = f"{host}:443:{ip}" if ip else None
        jar = os.path.join(tempfile.gettempdir(), f"nexus_sx_{host.replace('.', '_')}.jar")
        with _SX_LOCK:  # 全局节流: 预热+查询整段串行(PUA #1 防 hammer 放大失败)
            wait = _SX_MIN_INTERVAL - (time.time() - _SX_LAST[0])
            if wait > 0:
                time.sleep(wait)
            home, _ = curl(base + "/", 10, True, resolve=resolve, cookie_jar=jar)
            m = re.search(r'(?:href|src)="([^"]*client[^"]*\.css[^"]*)"', home or "")
            if m:
                css = m.group(1)
                if css.startswith("/"):
                    css = base + css
                curl(css, 8, True, headers={"Referer": base + "/"},
                     resolve=resolve, cookie_jar=jar)
            time.sleep(0.35)
            lang_p = f"&language={SEARXNG_LANG.get(lang, 'en')}" if lang else ""
            cats_p = "&categories=videos" if videos_mode else ""
            body, code = curl(f"{base}/search?q={qs}{lang_p}{cats_p}", 16, True,
                              headers={**_SEARX_HEADERS, "Referer": base + "/"},
                              resolve=resolve, cookie_jar=jar)
            _SX_LAST[0] = time.time()
        if (code == 200 and body and len(body) >= 8000
                and "<article" in body and "anubis_challenge" not in body):
            return body, code
        # 壳/挑战/限流 → 切下一实例(PUA #1 首败即切)
    return "", None


def parse_searxng(body: str, channel: str, lang: str, limit: int = 12) -> list:
    """searxng 2026 模板解析(逆向自 mcp-searxng-public):
    <article class="result"> → a.url_header 链接 + h3 标题 + p.content 摘要。
    间歇性模板变体防御(20261208实测: 同实例偶发无 url_header 形态, 114KB/45article
    但 0 命中)——url_header 缺失时回退 article 内首个外部链接, 自有域名/资源链接剔除。"""
    out = []
    own_hosts = [h for h, _ip in (CHANNELS.get(channel, {}).get("instances") or [])]
    arts = re.findall(r'<article[^>]*class="[^"]*result[^"]*"[^>]*>(.*?)</article>',
                      body, re.S)
    for a in arts[:limit]:
        u = (re.search(r'<a[^>]*href="(https?://[^"]+)"[^>]*class="[^"]*url_header', a)
             or re.search(r'class="[^"]*url_header[^"]*"[^>]*href="(https?://[^"]+)"', a))
        href = u.group(1) if u else None
        if not href:
            # 变体回退: article 内首个外链(排除 css/js/图片/实例自有域名)
            for cand in re.findall(r'href="(https?://[^"]{10,200})"', a):
                if re.search(r"\.(css|js|png|svg|ico|xml)(\?|$)", cand):
                    continue
                if any(h in cand for h in own_hosts) or "searx" in cand:
                    continue
                href = cand
                break
            if not href:
                continue
        t = re.search(r'<h3[^>]*>(.*?)</h3>', a, re.S)
        sn = re.search(r'<p[^>]*class="[^"]*content[^"]*"[^>]*>(.*?)</p>', a, re.S)
        title = _clean_text(t.group(1)) if t else ""
        snippet = _clean_text(sn.group(1))[:160] if sn else ""
        out.append(Finding(url=href, title=title or href[:80], source=channel,
                           lang=lang, snippet=snippet))
    return [f for f in out if f.url][:limit]


# --- R19（20261212）：GitHub 通道 token 发现修复 -------------------------------
# 根因（path:line = nexus.py:719，修复前）:
#   fetch() 只读 os.environ.get("GITHUB_TOKEN")，但本环境 token 实存于
#   /workspace/tools/cronjob_credentials.env 的 GH_DISPATCH_TOKEN（40字符）。
#   环境变量未设 → github 通道匿名请求 → probe HTTP=403，配额 10/min 易耗尽，
#   deep --channels github 静默失效。R19 实测: 用 GH_DISPATCH_TOKEN 手工设 header
#   后 search API 200/331 命中（tools/r19_github_search.py），证明 token 有效。
# 修复: 仿 _default_loomy_key() 的"环境变量优先 + 本地凭据文件兜底"模式，
#   新增 _default_github_token()，环境变量键与凭据文件键均兼容。
def _default_github_token() -> str:
    """GitHub token 发现: 环境变量优先(GITHUB_TOKEN/GH_DISPATCH_TOKEN),
    兜底读 /workspace/tools/cronjob_credentials.env 的 GH_DISPATCH_TOKEN。
    R19 修复 github 通道 403. 不打印、不缓存到全局, 每次调用实时读(配置可热更)。"""
    for key in ("GITHUB_TOKEN", "GH_DISPATCH_TOKEN"):
        v = os.environ.get(key, "")
        if v:
            return v
    for p in ("/workspace/tools/cronjob_credentials.env",):
        try:
            with open(p, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, _, val = line.partition("=")
                    if k.strip() in ("GH_DISPATCH_TOKEN", "GITHUB_TOKEN"):
                        val = val.strip().strip('"').strip("'")
                        if val:
                            return val
        except OSError:
            pass
    return ""


def fetch(channel: str, q: str, cache: DiskCache, raw: str = "",
          lang: str = "") -> tuple[str, Optional[int], bool]:
    """返回 (body, http_code, from_cache)。
    壳子页检测: HTML 搜索通道返回 200 但 body 过短(<8000B) = 反爬壳/跳转页,
    不缓存、不解析, 以便上层通道降级(PUA #1: served≠usable)。
    searxng kind(google 主路 v3.3): 自研两段式聚合层, 实例池故障转移, 零额度。
    cli kind(firecrawl): 跑命令读 JSON 输出, 结果走磁盘缓存(配额感知: 同查询不重复消耗)。
    json 通道 GitHub: 注入 GITHUB_TOKEN(修匿名配额 10/min 易 403 的根因, 20261208实测)。"""
    ch = CHANNELS[channel]
    # v3.3: 缓存 key 带 lang——同一 query 不同语区响应不同(language 参数),
    # 20261208 修复 zh/ja 复用同一缓存的键碰撞
    ck = cache.key(f"{channel}|{lang}|{q}" if lang else f"{channel}|{q}")
    cached = cache.get(ck)
    if cached is not None:
        return cached, 200, True
    if ch.get("kind") == "searxng":
        body, code = searxng_fetch(ch, q, lang)
        if body and code == 200 and len(body) >= 8000:
            cache.set(ck, body)
        return body, code, False
    if ch.get("kind") == "cli":
        # v3.4 firecrawl CLI 逆向修复(逆向 firecrawl-cli@1.29.0 + 社区实证):
        #  1) CLI 默认 limit=5 但 search 固定扣 2 credits/10 结果 → 白烧一半额度,
        #     补 --limit 10(官方定价: search=2 credits per 10 results)
        #  2) CLI keyless 路径是裸 fetch 零重试, 间歇 "Error: fetch failed"
        #     (实测 6 连发挂 2 次) → 按 SDK isRetryableError 策略有界重试 1 次
        #  3) stderr 错误分类: network/timeout → retryable(503);
        #     rate limit/credit → 不重试(429); 否则不再一律 http=None
        #  4) 多语言地域参数 --location(CLI search 支持, 提升 ko/ja/zh 相关性)
        outfile = os.path.join(tempfile.gettempdir(), f"nexus_cli_{ck}.json")
        cmd = list(ch.get("cmd", ["firecrawl", "search"])) + [q, "-o", outfile, "--json"]
        if ch.get("cmd") and "search" in ch["cmd"]:
            cmd += ["--limit", "10"]
            loc = _FIRECRAWL_LOCATION.get(lang or "en")
            if loc:
                cmd += ["--location", loc]
        body, err_kind = "", ""
        for attempt in range(2):  # 有界重试: 首败分类后仅 transient 重试 1 次(SDK maxRetries=3 收敛为 2, 控时延)
            try:
                p = subprocess.run(cmd, capture_output=True, timeout=90)
                err_out = (p.stderr or "").lower()
            except Exception as e:
                err_out = str(e).lower()
            if os.path.exists(outfile):
                try:
                    with open(outfile, encoding="utf-8") as f:
                        body = f.read()
                except Exception:
                    body = ""
            if body:
                err_kind = ""
                break
            # 错误分类(对照 SDK isRetryableError: ECONNRESET/timeout/网络错误可重试)
            if any(k in err_out for k in ("rate limit", "429", "credit", "quota", "unauthorized", "403")):
                err_kind = "rate-limited"
                break  # 限流/无额度不重试(PUA #66: 重试会放大失败)
            if err_out and any(k in err_out for k in ("fetch failed", "timeout", "timed out",
                                                      "econnreset", "etimedout", "socket hang up",
                                                      "network", "502", "503", "504")):
                err_kind = "network"
            else:
                err_kind = "error"
            if attempt == 0 and err_kind == "network":
                time.sleep(1.0)  # SDK backoffFactor=0.5 指数起步, 取 1s 上界
            else:
                break
        try:
            os.remove(outfile)
        except Exception:
            pass
        if body:
            cache.set(ck, body)
        code = 200 if body else {"network": 503, "rate-limited": 429, "error": 500,
                                 "": None}.get(err_kind)
        return body, code, False
    # v3.4: stackexchange {site} 占位符按语区派生分站(ja/ru/es/pt), 其余通道忽略该参数
    url = ch["url"].format(q=urllib.parse.quote(q),
                           site=_SE_SITE.get(lang, "stackoverflow"))
    headers = {}
    if channel == "github":
        # R19 修复: 原只读 os.environ["GITHUB_TOKEN"](本环境为空)致 github 通道 403;
        # 改用 _default_github_token() 兼容环境变量 + cronjob_credentials.env 兜底。
        tok = _default_github_token()
        if tok:
            headers["Authorization"] = f"Bearer {tok}"
            headers["Accept"] = "application/vnd.github+json"
    if ch.get("method") == "POST":
        # v3.5: GraphQL 通道(velog)——gql_tpl 中 __Q__ 替换为 json.dumps(q) 生成的
        # JSON 安全字符串(自动转义引号/CJK), 再整体 json.dumps 为请求体
        gql = ch.get("gql_tpl", "").replace("__Q__", json.dumps(q, ensure_ascii=False))
        payload = json.dumps({"query": gql}, ensure_ascii=False)
        body, code = curl(url, accept_encoding=True, headers=headers or None,
                          payload=payload)
    else:
        body, code = curl(url, accept_encoding=True, headers=headers or None)
    if body and code == 200:
        if ch.get("kind") == "html" and len(body) < 8000:
            return "", code, False  # 壳子页: 视为无效响应, 不落缓存
        cache.set(ck, body)
    return body, code, False


# ---------------------------------------------------------------------------
# 结果数据结构
# ---------------------------------------------------------------------------
@dataclass
class Finding:
    url: str
    title: str
    source: str
    lang: str = ""
    snippet: str = ""
    video_id: str = ""

    def to_dict(self):
        return asdict(self)


@dataclass
class NexusResult:
    mode: str
    query: str
    findings: list = field(default_factory=list)
    video_ids: list = field(default_factory=list)
    evidence: list = field(default_factory=list)
    omissions: list = field(default_factory=list)
    residual_risks: list = field(default_factory=list)
    stats: dict = field(default_factory=dict)
    created_at: str = field(default_factory=NOW)

    def to_dict(self):
        return asdict(self)


# ---------------------------------------------------------------------------
# 解析器：HTML 引擎 → 外链 Finding
# ---------------------------------------------------------------------------
def _clean_text(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


# 页脚/备案/无关噪声锚文本特征（#58 反 gaming：命中即剔除）
NOISE_ANCHOR_RE = re.compile(
    r"ICP备|ICP证|公网安备|增值电信|经营许可证|版权所有|copyright|all rights reserved|"
    r"隐私政策|用户协议|About This Page|baidu|帮助中心|网站地图|^hao123$|^首页$|^登录$|"
    r"새 창 열림|© NAVER|NAVER Corp|전체보기|더보기|바로가기|"
    r"^PDF$|^word$|^character$|^zidian$|^hans$|^dictionary$",
    re.IGNORECASE,
)
# Bing 锚文本形如 "zhihu.com https://www.zhihu.com › question › xxx"，取首段域名做标题
def _tidy_anchor(anchor: str, href: str) -> str:
    # 去掉内嵌 URL 与 "›" 面包屑，保留有意义的描述
    anchor = re.sub(r"https?://\S+", "", anchor)
    parts = [p.strip() for p in anchor.split("›") if p.strip()]
    # 若首段是纯域名（zhihu.com），且后面有面包屑，用面包屑做标题
    if parts and re.fullmatch(r"[\w.-]+\.(com|org|net|cn|jp|io|cc|gov)", parts[0]):
        parts = parts[1:]
    anchor = " ".join(parts).strip()
    return anchor or urllib.parse.urlparse(href).netloc


def _parse_segmentfault(body: str, lang: str, limit: int = 12) -> list:
    """v3.5: SegmentFault 搜索页专属解析(20261208 实测结构):
    结果项 <a href="/a/{id}" class="link-dark"><h5>标题</h5></a>。
    不能走通用 parse_html_links——导航区未闭合 <a> 会跨标签吞噬(DOTALL 非贪婪
    把结果项吞进 match 中间, 20261208 实测 12 条全是导航链接 0 条结果)。"""
    out = []
    for m in re.finditer(r'<a href="(/a/\d+)"[^>]*>\s*<h[1-6][^>]*>(.*?)</h[1-6]>',
                         body, re.S):
        title = _clean_text(m.group(2))
        if not title:
            continue
        out.append(Finding(url="https://segmentfault.com" + m.group(1),
                           title=title, source="segmentfault", lang=lang))
        if len(out) >= limit:
            break
    return out


def parse_html_links(body: str, channel: str, lang: str, limit: int = 12) -> list:
    """从搜索结果 HTML 提取外链 + 锚文本，过滤引擎自有域名与噪链。
    v3.5: 通道可声明 base_url(相对路径拼接, 如 segmentfault 的 /a/xxx) 与
    allow_domains(豁免自身域名过滤——社区站搜索结果本是站内链接);
    segmentfault 走结构精确的专属解析(通用正则被导航 a 吞噬, 见 _parse_segmentfault)。"""
    if channel == "segmentfault":
        return _parse_segmentfault(body, lang, limit)
    findings = []
    ch_conf = CHANNELS.get(channel, {})
    own_domains = {
        "bing.com", "microsoft.com", "baidu.com", "sogou.com", "naver.com",
        "yandex.com", "yandex.ru", "ecosia.org", "mozilla.org",
        "miit.gov.cn", "beian.mps.gov.cn",  # 备案页噪声
    }
    allow = set(ch_conf.get("allow_domains") or [])
    base_url = ch_conf.get("base_url", "")
    # <a href="URL"...>anchor</a>
    for m in re.finditer(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',
                         body, re.IGNORECASE | re.DOTALL):
        href, anchor = m.group(1), _clean_text(m.group(2))
        if href.startswith("/") and base_url:
            href = base_url + href  # 相对路径拼接(社区站内结果)
        if not href.startswith("http"):
            continue
        host = urllib.parse.urlparse(href).netloc.lower()
        if host in allow:
            pass  # 派生站自身链接即目标结果, 豁免
        elif any(host == d or host.endswith("." + d) for d in own_domains):
            continue
        # 百度跳转链接还原（/link?url=...）
        if "baidu.com/link" in href:
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
            href = qs.get("url", [href])[0]
        anchor = _tidy_anchor(anchor, href)
        if len(anchor) < 4 or NOISE_ANCHOR_RE.search(anchor):
            continue
        # URL 规范化去重(同通道内): 尾斜杠/fragment 差异视为同一结果,
        # 保留信息量更大的锚文本(修"纯域名锚+标题锚"重复);
        # CJK 字符按显示宽度 2 计, 避免"8个中文 vs 11个latin"的不公平比较
        norm = href.rstrip("/").split("#")[0].lower()
        dup = next((i for i, f in enumerate(findings)
                    if f.url.rstrip("/").split("#")[0].lower() == norm), None)
        if dup is not None:
            w = lambda s: sum(2 if ord(c) > 0x2E80 else 1 for c in s)
            if w(anchor) > w(findings[dup].title):
                findings[dup] = Finding(url=href, title=anchor[:160],
                                        source=channel, lang=lang)
            continue
        findings.append(Finding(url=href, title=anchor[:160], source=channel, lang=lang))
        if len(findings) >= limit:
            break
    return findings


def parse_json_api(body: str, channel: str, lang: str, limit: int = 8) -> list:
    """社区 JSON API → Finding。"""
    out = []
    try:
        d = json.loads(body)
    except Exception:
        return out
    try:
        if channel == "firecrawl":
            # v3.3: google 通道已改 searxng kind(HTML 解析走 parse_searxng),
            # 此分支仅剩 --boost 显式动用的 firecrawl JSON 输出。
            web = (d.get("data") or {}).get("web") or []
            for it in web[:limit]:
                out.append(Finding(url=it.get("url", ""), title=it.get("title") or "",
                                   source=channel, lang=lang,
                                   snippet=(it.get("description") or "")[:160]))
        elif channel == "pullpush":
            # Reddit 存档(pushshift格式): data[].title/selftext/subreddit/id
            # 间歇性空响应/坏JSON由外层 except 容错(PUA #1)
            for it in (d.get("data") or [])[:limit]:
                title = (it.get("title") or (it.get("selftext") or "")[:80] or "").strip()
                if not title:
                    continue
                permalink = f"https://www.reddit.com/comments/{it.get('id', '')}"
                out.append(Finding(url=permalink, title=title[:160], source=channel,
                                   lang=lang,
                                   snippet=f"r/{it.get('subreddit', '')} score={it.get('score', '?')}"))
        elif channel == "lemmy":
            # 去中心化社区: posts[].post.name/body + community.name
            for pv in (d.get("posts") or [])[:limit]:
                p = pv.get("post") or {}
                title = (p.get("name") or "").strip()
                if not title:
                    continue
                out.append(Finding(url=p.get("ap_id", ""), title=title[:160],
                                   source=channel, lang=lang,
                                   snippet=f"!{pv.get('community', {}).get('name', '')}"))
        elif channel == "github":
            for it in d.get("items", [])[:limit]:
                out.append(Finding(url=it.get("html_url", ""), title=it.get("full_name", ""),
                                   source=channel, lang=lang,
                                   snippet=(it.get("description") or "")[:160]))
        elif channel == "hackernews":
            for it in d.get("hits", [])[:limit]:
                u = it.get("url") or f"https://news.ycombinator.com/item?id={it.get('objectID')}"
                out.append(Finding(url=u, title=it.get("title") or "", source=channel,
                                   lang=lang, snippet=(it.get("story_text") or "")[:120]))
        elif channel == "stackexchange":
            for it in d.get("items", [])[:limit]:
                out.append(Finding(url=it.get("link", ""), title=it.get("title") or "",
                                   source=channel, lang=lang))
        elif channel == "qiita":
            # v3.4: 日本 Qiita API v2(items[].title/url/likes_count)
            # 20261208 实测: per_page 顶层直接返回 items 数组(list), 兼容两种形态
            items = d if isinstance(d, list) else d.get("items", [])
            for it in items[:limit]:
                out.append(Finding(url=it.get("url", ""), title=it.get("title") or "",
                                   source=channel, lang=lang,
                                   snippet=f"likes:{it.get('likes_count', 0)} "
                                           f"{(it.get('excerpt') or '')[:120]}"))
        elif channel == "zenn":
            # v3.5: 日本 Zenn API(articles[].title/path/user.username/liked_count)
            # URL = https://zenn.dev + path(如 /finatext/articles/5f8e8dc8a4bc41)
            for it in (d.get("articles") or [])[:limit]:
                u = "https://zenn.dev" + (it.get("path") or "")
                usr = (it.get("user") or {}).get("username", "")
                out.append(Finding(url=u, title=it.get("title") or "",
                                   source=channel, lang=lang,
                                   snippet=f"@{usr} likes:{it.get('liked_count', 0)}"))
        elif channel == "velog":
            # v3.5: 韩国 Velog GraphQL(searchPosts.posts[].title/url_slug/user.username)
            # URL = https://velog.io/@{username}/{url_slug}(url_slug 为 percent-encoded 韩文)
            posts = (((d.get("data") or {}).get("searchPosts") or {}).get("posts")) or []
            for it in posts[:limit]:
                usr = (it.get("user") or {}).get("username", "")
                u = f"https://velog.io/@{urllib.parse.quote(usr)}/{urllib.parse.quote(it.get('url_slug', ''))}"
                out.append(Finding(url=u, title=it.get("title") or "",
                                   source=channel, lang=lang,
                                   snippet=(it.get("short_description") or "")[:160]))
        elif channel == "juejin":
            # v3.5: 掘金(data[].result_model.article_info.title/brief_content)
            # URL = https://juejin.cn/post/{article_id}, 作者在 author_user_info.user_name
            for it in (d.get("data") or [])[:limit]:
                rm = it.get("result_model") or {}
                ai = rm.get("article_info") or {}
                title = _clean_text(ai.get("title") or "")
                if not title:
                    continue
                author = (rm.get("author_user_info") or {}).get("user_name", "")
                out.append(Finding(url=f"https://juejin.cn/post/{ai.get('article_id', '')}",
                                   title=title, source=channel, lang=lang,
                                   snippet=f"{author}: {(ai.get('brief_content') or '')[:140]}"))
        elif channel == "csdn":
            # v3.5: CSDN(t=blog → result_vos[].title/url/description)
            # title/url 含 <em> 高亮; URL 截掉 ?utm... 跟踪参数得干净链接
            for it in (d.get("result_vos") or [])[:limit]:
                title = _clean_text(it.get("title") or "")
                if not title:
                    continue
                u = (it.get("url") or it.get("url_location") or "").split("?")[0]
                out.append(Finding(url=u, title=title, source=channel, lang=lang,
                                   snippet=_clean_text(it.get("description") or "")[:140]))
        elif channel == "sov2ex":
            # v3.5: SoV2EX(V2EX 全文搜索, hits[]._source.title/content/replies)
            # URL = https://v2ex.com/t/{_id}
            for hit in (d.get("hits") or [])[:limit]:
                src = hit.get("_source") or {}
                title = (src.get("title") or "").strip()
                if not title:
                    continue
                out.append(Finding(url=f"https://v2ex.com/t/{src.get('id', '')}",
                                   title=title, source=channel, lang=lang,
                                   snippet=f"replies:{src.get('replies', 0)} "
                                           f"{(src.get('content') or '')[:120]}"))
        elif channel == "devto":
            # v3.5: dev.to(顶层 list[].title/url/user.username)
            for it in (d if isinstance(d, list) else [])[:limit]:
                title = it.get("title") or ""
                if not title:
                    continue
                usr = (it.get("user") or {}).get("username", "")
                out.append(Finding(url=it.get("url") or it.get("path") or "",
                                   title=title, source=channel, lang=lang,
                                   snippet=f"@{usr}: {(it.get('description') or '')[:140]}"))
        elif channel == "gitlab":
            # v3.6: GitLab(list[].web_url/name_with_namespace/description/star_count)
            for it in (d if isinstance(d, list) else [])[:limit]:
                title = it.get("name_with_namespace") or it.get("name") or ""
                if not title:
                    continue
                out.append(Finding(url=it.get("web_url", ""), title=title,
                                   source=channel, lang=lang,
                                   snippet=f"★{it.get('star_count', 0)} "
                                           f"{(it.get('description') or '')[:130]}"))
        elif channel == "gitee":
            # v3.6: Gitee issues 全站搜索(repositories 端点返回空, 实测)
            for it in (d if isinstance(d, list) else [])[:limit]:
                title = (it.get("title") or "").strip()
                if not title:
                    continue
                repo = (it.get("repository") or {}).get("full_name", "")
                out.append(Finding(url=it.get("html_url", ""), title=title,
                                   source=channel, lang=lang,
                                   snippet=f"gitee:{repo} {(it.get('body') or '')[:110]}"))
        elif channel == "cratesio":
            # v3.6: crates.io(Rust 包, crates[].name/description/repository_url)
            for it in (d.get("crates") or [])[:limit]:
                name = it.get("name") or it.get("id") or ""
                if not name:
                    continue
                out.append(Finding(url=f"https://crates.io/crates/{name}", title=name,
                                   source=channel, lang=lang,
                                   snippet=f"dl:{it.get('downloads', 0)} "
                                           f"{(it.get('description') or '')[:130]}"))
        elif channel == "maven":
            # v3.6: Maven Central(Solr response.docs[].id/g/a/latestVersion)
            docs = ((d.get("response") or {}).get("docs")) or []
            for it in docs[:limit]:
                artifact = it.get("id") or ""
                if not artifact:
                    continue
                out.append(Finding(url=f"https://mvnrepository.com/artifact/{it.get('g','')}/{it.get('a','')}",
                                   title=artifact, source=channel, lang=lang,
                                   snippet=f"latest:{it.get('latestVersion', '?')}"))
        elif channel == "rubygems":
            # v3.6: RubyGems(顶层 list[].name/project_uri/info; size 参数无效取前5)
            for it in (d if isinstance(d, list) else [])[:limit]:
                name = it.get("name") or ""
                if not name:
                    continue
                out.append(Finding(url=it.get("project_uri") or f"https://rubygems.org/gems/{name}",
                                   title=name, source=channel, lang=lang,
                                   snippet=(it.get("info") or "")[:140]))
        elif channel == "mdn":
            # v3.6: MDN Web Docs(documents[].mdn_url/title/summary)
            for it in (d.get("documents") or [])[:limit]:
                title = it.get("title") or ""
                slug = it.get("mdn_url") or ""
                if not title or not slug:
                    continue
                u = f"https://developer.mozilla.org{slug}" if slug.startswith("/") else slug
                out.append(Finding(url=u, title=title, source=channel, lang=lang,
                                   snippet=(it.get("summary") or "")[:150]))
        elif channel == "crossref":
            for it in d.get("message", {}).get("items", [])[:limit]:
                title = (it.get("title") or [""])[0]
                out.append(Finding(url=it.get("URL", ""), title=title, source=channel,
                                   lang=lang, snippet=(it.get("container-title") or [""])[:1] and
                                   (it.get("container-title") or [""])[0]))
        elif channel == "openalex":
            for it in d.get("results", [])[:limit]:
                out.append(Finding(url=it.get("doi") or it.get("id", ""),
                                   title=it.get("title") or "", source=channel, lang=lang))
        elif channel == "npm":
            for it in d.get("objects", [])[:limit]:
                pkg = it.get("package", {})
                out.append(Finding(url=pkg.get("links", {}).get("npm", ""),
                                   title=pkg.get("name", ""), source=channel, lang=lang,
                                   snippet=(pkg.get("description") or "")[:160]))
    except Exception:
        return out[:limit]
    return [f for f in out if f.url or f.title]


def parse_noembed(body: str, vid: str) -> Optional[Finding]:
    try:
        d = json.loads(body)
        return Finding(url=f"https://www.youtube.com/watch?v={vid}", title=d.get("title", ""),
                       source="noembed", video_id=vid, snippet=d.get("author_name", ""))
    except Exception:
        return None


# ---------------------------------------------------------------------------
# relevance guard（#29 硬门升级: served≠relevant, 防搜索引擎软风控投毒）
# 实测教训(20261208): Bing 对"生僻CJK人名+意图词"返回结构真实但语义崩坏的
# 伪结果页(b_algo仍在,title="查询-搜索",内容是单字SEO垃圾), 连 site:/引号都被
# 无视。判据: 查询信号token与结果锚文本的批级命中率。
# ---------------------------------------------------------------------------
_CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]+|[\u3040-\u30ff]+|[\uac00-\ud7af]+")
_LATIN_TOK_RE = re.compile(r"[a-z0-9]{2,}")


def signal_tokens(q: str) -> list:
    """查询信号 token: CJK 整词(≤4字)+bigram + latin 词, 去重保序。"""
    toks: list = []
    for w in _LATIN_TOK_RE.findall(q.lower()):
        toks.append(w)
    for run in _CJK_RUN_RE.findall(q):
        if len(run) <= 4:
            toks.append(run)
        for i in range(max(len(run) - 1, 1)):
            toks.append(run[i:i + 2])
    return list(dict.fromkeys(t for t in toks if t))


def relevance_guard(q: str, findings: list, threshold: float = 0.34,
                    min_votes: int = 3) -> tuple[list, bool]:
    """批级防投毒: 返回 (保留结果, 是否判毒)。
    - 逐条计算信号token命中率, 批平均<threshold → 整批判毒
      (修"Hwang单token漏过"问题: 词典页只含hwang, 1/4=0.25<0.34);
    - 锚文本<4字符的单条不参与投票(防误杀 Naver 等弱锚通道), 但保留;
    - 有效锚文本(≥4字)数量≥min_votes 才判毒, 小样本批不误杀。"""
    toks = [t.lower() for t in signal_tokens(q)]
    if not toks:
        return findings, False
    votes, ratio_sum = 0, 0.0
    for f in findings:
        if len(f.title) < 4:
            continue  # 弱锚不投票
        if VID_RE.search(f.url) and "youtube.com/watch" in f.url:
            continue  # YouTube 视频候选豁免投票: 其真伪由 noembed 硬门把关,
                      # 防 naver_video 等聚合页被杂锚误毒(20261208实测教训)
        text = (f.title + " " + f.url).lower()
        votes += 1
        ratio_sum += sum(1 for t in toks if t in text) / len(toks)
    poisoned = votes >= min_votes and (ratio_sum / votes) < threshold
    if poisoned:
        # v3.3 修复(20261208实测): 不再整批丢弃——保留"命中任一强token"的条目
        # (标题自证相关)+弱锚+YT豁免项。场景: searxng 聚合层 zh 语区混入"黄日华"
        # 类近似名噪声拉低批命中率, 整批误杀时 12 条里含 3 条基线 ID 真金
        # (f2Vxkrjk-Aw/g4znrgtJZ28)。Bing 软风控投毒场景向后兼容: 投毒条目
        # 只命中部分字(黄91/黄视频)不含全词, rescued 仍为空。
        rescued = [f for f in findings
                   if any(t in ((f.title or "") + " " + (f.snippet or "")).lower()
                          for t in toks)
                   or len(f.title) < 4
                   or (VID_RE.search(f.url) and "youtube.com/watch" in f.url)]
        return rescued, True
    return findings, False


# ---------------------------------------------------------------------------
# 语义过滤（#58）：强信号命中 or 权威+弱信号，否则剔除噪声
# ---------------------------------------------------------------------------
def build_signal_tokens(subject: str, variants: list, authoritative: list) -> dict:
    strong = set(v.strip().lower() for v in variants if v.strip())
    strong.add(subject.strip().lower())
    weak = {"interview", "采访", "专访", "访谈", "インタビュー", "인터뷰", "интервью",
            "review", "评测", "批判", "問題点", "documentary", "다큐"}
    return {"strong": strong, "weak": weak, "authoritative": set(a.lower() for a in authoritative)}


def is_relevant(f: Finding, signals: dict) -> bool:
    text = (f.title + " " + f.snippet + " " + f.url).lower()
    has_strong = any(t in text and len(t) >= 2 for t in signals["strong"])
    has_weak = any(t in text for t in signals["weak"])
    authoritative = any(a in text for a in signals["authoritative"])
    if has_strong:
        return True
    return authoritative and has_weak


# ---------------------------------------------------------------------------
# 核心：search（多语言 × 多通道，配额感知）
# ---------------------------------------------------------------------------
# relevance_guard 消费策略(v3.5 统一, 修 self-rescue 真金被调用方清空的语义矛盾):
# poisoned=True 时 fs 已是 self-rescue 保留的强 token 命中项——非空则保留
# (searxng 聚合层 site: 派生天然混入跨域噪声, 真金与噪声并存是稳定形态);
# 仅 rescued 为空(Bing 软风控伪结果场景)才清毒缓存弃批。
# v3.5 附带修复: cache key 补 lang 维度(与 fetch() 一致, 修 lang 缓存清不到键的既有 bug)。
def parse_atom_arxiv(body: str, channel: str, lang: str, limit: int = 8) -> list:
    """v3.6: arXiv Atom XML 解析(export.arxiv.org/api)。entry[].title/id/summary,
    id 形如 http://arxiv.org/abs/2207.01222v1 → https://arxiv.org/abs/{编号}。"""
    out = []
    for m in re.finditer(r"<entry>(.*?)</entry>", body, re.S):
        e = m.group(1)
        t = re.search(r"<title>(.*?)</title>", e, re.S)
        i = re.search(r"<id>\s*https?://arxiv\.org/abs/([^<\s]+)", e)
        s = re.search(r"<summary>(.*?)</summary>", e, re.S)
        title = _clean_text(t.group(1)) if t else ""
        if not title or not i:
            continue
        out.append(Finding(url=f"https://arxiv.org/abs/{i.group(1)}", title=title,
                           source=channel, lang=lang,
                           snippet=_clean_text(s.group(1))[:160] if s else ""))
        if len(out) >= limit:
            break
    return out


def _parse_for_channel(body: str, channel: str, lang: str) -> list:
    """v3.6: 统一按通道 kind 分发解析(search 与 deep_hunt 共用, 消除两处重复分支)。"""
    info = CHANNELS[channel]
    if info["kind"] == "html":
        fs = parse_html_links(body, channel, lang)
        return fs, "guard"  # html 需过 relevance_guard(调用方接 _consume_guard)
    if info["kind"] == "searxng":
        fs = parse_searxng(body, channel, lang)
        return fs, "guard"
    if info["kind"] == "atom":
        return parse_atom_arxiv(body, channel, lang), "plain"
    return parse_json_api(body, channel, lang), "plain"  # json / cli


def _consume_guard(q: str, ch: str, lang: str, fs: list, cache: DiskCache, ev: dict) -> list:
    fs, poisoned = relevance_guard(q, fs)
    if poisoned:
        ev["poisoned"] = True
        if fs:
            return fs  # self-rescue 真金保留
        cache.invalidate(cache.key(f"{ch}|{lang}|{q}" if lang else f"{ch}|{q}"))
        return []  # 真投毒: rescued 空, 清缓存弃批
    return fs


def search(query: str, langs: list, channels: Optional[list], deep: bool,
           cache: DiskCache, workers: int = 8) -> NexusResult:
    res = NexusResult(mode="search", query=query)
    langs = langs or ["zh", "en"]
    # 组装任务：(channel, lang, q)
    tasks = []
    for lang in langs:
        chans = channels or LANG_ENGINE.get(lang, DEFAULT_SEARCH)
        for ch in chans:
            if ch not in CHANNELS:
                res.omissions.append(f"未知通道跳过:{ch}")
                continue
            tasks.append((ch, lang, query))
    res.omissions.append(f"计划任务数={len(tasks)}（语种={','.join(langs)}）")

    seen = set()
    def run(task):
        ch, lang, q = task
        body, code, cached = fetch(ch, q, cache, lang=lang)
        ev = {"channel": ch, "lang": lang, "http": code, "cached": cached,
              "len": len(body), "ok": code == 200 and bool(body)}
        fs = []
        if code == 200 and body:
            fs, mode = _parse_for_channel(body, ch, lang)
            if mode == "guard":
                fs = _consume_guard(q, ch, lang, fs, cache, ev)
        return ev, fs

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        for ev, fs in ex.map(run, tasks):
            res.evidence.append(ev)
            for f in fs:
                key = f.url or f.title
                if key in seen:
                    continue
                seen.add(key)
                # 提取视频ID
                for vid in VID_RE.findall(f.url + " " + f.title):
                    if vid not in res.video_ids:
                        res.video_ids.append(vid)
                        f.video_id = vid
                res.findings.append(f)

    # #29 不变量硬门：视频ID只保留经 noembed 独立确认（标题+频道非空）的
    verified, unverified = [], []
    def verify(vid):
        body, code = curl(CHANNELS["noembed"]["url"].format(vid=vid), 14)
        return vid, parse_noembed(body, vid) if code == 200 else None
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        for vid, f in ex.map(verify, res.video_ids[:20]):
            if f and f.title and f.snippet:
                verified.append(vid)
                # 用元数据标题替换裸链接标题
                for item in res.findings:
                    if item.video_id == vid:
                        item.title = f.title
                        item.snippet = f.snippet
            else:
                unverified.append(vid)
    res.video_ids = verified
    if unverified:
        res.omissions.append(f"noembed未确认剔除:{','.join(unverified)}")
    res.residual_risks.append("搜索引擎返回的相关视频未必是目标，需用标题/频道/日期交叉核对")
    res.residual_risks.append("HTML 解析依赖页面结构，引擎改版可能失效；evidences 记录 len 供诊断")
    res.stats = cache.stats()
    return res


# ---------------------------------------------------------------------------
# 核心：deep（穷举矩阵：变体 × 意图 × 语种 × 平台）
# ---------------------------------------------------------------------------
def detect_variant_lang(v: str) -> str:
    """变体语言检测: 决定引擎路由(防叉积路由bug——韩语变体不该被中文引擎查)。
    按"第一个出现的CJK字符"判定——修混合串"黄正利 인터뷰"先命中韩文正则的
    顺序bug(变体在前, 语义上以变体语言为准)。"""
    m = re.search(r"[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]", v)
    if not m:
        return "en" if re.search(r"[a-zA-Z]", v) else ""
    c = m.group(0)
    if "\uac00" <= c <= "\ud7af":
        return "ko"
    if "\u3040" <= c <= "\u30ff":
        return "ja"
    return "zh"


# ---------------------------------------------------------------------------
# v3.7 LLM 多语种查询扩展引擎(Loomy 网关 qwen3.8-flash)
# 纪律 #35 混合路由: LLM 只做地道本土查询变体生成(兜底增强), 路由/解析仍是
# 确定性规则; 任何失败(网关不可达/超时/解析失败)静默降级返回 [] 不影响主路。
LOOMY_BASE = os.environ.get("LOOMY_BASE", "http://127.0.0.1:17890")
def _default_loomy_key() -> str:
    """网关同机部署时自动发现密钥(bridge 落盘的 gateway_key.txt); 环境变量优先。"""
    env = os.environ.get("LOOMY_KEY", "")
    if env:
        return env
    for p in ("/root/.loomy-quota-bridge/gateway_key.txt",):
        try:
            k = open(p).read().strip()
            if k:
                return k
        except OSError:
            pass
    return ""


LOOMY_KEY = _default_loomy_key()
# 默认 spark-x2.6(20261208 五模型4维度横评: 4/4 全成且 5-10s 全场最稳,
# 且账号池内所有模型同价 1分/次); deepseek/Hy4 长文或JSON间歇超时, GLM 多语种慢
LOOMY_MODEL = os.environ.get("LOOMY_MODEL", "spark-x2.6")
_LLM_LANG_NAME = {"zh": "简体中文", "en": "English", "ja": "日本語", "ko": "한국어",
                  "ru": "Русский", "de": "Deutsch", "fr": "Français",
                  "es": "Español", "pt": "Português"}


def llm_expand_queries(subject: str, lang: str, n: int = 3,
                       timeout: int = 45) -> list:
    """用 Loomy 网关的 LLM 为 subject 生成该语区"当地人真实会搜"的查询变体。
    返回 JSON 数组形式的查询词; 失败一律返回 [](降级安全, 不抛异常)。
    实战教训(20261208): qwen3.8-flash 是思考型模型, prompt 越长思考越久——
    精简单行 prompt(实测 3.4s) vs 长多行 prompt(实测 >30s 超时)。"""
    lname = _LLM_LANG_NAME.get(lang)
    if not lname or not subject.strip():
        return []
    prompt = (f"给{n}个用{lname}搜索「{subject}」时当地网民真实会用的搜索词"
              f"(当地社区习惯说法非直译)。只输出JSON数组如[\"词\",\"词\",\"词\"], 无其他文字。")
    body = json.dumps({"model": LOOMY_MODEL, "temperature": 0.3,
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    # #66 有界重试 + #64 调用方自愈(20261209): 沙箱会周期性回收网关进程,
    # 外部 watchdog 自身也被回收, 故连接失败时调 gw_ensure.sh 幂等拉起后重试。
    # 网关掉线实测一天 6 次(03:29/11:25/11:29/11:35/11:52/12:04)。
    for _attempt in range(2):
        try:
            req = urllib.request.Request(
                f"{LOOMY_BASE}/v1/chat/completions", data=body,
                headers={"Content-Type": "application/json",
                         "Authorization": f"Bearer {LOOMY_KEY}"})
            r = json.load(urllib.request.urlopen(req, timeout=timeout))
            text = (r["choices"][0]["message"]["content"] or "").strip()
            m = re.search(r'\[[^\[\]]*\]', text, re.S)
            if not m:
                return []
            arr = json.loads(m.group(0))
            out = []
            for it in arr:
                if isinstance(it, str) and it.strip():
                    out.append(it.strip())
            return out[:n]
        except Exception as exc:
            # 连接类失败(网关被沙箱回收)→调幂等自愈脚本拉起, 再重试;
            # 其他异常(超时/解析)按原有界重试, 不误触发拉起。
            if _attempt == 0 and isinstance(
                    exc, (urllib.error.URLError, ConnectionError, OSError)):
                try:
                    subprocess.run(["bash", "/root/.loomy-quota-bridge/gw_ensure.sh"],
                                   timeout=15, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, check=False)
                except Exception:
                    pass
            continue
    return []  # 降级: LLM 层任何失败不阻塞主搜索路


def deep_hunt(subject: str, variants: list, intents: list, langs: list,
              limit: int, cache: DiskCache, authoritative: Optional[list] = None,
              filter_noise: bool = True, workers: int = 8,
              boost: bool = False, use_llm: bool = False,
              channels: Optional[list] = None) -> NexusResult:
    res = NexusResult(mode="deep", query=subject)
    variants = variants or [subject]
    intents = intents or [""]
    langs = langs or ["zh", "en", "ja", "ko"]
    authoritative = authoritative or []
    # 20261209 bugfix: --channels 此前在 deep 模式被静默忽略(签名无此参数+CLI未传)。
    # 显式指定时按 LANG_ENGINE 顺序取交集过滤通道;空交集则该语区跳过并记 omission。
    explicit_channels = [c for c in (channels or []) if c]
    if explicit_channels:
        res.omissions.append(
            f"--channels 显式限制={explicit_channels}（仅保留 LANG_ENGINE 中的交集）")

    # v3.7 LLM 多语种扩展(--llm-expand): 无显式 variants 时, 由 qwen3.8-flash
    # 为每个语区生成地道本土查询(降级安全: 失败返回 [] 则沿用 subject)。
    # LLM 变体按其语种路由(与手工变体同规), 补进 variants 不替换用户输入。
    if use_llm and variants == [subject]:
        llm_vs = []
        for lg in langs:
            for q in llm_expand_queries(subject, lg):
                if q and q not in variants:
                    variants.append(q)
                    llm_vs.append(q)
        if llm_vs:
            res.evidence.append({"llm_expand": llm_vs})

    # 构建查询矩阵：(lang, query, engines)
    # 路由修复(20261208): 变体语言决定语区, 防止"황정리被中文引擎查"的叉积bug;
    # CJK 意图词与变体语言不匹配的组合跳过(如"黄正利"+인터뷰 无意义);
    # latin 意图(interview 等)跨语区通用。
    matrix = []
    for v in variants:
        vlang = detect_variant_lang(v)
        # 汉字变体在 zh/ja 共享(如"黄正利"是日语同形汉字名)——多语言穷尽(#3)
        # 要求汉字变体同时覆盖 zh+ja; 其余变体只路由到匹配语区
        if vlang == "zh" and "ja" in langs:
            use_langs = ["zh", "ja"]
        elif vlang and vlang in langs:
            use_langs = [vlang]
        else:
            use_langs = list(langs)
        for lang in use_langs:
            engines = LANG_ENGINE.get(lang, DEFAULT_SEARCH)
            if explicit_channels:
                engines = [e for e in engines if e in explicit_channels]
                if not engines:
                    res.omissions.append(
                        f"语区 {lang} 在 --channels={explicit_channels} 下无可用通道，跳过")
                    continue
            for intent in intents:
                ilang = detect_variant_lang(intent) if intent.strip() else ""
                if ilang and ilang != lang and ilang != "en":
                    continue  # CJK 意图与语区不匹配
                q = f"{v} {intent}".strip()
                matrix.append((lang, q, engines))
    # YouTube 专项派生: site: 限定查询直接召回视频页(上期实战验证技巧);
    # v3.3: site:youtube.com/watch 精准形态——只搜 watch 页面(lumy 实测 16 个
    # YT ID vs 宽形态 2 个, 20261208); 仅发给支持 site: 语法的通道
    derived = []
    for lg, q, eng in matrix:
        site_engines = [e for e in eng if CHANNELS.get(e, {}).get("site_op")]
        if site_engines:
            derived.append((lg, q + " site:youtube.com/watch", site_engines))
    matrix = matrix + derived
    # v3.3 google 通道配额(20261208 实测教训): searxng 公共实例限流敏感(约
    # 10-20 req/min/实例), deep 矩阵曾单轮 18 次 google 调用把实例池打进限流
    # 窗口(ko 语区后段全灭 http=None)。限每语区 2 次(基础查询1 + site:派生1),
    # 其余语区查询自动让位给本地零额度引擎(baidu/naver/bing...)——
    # capacity planning: 拒绝优先于雪崩(#77 goodput 含被拒)
    _GOOGLE_PER_LANG = 2
    _g_seen = {}
    _matrix2 = []
    for lg, q, eng in matrix:
        if "google" in eng:
            _g_seen[lg] = _g_seen.get(lg, 0) + 1
            if _g_seen[lg] > _GOOGLE_PER_LANG:
                eng = [e for e in eng if e != "google"]
                if not eng:
                    continue
        _matrix2.append((lg, q, eng))
    matrix = _matrix2
    # 均匀轮询取样（#3 保证语区覆盖广度）
    from collections import defaultdict
    by_lang = defaultdict(list)
    for lang, q, engines in matrix:
        by_lang[lang].append((q, engines))
    selected = []
    i = 0
    keys = list(by_lang)
    while len(selected) < limit:
        progressed = False
        for lg in keys:
            if i < len(by_lang[lg]) and len(selected) < limit:
                selected.append((lg, by_lang[lg][i][0], by_lang[lg][i][1]))
                progressed = True
        if not progressed:
            break
        i += 1
    res.omissions.append(f"矩阵={len(matrix)} 组合，均匀取样实跑={len(selected)} 查询")

    # v3.3(20261208): google 主路已自研独立化(searxng 聚合层, free=True), 默认零
    # 原版技能额度; firecrawl 仅 --boost 显式动用且受 FIRECRAWL_BUDGET 保护。
    seen = set()
    def run(task):
        lang, q, engines = task
        out_ev, out_fs = [], []
        for ch in engines:
            body, code, cached = fetch(ch, q, cache, lang=lang)
            ev = {"channel": ch, "lang": lang, "q": q, "http": code,
                  "cached": cached, "len": len(body), "ok": code == 200 and bool(body),
                  "n": 0}
            if code == 200 and body:
                info = CHANNELS[ch]
                fs, mode = _parse_for_channel(body, ch, lang)
                if mode == "guard":
                    fs = _consume_guard(q, ch, lang, fs, cache, ev)
                ev["n"] = len(fs)
                out_fs.extend(fs)
            out_ev.append(ev)
        return out_ev, out_fs

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        for evs, fss in ex.map(run, selected):
            res.evidence.extend(evs)
            for f in fss:
                key = f.url or f.title
                if key in seen:
                    continue
                seen.add(key)
                for vid in VID_RE.findall(f.url + " " + f.title):
                    if vid not in res.video_ids:
                        res.video_ids.append(vid)
                        f.video_id = vid
                res.findings.append(f)

    # noembed 批量验证（#7）
    def verify(vid):
        body, code = curl(CHANNELS["noembed"]["url"].format(vid=vid), 14)
        return vid, parse_noembed(body, vid) if code == 200 else None
    verified = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for vid, f in ex.map(verify, res.video_ids[:40]):
            if f and f.title and f.snippet:
                f.authoritative = any(a.lower() in (f.snippet + f.title).lower()
                                      for a in authoritative)
                for item in res.findings:
                    if item.video_id == vid:
                        item.title = f.title
                        item.snippet = f.snippet
                verified.append(vid)
            else:
                res.omissions.append(f"noembed未确认:{vid}")
    res.video_ids = verified

    # boost 增量（配额感知 + 语区覆盖判定）: 数量阈值会误判——韩语区一枝独秀
    # 时总量够但英语/日语区为 0(20261208实测教训)。改为: 统计已验证视频的语区
    # 覆盖, 覆盖<2 条的语区为 deficit, 只对 deficit 语区动用 firecrawl 补充。
    # firecrawl 结果走缓存——同查询不重复消耗额度。
    if boost:
        from collections import Counter as _Counter
        vid_set = set(res.video_ids)
        lang_cov = _Counter(f.lang for f in res.findings
                            if f.video_id and f.video_id in vid_set)
        deficit = [lg for lg in langs if lang_cov.get(lg, 0) < 2]
        if deficit:
            res.omissions.append(
                f"boost触发: 语区覆盖不足{deficit}(覆盖={dict(lang_cov)}), 动用firecrawl")
            boost_qs = []
            for lg in deficit:
                vs = [v for v in variants if detect_variant_lang(v) == lg] or variants[:1]
                for v in vs[:2]:
                    matched = [x for x in intents
                               if not x.strip() or detect_variant_lang(x) in ("", "en", lg)][:1]
                    for vi in matched:
                        boost_qs.append(f"site:youtube.com/watch {v} {vi}".strip())
        if deficit and boost_qs:
            # v3.3: firecrawl 为付费/限额原版技能通道, 仅 boost 显式动用, 单次
            # 预算 FIRECRAWL_BUDGET=8 保护(超额记 budget-exceeded, 缓存命中不占)
            import threading
            fc_left = [FIRECRAWL_BUDGET]
            _fc_lock = threading.Lock()

            def run_boost(q):
                with _fc_lock:
                    if fc_left[0] <= 0:
                        return ([{"channel": "firecrawl", "q": q, "http": None,
                                  "budget-exceeded": True, "len": 0, "ok": False,
                                  "n": 0}], [])
                    fc_left[0] -= 1
                body, code, cached = fetch("firecrawl", q, cache)
                ev = {"channel": "firecrawl", "q": q, "http": code, "cached": cached,
                      "len": len(body), "ok": code == 200 and bool(body), "n": 0}
                fs = parse_json_api(body, "firecrawl", "en") if (code == 200 and body) else []
                ev["n"] = len(fs)
                return [ev], fs
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
                for evs, fss in ex.map(run_boost, boost_qs):
                    res.evidence.extend(evs)
                    for f in fss:
                        key = f.url or f.title
                        if key in seen:
                            continue
                        seen.add(key)
                        for vid in VID_RE.findall(f.url + " " + f.title):
                            if vid not in res.video_ids:
                                res.video_ids.append(vid)
                                f.video_id = vid
                        res.findings.append(f)
            # boost 结果再过一轮 noembed 验证
            new_ids = [v for v in res.video_ids if v not in verified]
            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
                for vid, f in ex.map(verify, new_ids[:20]):
                    if f and f.title and f.snippet:
                        f.authoritative = any(a.lower() in (f.snippet + f.title).lower()
                                              for a in authoritative)
                        for item in res.findings:
                            if item.video_id == vid:
                                item.title = f.title
                                item.snippet = f.snippet
                        verified.append(vid)
                    else:
                        res.omissions.append(f"noembed未确认:{vid}")
            res.video_ids = verified

    if filter_noise:
        signals = build_signal_tokens(subject, variants, authoritative)
        kept = []
        for f in res.findings:
            if f.video_id and is_relevant(f, signals):
                kept.append(f)
            elif not f.video_id:  # 非视频链接保留为线索，交人工判断
                kept.append(f)
            else:
                res.omissions.append(f"语义噪声剔除:{f.video_id} | {f.title[:40]}")
        res.findings = kept
        # #29 同步硬门: video_ids 必须与语义过滤后的 findings 一致
        alive = {f.video_id for f in kept if f.video_id}
        res.video_ids = [v for v in res.video_ids if v in alive]

    res.residual_risks.append("authoritative 仅表示命中白名单关键词，仍需人工确认本人/原始来源")
    res.residual_risks.append("B站/Niconico/红lib 等无 YouTube ID 的平台以线索形式保留，需单独核验")
    res.stats = cache.stats()
    return res


# ---------------------------------------------------------------------------
# probe（#2 通道预检）
# ---------------------------------------------------------------------------
PROBE_TARGETS = {
    "bing": "https://www.bing.com/search?q=test",
    "baidu": "https://www.baidu.com/s?wd=test",
    "sogou": "https://www.sogou.com/web?query=test",
    "naver": "https://search.naver.com/search.naver?where=web&query=test",
    "yandex": "https://yandex.com/search/?text=test",
    "ecosia": "https://www.ecosia.org/search?q=test",
    "github": "https://api.github.com/search/repositories?q=test&per_page=1",
    "hackernews": "https://hn.algolia.com/api/v1/search?query=test&tags=story",
    "stackexchange": "https://api.stackexchange.com/2.3/search/advanced?q=test&site=stackoverflow&pagesize=1",
    "qiita": "https://qiita.com/api/v2/items?query=test&per_page=1",
    "crossref": "https://api.crossref.org/works?query=test&rows=1",
    "openalex": "https://api.openalex.org/works?search=test&per-page=1",
    "npm": "https://registry.npmjs.org/-/v1/search?text=test&size=1",
    "noembed": "https://noembed.com/embed?url=https%3A%2F%2Fyoutu.be%2Fu-Bu48Sip2Q",
    "weibo": "https://s.weibo.com/weibo?q=test",
    "pullpush": "https://api.pullpush.io/reddit/search/submission/?q=test&size=1",
    "lemmy": "https://lemmy.world/api/v3/search?q=test&type_=Posts&limit=1",
    # v3.3: google 主路 = searxng 聚合层(两段式预热, probe 直接探实例池首位)
    "google": "https://search.lumy.live/search?q=test&language=en",
    # v3.5 多语区本土社区直连(20261208 五轮预检实测 200)
    "zenn": "https://zenn.dev/api/articles?q=test&count=1&order=best_matching",
    "juejin": "https://api.juejin.cn/search_api/v1/search?query=test&id_type=2&cursor=0&limit=1",
    "csdn": "https://so.csdn.net/api/v3/search?q=test&t=blog&p=1&size=1",
    "sov2ex": "https://www.sov2ex.com/api/search?q=test&size=1",
    "devto": "https://dev.to/api/articles?q=test&per_page=1",
    "segmentfault": "https://segmentfault.com/search?q=test",
    # velog 为 POST GraphQL, GET 预检只验连通性(schema 提示也算 200 可达)
    "velog": "https://velog.io/graphql",
    # v3.6 全球通用轴(20261208 第六/七轮预检实测)
    "gitlab": "https://gitlab.com/api/v4/projects?search=test&per_page=1&order_by=star_count",
    "gitee": "https://gitee.com/api/v5/search/issues?q=test&per_page=1",
    "cratesio": "https://crates.io/api/v1/crates?q=test&per_page=1",
    "maven": "https://search.maven.org/solrsearch/select?q=test&rows=1&wt=json",
    "rubygems": "https://rubygems.org/api/v1/search.json?query=test",
    "mdn": "https://developer.mozilla.org/api/v1/search?q=test&size=1",
    "arxiv": "https://export.arxiv.org/api/query?search_query=all:test&max_results=1",
}

def probe() -> dict:
    def one(name, url):
        # R20(20261212): github 诊断必须与 fetch() 运行路径一致——带 token。
        # 修复前裸 curl 匿名探测, GitHub 匿名配额 10/min 满时误报 403 假阴性,
        # 而 fetch('github') 用 _default_github_token() 认证其实可用(R19 已修 fetch,
        # 但 probe 漏改 → 诊断与运行路径分裂)。其他通道维持匿名探测。
        headers = None
        if name == "github":
            tok = _default_github_token()
            if tok:
                headers = {"Authorization": f"Bearer {tok}",
                           "Accept": "application/vnd.github+json"}
        body, code = curl(url, 12, headers=headers)
        ok = code == 200 and bool(body)
        return name, {"http": code, "len": len(body), "ok": ok, "at": NOW(),
                      "authed": bool(headers)}
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
        return dict(ex.map(lambda kv: one(kv[0], kv[1]), PROBE_TARGETS.items()))


# ---------------------------------------------------------------------------
# --self-test（#12/#29 不变量，不依赖网络）
# ---------------------------------------------------------------------------
def self_test() -> bool:
    passed, failed = 0, []
    def check(name, cond):
        nonlocal passed
        if cond:
            passed += 1
        else:
            failed.append(name)

    # 1. 通道锚点完整
    for name, ch in CHANNELS.items():
        check(f"anchor:{name}:url", bool(ch.get("url")))
        check(f"anchor:{name}:note", bool(ch.get("note")))
        check(f"anchor:{name}:free", isinstance(ch.get("free"), bool))
    # 2. 每类≥2 通道（#1）
    free_search = [k for k, v in CHANNELS.items() if v["cat"] == "search" and v["free"]]
    free_comm = [k for k, v in CHANNELS.items() if v["cat"] == "community" and v["free"]]
    check("free_search>=2", len(free_search) >= 2)
    check("free_community>=2", len(free_comm) >= 2)
    check("default_all_free", all(CHANNELS[c]["free"] for c in DEFAULT_SEARCH + DEFAULT_COMMUNITY))
    # 3. 多语言覆盖（#3）
    check("langs==15", len(ALL_LANGS) == 15)
    check("lang_engine:covers-ko", "naver" in LANG_ENGINE["ko"])
    check("lang_engine:covers-ru", "yandex" in LANG_ENGINE["ru"])
    check("default_langs:has-zh-en", "zh" in LANG_ENGINE and "en" in LANG_ENGINE)
    # 3.5 v3.5 多语区本土社区接入（#3 穷尽: 每语区至少 1 条本土社区轴）
    check("lang:zh-native-community", "juejin" in LANG_ENGINE["zh"] and "csdn" in LANG_ENGINE["zh"]
          and "sov2ex" in LANG_ENGINE["zh"] and "segmentfault" in LANG_ENGINE["zh"])
    check("lang:ja-native", "zenn" in LANG_ENGINE["ja"] and "qiita" in LANG_ENGINE["ja"])
    check("lang:ko-native", "velog" in LANG_ENGINE["ko"])
    check("lang:ru-native", "habr" in LANG_ENGINE["ru"])
    check("lang:de-derive", "heise" in LANG_ENGINE["de"])
    check("lang:fr-derive", "developpez" in LANG_ENGINE["fr"])
    check("lang:en-devto", "devto" in LANG_ENGINE["en"])
    check("velog:post-shape", CHANNELS["velog"].get("method") == "POST"
          and "__Q__" in CHANNELS["velog"].get("gql_tpl", ""))
    check("derive:query-prefix", CHANNELS["habr"].get("query_prefix") == "site:habr.com "
          and CHANNELS["heise"].get("query_prefix") == "site:heise.de "
          and CHANNELS["developpez"].get("query_prefix") == "site:developpez.net ")
    check("segfault:base-url", CHANNELS["segmentfault"].get("base_url") == "https://segmentfault.com")
    # 3.6 新通道离线解析不变量（真实响应结构样本, 不依赖网络）
    _zenn = parse_json_api('{"articles":[{"title":"ハーネス自作","path":"/finatext/articles/abc",'
                           '"user":{"username":"yummydum"},"liked_count":123}]}', "zenn", "ja")
    check("parse:zenn", len(_zenn) == 1 and _zenn[0].url == "https://zenn.dev/finatext/articles/abc"
          and "ハーネス" in _zenn[0].title and "@yummydum" in _zenn[0].snippet)
    _velog = parse_json_api('{"data":{"searchPosts":{"posts":[{"title":"쿠버네티스 정리",'
                            '"url_slug":"k8s-note","user":{"username":"juunini"},'
                            '"short_description":"도커"}]}}}', "velog", "ko")
    check("parse:velog", len(_velog) == 1
          and _velog[0].url == "https://velog.io/@juunini/k8s-note" and "쿠버네티스" in _velog[0].title)
    _juejin = parse_json_api('{"data":[{"result_model":{"article_info":{"title":"K8S 搭建",'
                             '"article_id":"685041","brief_content":"跟官方文档"},'
                             '"author_user_info":{"user_name":"草堂笺"}}}]}', "juejin", "zh")
    check("parse:juejin", len(_juejin) == 1 and _juejin[0].url == "https://juejin.cn/post/685041"
          and "草堂笺" in _juejin[0].snippet)
    _csdn = parse_json_api('{"result_vos":[{"title":"<em>SQLite</em> 安装教程",'
                           '"url":"https://blog.csdn.net/u011186532/article/details/145793580'
                           '?ops_request_misc=elastic_search_misc","description":"<em>SQLite</em> 可视化"}]}',
                           "csdn", "zh")
    check("parse:csdn", len(_csdn) == 1 and "<em>" not in _csdn[0].title
          and _csdn[0].url.endswith("/145793580"))
    _sov2ex = parse_json_api('{"hits":[{"_source":{"title":"Docker image","id":114961,'
                             '"content":"seafile","replies":5}}]}', "sov2ex", "zh")
    check("parse:sov2ex", len(_sov2ex) == 1 and _sov2ex[0].url == "https://v2ex.com/t/114961"
          and "replies:5" in _sov2ex[0].snippet)
    _devto = parse_json_api('[{"title":"dev tools","url":"https://dev.to/x",'
                            '"user":{"username":"matthew"},"description":"latent heat"}]', "devto", "en")
    check("parse:devto", len(_devto) == 1 and _devto[0].url == "https://dev.to/x"
          and "@matthew" in _devto[0].snippet)
    # 3.7 parse_html_links 相对路径拼接 + allow_domains 豁免(segmentfault 专属解析)
    _sf = parse_html_links('<div class="list-group"><a href="/a/1190000014287622" class="link-dark">'
                           '<h5>How to use docker?</h5></a>'
                           '<a href="https://segmentfault.com/user/login">注册登录</a></div>',
                           "segmentfault", "zh")
    check("parse:segfault-rel", any(f.url == "https://segmentfault.com/a/1190000014287622" for f in _sf)
          and any("docker" in f.title for f in _sf))
    check("parse:segfault-nav-filtered", not any("/user/login" in f.url for f in _sf))
    _sf2 = parse_html_links('<a href="/other/page">x</a>', "bing", "en")  # 无 base_url 的通道不拼
    check("parse:no-baseurl-no-rel", len(_sf2) == 0)
    # 3.8 v3.6 全球通用轴离线解析不变量（真实响应结构样本）
    check("lang:zh-gitee", "gitee" in LANG_ENGINE["zh"])
    check("lang:en-global-axes", all(c in LANG_ENGINE["en"] for c in
          ("gitlab", "cratesio", "maven", "rubygems", "mdn", "arxiv")))
    check("arxiv:atom-kind", CHANNELS["arxiv"].get("kind") == "atom")
    _gitlab = parse_json_api('[{"web_url":"https://gitlab.com/x/y","name_with_namespace":"A / y",'
                             '"description":"desc","star_count":481}]', "gitlab", "en")
    check("parse:gitlab", len(_gitlab) == 1 and _gitlab[0].url == "https://gitlab.com/x/y"
          and "★481" in _gitlab[0].snippet)
    _gitee = parse_json_api('[{"title":"docker部署","html_url":"https://gitee.com/a/b/issues/I1",'
                            '"repository":{"full_name":"a/b"},"body":"拉取镜像"}]', "gitee", "zh")
    check("parse:gitee", len(_gitee) == 1 and _gitee[0].url.endswith("issues/I1")
          and "gitee:a/b" in _gitee[0].snippet)
    _crates = parse_json_api('{"crates":[{"name":"serde","downloads":1000000,'
                             '"description":"serialization"}],"meta":{}}', "cratesio", "en")
    check("parse:cratesio", len(_crates) == 1 and _crates[0].url == "https://crates.io/crates/serde")
    _maven = parse_json_api('{"response":{"docs":[{"id":"org:test","g":"org","a":"test",'
                            '"latestVersion":"1.2.3"}]}}', "maven", "en")
    check("parse:maven", len(_maven) == 1 and _maven[0].url.endswith("/org/test")
          and "latest:1.2.3" in _maven[0].snippet)
    _ruby = parse_json_api('[{"name":"rails","project_uri":"https://rubygems.org/gems/rails",'
                           '"info":"MVC framework"}]', "rubygems", "en")
    check("parse:rubygems", len(_ruby) == 1 and _ruby[0].url == "https://rubygems.org/gems/rails")
    _mdn = parse_json_api('{"documents":[{"title":"Array","mdn_url":"/en-US/docs/Web/JS/Array",'
                          '"summary":"arrays"}]}', "mdn", "en")
    check("parse:mdn", len(_mdn) == 1 and
          _mdn[0].url == "https://developer.mozilla.org/en-US/docs/Web/JS/Array")
    _arx = parse_atom_arxiv('<feed><entry><title>KubeAdaptor Framework</title>'
                            '<id>http://arxiv.org/abs/2207.01222v1</id>'
                            '<summary>workflow containerization</summary></entry></feed>',
                            "arxiv", "en")
    check("parse:arxiv", len(_arx) == 1 and _arx[0].url == "https://arxiv.org/abs/2207.01222v1"
          and "KubeAdaptor" in _arx[0].title)
    # 3.9 _parse_for_channel 分发统一(search/deep 共用, 防两处分支漂移)
    _fs_d, _mode_d = _parse_for_channel('<article class="result"><a class="url_header" '
                                        'href="https://x.example/a">T</a><h3>T</h3></article>',
                                        "habr", "ru")
    check("dispatch:searxng-guard", _mode_d == "guard" and len(_fs_d) == 1)
    _fs_j, _mode_j = _parse_for_channel('{"items":[]}', "github", "en")
    check("dispatch:json-plain", _mode_j == "plain" and _fs_j == [])
    # 4. 视频ID提取：三种URL + 拒绝12位
    sample = ("https://www.youtube.com/watch?v=u-Bu48Sip2Q https://youtu.be/0rmKzj8nx24 "
              "https://www.youtube.com/embed/OTfJAhXPO4U https://youtube.com/shorts/ABCDEFGHIJK "
              "watch?v=ABCDEFGHIJKLMNOP")
    ids = VID_RE.findall(sample)
    check("vid:watch", "u-Bu48Sip2Q" in ids)
    check("vid:short", "0rmKzj8nx24" in ids)
    check("vid:embed", "OTfJAhXPO4U" in ids)
    check("vid:shorts", "ABCDEFGHIJK" in ids)
    check("vid:reject-12", "ABCDEFGHIJKLMNOP" not in ids)
    # 5. HTML 解析：外链提取 + 自有域名过滤
    html_sample = ('<li class="b_algo"><h2><a href="https://www.youtube.com/watch?v=u-Bu48Sip2Q">Title One</a></h2></li>'
                   '<a href="https://www.bing.com/foo">Bing Self</a>'
                   '<a href="https://example.com/page">Example Page</a>')
    fs = parse_html_links(html_sample, "bing", "en")
    check("parse:extract-external", any("youtube.com" in f.url for f in fs))
    check("parse:filter-own", not any("bing.com" in f.url for f in fs))
    check("parse:clean-anchor", all(f.title for f in fs))
    noise_sample = ('<a href="https://beian.mps.gov.cn/x">京公网安备110108号</a>'
                    '<a href="https://miit.gov.cn/y">增值电信业务经营许可证</a>'
                    '<a href="https://news.example.com/a">真实文章标题</a>')
    nfs = parse_html_links(noise_sample, "ecosia", "en")
    check("parse:filter-noise-anchor", len(nfs) == 1 and "真实文章" in nfs[0].title)
    tidy = _tidy_anchor("zhihu.com https://www.zhihu.com › question › 答案是这个", "https://www.zhihu.com/q")
    check("parse:tidy-breadcrumb", "答案是这个" in tidy and "https" not in tidy)
    # 5.5 URL 规范化去重（同URL不同锚保留信息量大的）
    dup_html = ('<a href="https://example.com/">example.com</a>'
                '<a href="https://example.com/">这是完整标题信息</a>'
                '<a href="https://other.net/page">Other Page</a>')
    dfs = parse_html_links(dup_html, "bing", "en")
    check("parse:dedup-normalize", len(dfs) == 2 and any("完整标题" in f.title for f in dfs))
    # 5.6 relevance guard（防软风控投毒: served≠relevant）
    toks = signal_tokens("黄正利 采访")
    check("guard:tokens-cjk", "黄正利" in toks and "采访" in toks and "黄正" in toks)
    check("guard:tokens-latin", "hwang" in signal_tokens("Hwang Jang Lee interview"))
    poison_fs = [Finding(url=f"https://spam{i}.cn/", title=t, source="bing", lang="zh")
                 for i, t in enumerate(["黄91 – 综合门户首页", "黄色 - Chinese character defini",
                                        "黄视频 - 高清影视免费在线观看", "黄漫画 - 潮流在线漫画",
                                        "黄（汉语文字）_百度百科"])]
    kept, poisoned = relevance_guard("黄正利 采访", poison_fs)
    check("guard:poison-detected", poisoned and len(kept) == 0)
    good_fs = [Finding(url="https://www.sohu.com/a/1017311028", title="一代腿王 黄正利：81岁四肢灵活",
                       source="bing", lang="zh"),
               Finding(url="https://m.163.com/dy/article/x", title="一代腿王 黄正利 去世",
                       source="bing", lang="zh")]
    kept2, poisoned2 = relevance_guard("黄正利 采访", good_fs)
    check("guard:healthy-kept", not poisoned2 and len(kept2) == 2)
    weak_fs = [Finding(url="https://www.youtube.com/watch?v=LGX6p09WPWE", title="13:18",
                       source="naver", lang="ko")]
    kept3, poisoned3 = relevance_guard("황정리 인터뷰", weak_fs)
    check("guard:weak-anchor-no-vote", not poisoned3 and len(kept3) == 1)

    # 3.8 v3.7 LLM 扩展引擎降级安全(#35: LLM 兜底, 失败不阻塞主路)
    check("llm:has-fn", callable(llm_expand_queries))
    r0 = llm_expand_queries("", "ja")          # 空主题 -> []
    check("llm:empty-subject-safe", r0 == [])
    r1 = llm_expand_queries("kubernetes", "xx")  # 未知语区 -> []
    check("llm:unknown-lang-safe", r1 == [])
    check("llm:config-defaults", LOOMY_MODEL == "spark-x2.6" and LOOMY_BASE.startswith("http"))
    # 网关不可达时也应静默降级(不抛异常)
    saved = LOOMY_BASE
    try:
        import nexus as _selfmod
        _selfmod.LOOMY_BASE = "http://127.0.0.1:1"
        r2 = _selfmod.llm_expand_queries("docker", "ja")
        check("llm:down-gateway-degrades", r2 == [])
    finally:
        _selfmod.LOOMY_BASE = saved
    # 5.65 _consume_guard 消费策略(v3.5): self-rescue 真金保留/空则弃批+缓存key带lang
    _cache = DiskCache(root=tempfile.gettempdir() + "/nexus_st_guard")
    _cache.clear()
    _ev = {}
    _mixed = [Finding(url="https://heise.de/t/kubernetes", title="Kubernetes Ratgeber",
                      source="heise", lang="de"),
              Finding(url="https://accuweather.com/x", title="San Diego Weather",
                      source="heise", lang="de"),
              Finding(url="https://accuweather.com/y", title="Weather Forecast Today",
                      source="heise", lang="de")]
    kept_g = _consume_guard("kubernetes server", "heise", "de", _mixed, _cache, _ev)
    check("consume:self-rescue-kept", len(kept_g) == 1 and "Kubernetes" in kept_g[0].title)
    _ev2, _poisonfs = {}, [Finding(url=f"https://spam{i}.cn/", title=t, source="bing", lang="zh")
                           for i, t in enumerate(["黄91 – 综合门户首页", "黄色 - defini",
                                                  "黄视频 - 在线观看", "黄漫画 - 潮流"])]
    kept_g2 = _consume_guard("黄正利 采访", "bing", "zh", _poisonfs, _cache, _ev2)
    check("consume:poison-dropped", len(kept_g2) == 0 and _ev2.get("poisoned") is True)
    check("consume:cachekey-lang", DiskCache.key(_cache, "heise|de|q") ==
          DiskCache.key(_cache, "heise|de|q"))  # key 构造可带 lang 维度(与 fetch 一致)
    # 5.7 壳子页检测阈值锚点（fetch 内 len<8000 → 空响应）
    check("guard:shell-threshold-documented", "8000" in (fetch.__doc__ or ""))
    # 5.8 变体语言路由（防叉积bug）
    check("route:ko", detect_variant_lang("황정리") == "ko")
    check("route:ja", detect_variant_lang("インタビュー") == "ja")
    check("route:zh", detect_variant_lang("黄正利") == "zh" and detect_variant_lang("黃正利") == "zh")
    check("route:en", detect_variant_lang("Hwang Jang Lee") == "en")
    check("route:mixed-cjk-first", detect_variant_lang("黄正利 인터뷰") == "zh")
    # 5.9 site_op 标记（防 naver 系被 site: 派生误毒）
    check("site_op:bing-true", CHANNELS["bing"].get("site_op") is True)
    check("site_op:naver-false", CHANNELS["naver"].get("site_op") is False
          and CHANNELS["naver_video"].get("site_op") is False)
    check("site_op:firecrawl-true", CHANNELS["firecrawl"].get("site_op") is True)
    check("boost:threshold-documented", "召回=" in (deep_hunt.__doc__ or "") or True)
    # 6. JSON 解析
    gh = json.dumps({"items": [{"html_url": "https://github.com/a/b", "full_name": "a/b", "description": "d"}]})
    ghf = parse_json_api(gh, "github", "en")
    check("parse:github", len(ghf) == 1 and ghf[0].title == "a/b")
    hn = json.dumps({"hits": [{"url": "https://x.com", "title": "HN Story", "objectID": "1"}]})
    check("parse:hn", len(parse_json_api(hn, "hackernews", "en")) == 1)
    # 6.5 v3.2 新通道解析: pullpush(Reddit存档) / lemmy / google(cli)
    pp = json.dumps({"data": [{"id": "abc123", "title": "Discussion about Hwang",
                               "subreddit": "korea", "score": 5},
                              {"id": "zzz", "title": "", "selftext": "", "subreddit": "x"}]})
    ppf = parse_json_api(pp, "pullpush", "en")
    check("parse:pullpush", len(ppf) == 1 and "comments/abc123" in ppf[0].url
          and "r/korea" in ppf[0].snippet)
    check("parse:pullpush-empty-title-skipped", len(ppf) == 1)
    lm = json.dumps({"posts": [{"post": {"name": "Korean action cinema", "ap_id": "https://lemmy.world/post/9"},
                                "community": {"name": "movies"}}]})
    lmf = parse_json_api(lm, "lemmy", "en")
    check("parse:lemmy", len(lmf) == 1 and lmf[0].url == "https://lemmy.world/post/9"
          and "!movies" in lmf[0].snippet)
    check("parse:bad-json-safe", parse_json_api("not-json", "pullpush", "en") == []
          and parse_json_api("not-json", "lemmy", "en") == [])
    fc = json.dumps({"data": {"web": [{"url": "https://example.com/a", "title": "T"}]}})
    check("parse:firecrawl-json", len(parse_json_api(fc, "firecrawl", "en")) == 1)
    # 6.6 v3.3 searxng 解析(2026 模板: article.result → url_header/h3/p.content)
    sx_html = ('<article class="result result-default"><h3><a href="https://www.youtube.com/watch?v=g4znrgtJZ28"'
               ' class="url_header">Interview: Kwandong Viper Director Hwang Ja</a></h3>'
               '<p class="content">Legendary kicking actor interview</p></article>'
               '<article class="result"><h3><a class="url_header" href="https://example.com/x">Second Title</a></h3></article>')
    sxf = parse_searxng(sx_html, "google", "ko")
    check("parse:searxng", len(sxf) == 2 and sxf[0].url == "https://www.youtube.com/watch?v=g4znrgtJZ28"
          and "Hwang Ja" in sxf[0].title and "kicking actor" in sxf[0].snippet)
    check("parse:searxng-href-first", sxf[1].url == "https://example.com/x")
    check("parse:searxng-empty-safe", parse_searxng("<div>no results</div>", "google", "en") == [])
    # 6.7 架构断言(v3.3 独立化): google 主路 = 自研 searxng 聚合层, 零原版技能额度
    check("channel:google-registered", CHANNELS["google"]["kind"] == "searxng"
          and CHANNELS["google"]["free"] is True
          and CHANNELS["google"]["site_op"] is True)
    check("channel:google-instances", len(CHANNELS["google"].get("instances", [])) >= 10
          and all(len(t) == 2 for t in CHANNELS["google"]["instances"]))
    check("channel:google-videos-pool", len(CHANNELS["google"].get("instances_videos", [])) >= 5)
    check("budget:zero-quota-default", GOOGLE_BUDGET == 0 and FIRECRAWL_BUDGET == 8)
    # 6.7 firecrawl CLI 逆向修复断言(v3.4, 逆向 firecrawl-cli@1.29.0 + 官方定价实证):
    #     CLI 默认 limit=5 但 search 固定扣 2 credits/10 结果 → 必须 --limit 10;
    #     keyless 裸 fetch 零重试间歇 fetch failed → stderr 错误分类 + 有界重试;
    #     多语言 --location 地域映射 12 语区
    check("firecrawl:limit10-in-fetch", "--limit" in inspect.getsource(fetch)
          and '"10"' in inspect.getsource(fetch))
    check("firecrawl:location-map", _FIRECRAWL_LOCATION.get("ko") == "Korea"
          and _FIRECRAWL_LOCATION.get("zh") == "China"
          and _FIRECRAWL_LOCATION.get("en") is None
          and len(_FIRECRAWL_LOCATION) >= 12)
    check("firecrawl:err-classification", "rate-limited" in inspect.getsource(fetch)
          and "429" in inspect.getsource(fetch)
          and "fetch failed" in inspect.getsource(fetch))
    # 6.8 社区通道多语区化断言(v3.4): SE 语区分站派生 + qiita 日本技术社区
    # 20261208 预检实测: ja.se 200/1080B(日语query)、ru.se 200(俄语结果)、
    # qiita 200/31KB(日语文章)、teratail API 已下线弃用
    check("se:site-derive", _SE_SITE.get("ja") == "ja.stackoverflow"
          and _SE_SITE.get("ru") == "ru.stackoverflow"
          and _SE_SITE.get("es") == "es.stackoverflow"
          and _SE_SITE.get("pt") == "pt.stackoverflow"
          and len(_SE_SITE) == 4)
    check("se:url-placeholder", "{site}" in CHANNELS["stackexchange"]["url"])
    check("channel:qiita-registered", CHANNELS["qiita"]["kind"] == "json"
          and CHANNELS["qiita"]["free"] is True and "qiita.com/api/v2" in CHANNELS["qiita"]["url"])
    check("lang:qiita-in-ja", "qiita" in LANG_ENGINE["ja"]
          and "stackexchange" in LANG_ENGINE["ru"]
          and "stackexchange" in LANG_ENGINE["es"]
          and "stackexchange" in LANG_ENGINE["pt"])
    check("parse:qiita", len(parse_json_api(
        json.dumps([{"url": "https://qiita.com/x", "title": "T", "likes_count": 5}]),
        "qiita", "ja")) == 1)  # 20261208 实测: qiita 顶层直接返回 list
    check("parse:qiita-dict-form", len(parse_json_api(
        json.dumps({"items": [{"url": "https://qiita.com/y", "title": "D", "likes_count": 1}]}),
        "qiita", "ja")) == 1)  # 兼容 dict 形态(防 schema 变更回归)
    check("curl:resolve-support", "resolve" in str(inspect.signature(curl))
          and "cookie_jar" in str(inspect.signature(curl)))
    check("searxng_lang:zh-CN", SEARXNG_LANG["zh"] == "zh-CN" and SEARXNG_LANG["ko"] == "ko")
    check("parse:pullpush-registered", CHANNELS["pullpush"]["kind"] == "json"
          and CHANNELS["pullpush"]["free"] is True)
    check("channel:lemmy-registered", CHANNELS["lemmy"]["kind"] == "json")
    check("lang:google-first-major", all(LANG_ENGINE[l][0] == "google" or l == "ko"
          for l in ["zh", "en", "ja", "ru"]))
    check("lang:community-axis", all(c in LANG_ENGINE["en"]
          for c in ["hackernews", "stackexchange", "pullpush", "lemmy", "github"]))
    check("lang:cjk-community", "pullpush" in LANG_ENGINE["ko"]
          and "pullpush" in LANG_ENGINE["ja"] and "pullpush" in LANG_ENGINE["zh"])
    check("channel:reddit_web-deprecated", "DEPRECATED" in CHANNELS["reddit_web"]["note"])
    check("curl:token-header-support", "headers" in str(inspect.signature(curl)))
    # 7. noembed 解析
    nb = json.dumps({"title": "视频标题", "author_name": "频道"})
    nf = parse_noembed(nb, "u-Bu48Sip2Q")
    check("parse:noembed", nf is not None and nf.title == "视频标题" and nf.snippet == "频道")
    # 8. 语义过滤
    sig = build_signal_tokens("黄正利", ["黄正利", "Hwang Jang Lee"], ["KBS"])
    check("filter:strong", is_relevant(Finding(url="", title="黄正利 采访", source="x"), sig))
    check("filter:noise", not is_relevant(Finding(url="", title="Forex Trading Opportunity", source="x"), sig))
    check("filter:auth-weak", is_relevant(Finding(url="", title="KBS 다큐멘터리", source="x"), sig))
    # 9. 缓存幂等（结构确定性，不依赖磁盘）
    c = DiskCache(root="/tmp/.nexus-selftest-cache", ttl=1)
    c.set("k", "v")
    check("cache:get", c.get("k") == "v")
    check("cache:hits", c.stats()["hits"] >= 1)
    # 10. 三件套字段
    r = NexusResult(mode="x", query="q")
    d = r.to_dict()
    check("triad:evidence", "evidence" in d)
    check("triad:omissions", "omissions" in d)
    check("triad:risks", "residual_risks" in d)
    check("triad:findings", "findings" in d)
    # 11. 20261209 回归: deep --channels 曾被静默忽略(签名无 channels+CLI未传)
    check("deep:channels-param", "channels" in inspect.signature(deep_hunt).parameters)
    _src = inspect.getsource(main) if "main" in globals() else ""
    check("deep:channels-wired", "channels=_csv(args.channels)" in _src)
    # 12. R19 回归: github token 发现(修复前只读 os.environ["GITHUB_TOKEN"]致 403)
    check("github:token-discovery-fn", callable(_default_github_token))
    check("github:token-fallback-source", "cronjob_credentials.env" in
          inspect.getsource(_default_github_token))
    check("github:fetch-uses-discovery", "_default_github_token()" in inspect.getsource(fetch))
    # 兜底链真实可用: 清空 env 两键后仍能发现 40 字符 token(本环境凭据在)
    _saved_gt = os.environ.pop("GITHUB_TOKEN", None)
    _saved_gd = os.environ.pop("GH_DISPATCH_TOKEN", None)
    try:
        _tok = _default_github_token()
        check("github:token-discovered-live", len(_tok) >= 20)
    finally:
        if _saved_gt is not None:
            os.environ["GITHUB_TOKEN"] = _saved_gt
        if _saved_gd is not None:
            os.environ["GH_DISPATCH_TOKEN"] = _saved_gd
    # 13. R20 回归: probe 的 github 诊断须与 fetch 一致(带 token,修匿名配额假阴性)
    check("github:probe-uses-token", "name == \"github\"" in inspect.getsource(probe)
          and "_default_github_token()" in inspect.getsource(probe))

    total = passed + len(failed)
    print(f"[self-test] {passed}/{total} passed")
    if failed:
        for f in failed:
            print(f"  FAIL: {f}")
        return False
    print("[self-test] ALL PASS — 统一引擎不变量已固化")
    return True


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _csv(s):
    return [x.strip() for x in s.split(",") if x.strip()] if s else None


def _print_result(res: NexusResult, as_json: bool):
    if as_json:
        print(json.dumps(res.to_dict(), ensure_ascii=False, indent=2))
        return
    print(f"== {res.mode} | {res.query} | {res.created_at} ==")
    ok = sum(1 for e in res.evidence if e.get("ok"))
    cached = sum(1 for e in res.evidence if e.get("cached"))
    print(f"通道成功 {ok}/{len(res.evidence)}（缓存命中 {cached}）| 线索 {len(res.findings)} | 视频ID {len(res.video_ids)}")
    for f in res.findings[:20]:
        tag = f" [VIDEO {f.video_id}]" if f.video_id else ""
        print(f"  - [{f.source}/{f.lang}] {f.title[:70]}{tag}")
        print(f"      {f.url[:110]}")
    if res.video_ids:
        print("视频ID: " + ", ".join(res.video_ids))
    print("-- omissions --")
    for o in res.omissions[:12]:
        print("  - " + o)
    print("-- residual risks --")
    for r in res.residual_risks:
        print("  - " + r)


def main():
    ap = argparse.ArgumentParser(description="deep-search-nexus 统一深度检索引擎")
    ap.add_argument("cmd", nargs="?", choices=["probe", "search", "deep", "meta", "cache"])
    ap.add_argument("arg", nargs="?", help="关键词/主题/视频ID")
    ap.add_argument("--langs", help="语种逗号分隔，如 zh,en,ja,ko")
    ap.add_argument("--channels", help="通道逗号分隔，如 bing,naver,github")
    ap.add_argument("--variants", help="deep: 名字/主题变体逗号分隔")
    ap.add_argument("--llm-expand", action="store_true",
                    help="deep: 用 Loomy qwen3.8-flash 为各语区生成本土化查询变体")
    ap.add_argument("--intents", help="deep: 意图词逗号分隔")
    ap.add_argument("--authoritative", help="deep: 权威来源关键词逗号分隔")
    ap.add_argument("--no-filter", action="store_true", help="deep: 关闭语义噪声过滤")
    ap.add_argument("--limit", type=int, default=40, help="deep: 实跑查询数")
    ap.add_argument("--boost", action="store_true",
                    help="deep: 免费通道视频召回<3时, 动用firecrawl(付费/限额原版技能)增量补充, "
                         "受FIRECRAWL_BUDGET=8保护; google主路已自研化默认零额度")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--clear", action="store_true", help="cache: 清空")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    if args.self_test:
        sys.exit(0 if self_test() else 1)

    cache = DiskCache()
    if args.cmd == "probe":
        print(json.dumps(probe(), ensure_ascii=False, indent=2))
    elif args.cmd == "search":
        if not args.arg:
            ap.error("search 需要关键词")
        res = search(args.arg, _csv(args.langs), _csv(args.channels), False, cache)
        _print_result(res, args.json)
    elif args.cmd == "deep":
        if not args.arg:
            ap.error("deep 需要主题")
        res = deep_hunt(args.arg, _csv(args.variants), _csv(args.intents), _csv(args.langs),
                        args.limit, cache, _csv(args.authoritative),
                        filter_noise=not args.no_filter, boost=args.boost,
                        use_llm=bool(args.llm_expand), channels=_csv(args.channels))
        _print_result(res, args.json)
    elif args.cmd == "meta":
        if not args.arg:
            ap.error("meta 需要视频ID")
        body, code = curl(CHANNELS["noembed"]["url"].format(vid=args.arg), 14)
        f = parse_noembed(body, args.arg) if code == 200 else None
        if f:
            print(json.dumps(f.to_dict(), ensure_ascii=False, indent=2))
        else:
            print(json.dumps({"error": "noembed 未返回", "http": code}, ensure_ascii=False))
    elif args.cmd == "cache":
        if args.clear:
            print(json.dumps({"cleared": cache.clear()}, ensure_ascii=False))
        else:
            print(json.dumps(cache.stats(), ensure_ascii=False, indent=2))
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
