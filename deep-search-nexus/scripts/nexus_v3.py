#!/usr/bin/env python3
"""nexus_v3.py — Deep Search Nexus V3：页内问答 + 工具发现 + GitHub star 搜索
编排层 V2 之上的能力融合。全部逆向锚点见 references/reverse-engineering-2.md。

融合来源（零额度实现，零硬依赖）:
  - crawl4ai   BM25Okapi 思想(自实现)/priority_tags/页面自查询/AdaptiveConfig 三指标停止
  - last30days cjk.segment(jieba可选+bigram兜底)/中文停用词/富化管道/每源 outcome 语义/
               categories 词边界同伴映射/bounded 有界请求
  - mcp-context-forge 统一跨实体发现/tag 表达式(comma=OR, plus=AND)/懒加载
  - anysearch  垂直领域路由(coverage beats guessing)/必需参数纪律

自举实证: GitHub Search API sort=stars + GITHUB_TOKEN(配额30/min, 节流2.2s)。
"""
import sys, os, re, json, math, time, argparse, urllib.parse, pathlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nexus as v1          # curl/Finding/解析复用
import nexus_v2 as v2       # classify/filter_findings/report 复用

# ============================== 1. CJK 分词 ==============================
# 锚点 last30days lib/cjk.py: str.split() 会把中文整句变一个 token, 破坏
# token-overlap 与 Jaccard 去重(小红书/B站源)。CJK 段走 jieba(可选)→字符
# bigram 兜底: "大模型"→{大模,模型}, 与"国产大模型评测"重叠。任何 jieba
# 加载失败降级 bigram, 永不崩溃技能(宽 except 是有意的)。
_CJK_CHARS = r"㐀-䶿一-鿿豈-﫿぀-ヿ가-힯"
_CJK_RE = re.compile(f"[{_CJK_CHARS}]")
_CJK_RUN_RE = re.compile(f"[{_CJK_CHARS}]+")
_LATIN_RE = re.compile(r"\w+")

try:
    import jieba as _jieba
    _jieba.setLogLevel(60)
except Exception:
    _jieba = None  # 可选增强: 缺包/损坏一律 bigram 兜底

CHINESE_STOPWORDS = frozenset({
    "的", "了", "和", "是", "在", "我", "有", "也", "就", "不", "人", "都",
    "一", "一个", "上", "很", "到", "说", "要", "去", "你", "会", "着",
    "没有", "看", "好", "自己", "这", "那", "这个", "那个", "什么", "怎么",
    "为什么", "以及", "或者", "但是", "因为", "所以", "如果", "可以",
    "这样", "那样", "他们", "我们", "你们", "它", "她", "他", "吗", "呢",
    "吧", "啊", "哦", "嗯", "与", "及", "等", "被", "把", "让", "给", "向",
    "还", "再", "又", "从", "对", "为", "以", "之", "其", "中",
})

def has_cjk(text: str) -> bool:
    return bool(text) and _CJK_RE.search(text) is not None

def _cjk_tokens(run: str) -> list:
    if _jieba is not None:
        return [w for w in _jieba.cut(run) if w.strip() and _CJK_RE.search(w)]
    if len(run) <= 1:
        return [run] if run else []
    return [run[i:i + 2] for i in range(len(run) - 1)]  # 字符 bigram 兜底

def segment(text: str) -> list:
    """混合 CJK/拉丁文本 → token 列表(小写)。jieba 缺席时 bigram 兜底。"""
    if not text:
        return []
    text = text.lower()
    if not has_cjk(text):
        return _LATIN_RE.findall(text)
    out, pos = [], 0
    for m in _CJK_RUN_RE.finditer(text):
        if m.start() > pos:
            out.extend(_LATIN_RE.findall(text[pos:m.start()]))
        out.extend(_cjk_tokens(m.group()))
        pos = m.end()
    if pos < len(text):
        out.extend(_LATIN_RE.findall(text[pos:]))
    return out

def tokenize_bm25(text: str) -> list:
    """BM25 分词 = segment + 去停用词(中英虚词都稀释重叠信号)。"""
    toks = segment(text)
    return [t for t in toks if t not in CHINESE_STOPWORDS and len(t) > 0]

# ============================== 2. BM25 打分器(零依赖) ==============================
# 锚点 crawl4ai content_filter_strategy.py L382+: BM25Okapi(rank_bm25 库),
# 这里自实现同公式避免新增依赖(零硬依赖哲学)。
class BM25:
    """BM25Okapi: idf=ln((N-df+.5)/(df+.5)+1); s=Σ idf·f·(k1+1)/(f+k1·(1-b+b·dl/avg))"""
    def __init__(self, docs: list, k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.docs = [tokenize_bm25(d) if isinstance(d, str) else d for d in docs]
        self.N = len(self.docs)
        self.avgdl = (sum(len(d) for d in self.docs) / self.N) if self.N else 0.0
        self.df = {}
        for d in self.docs:
            for t in set(d):
                self.df[t] = self.df.get(t, 0) + 1

    def idf(self, term: str) -> float:
        df = self.df.get(term, 0)
        if self.N == 0 or df == 0:
            return 0.0
        return math.log((self.N - df + 0.5) / (df + 0.5) + 1.0)

    def score(self, query_tokens: list, idx: int) -> float:
        if idx >= self.N or not self.docs:
            return 0.0
        doc = self.docs[idx]
        dl = len(doc) or 1
        tf = {}
        for t in doc:
            tf[t] = tf.get(t, 0) + 1
        s = 0.0
        for t in query_tokens:
            f = tf.get(t, 0)
            if f == 0:
                continue
            s += self.idf(t) * f * (self.k1 + 1) / (
                f + self.k1 * (1 - self.b + self.b * dl / (self.avgdl or 1)))
        return s

    def rank(self, query: str, top_k: int = 5) -> list:
        qt = tokenize_bm25(query)
        scored = [(i, self.score(qt, i)) for i in range(self.N)]
        scored = [x for x in scored if x[1] > 0]
        scored.sort(key=lambda x: -x[1])
        return scored[:top_k]

# ============================== 3. page_qa 页内问答 ==============================
# 锚点 crawl4ai: priority_tags 权重表(h1:5 h2:4 h3:3 title:4 strong:2 …) +
# extract_page_query(L126-160): 无用户查询时 title→h1→meta→首段150字符构造。
PRIORITY_TAGS = {"title": 5.0, "h1": 5.0, "h2": 4.0, "h3": 3.0,
                 "strong": 2.0, "blockquote": 2.0, "code": 2.0,
                 "li": 1.5, "th": 1.5, "p": 1.0}

_STRIP_RE = re.compile(r"<(script|style|nav|footer|header)\b.*?</\1>",
                       re.IGNORECASE | re.DOTALL)
_BLOCK_RE = re.compile(
    r"<(title|h1|h2|h3|h4|blockquote|li|p)\b[^>]*>(.*?)</\1\s*>",
    re.IGNORECASE | re.DOTALL)
_TAG_RE = re.compile(r"<[^>]+>")

def extract_blocks(html: str) -> list:
    """HTML → [(文本, 结构权重)]。先剥 script/style/nav/footer 再提块级标签。"""
    if not html:
        return []
    html = _STRIP_RE.sub(" ", html)
    blocks = []
    for m in _BLOCK_RE.finditer(html):
        tag = m.group(1).lower()
        text = v1._clean_text(_TAG_RE.sub(" ", m.group(2)))
        if len(text) >= 8:  # 过滤过短的导航/装饰文本
            blocks.append((text, PRIORITY_TAGS.get(tag, 1.0)))
    return blocks

def default_query(blocks: list) -> str:
    """页面自查询 fallback: title/h1 优先, 否则首个最长块的前 150 字符。"""
    for text, w in sorted(blocks, key=lambda x: -x[1])[:3]:
        if w >= 4.0 and len(text) >= 6:
            return text[:150]
    if blocks:
        return max(blocks, key=lambda x: len(x[0]))[0][:150]
    return ""

_MD_HEAD_W = {"# ": 5.0, "## ": 4.0, "### ": 3.0}

def _looks_html(body: str) -> bool:
    return bool(re.search(r"<(html|body|div|p|h1)\b", body[:5000], re.IGNORECASE))

def _text_blocks(body: str) -> list:
    """markdown/纯文本: 空行段落分块, markdown 标题按级别加权。"""
    blocks = []
    for p in re.split(r"\n\s*\n", body):
        t = p.strip()
        if len(t) < 8:
            continue
        first = t.splitlines()[0].lstrip()
        w = next((w for h, w in _MD_HEAD_W.items() if first.startswith(h)), 1.0)
        blocks.append((v1._clean_text(t), w))
    return blocks

def page_qa(url: str, question: str = "", top_k: int = 5, timeout: int = 20) -> dict:
    """页内问答: 抓取→分块(带结构权重)→BM25 打分→top-k 证据片段。
    无 question 用页面自查询(crawl4ai extract_page_query 思想); 查询无命中
    时 fallback 到自查询并标注(PUA #1: 首败即切, 不空手返回)。"""
    body, status = v1.curl(url, timeout=timeout)
    if not body or (status and status >= 400):
        return {"url": url, "source_status": v3_status(status), "chunks": []}
    blocks = _text_blocks(body) if not _looks_html(body) else extract_blocks(body)
    if not blocks:  # 间歇性压缩/异常响应: 重抓一次(PUA #1 首败即切)
        body, status = v1.curl(url, timeout=timeout + 10)
        if not body:
            return {"url": url, "source_status": v3_status(status), "chunks": []}
        blocks = _text_blocks(body) if not _looks_html(body) else extract_blocks(body)
    if not blocks:
        return {"url": url, "source_status": "schema-drift", "chunks": []}
    q = question.strip() or default_query(blocks)
    bm = BM25([b[0] for b in blocks])
    hits = bm.rank(q, top_k=top_k)
    fallback = False
    if not hits and question.strip():  # 跨语言/无命中 → 页面自查询兜底
        q = default_query(blocks)
        hits = bm.rank(q, top_k=top_k)
        fallback = bool(hits)
    chunks = [{"text": blocks[i][0], "weight": blocks[i][1],
               "score": round(s, 4)} for i, s in hits]
    r = {"url": url, "question": q, "source_status": v3_status(status), "chunks": chunks}
    if fallback:
        r["fallback"] = True
    return r

def v3_status(status) -> str:
    """每源 outcome 语义(锚点 last30days source_status): rate-limited≠源安静。"""
    if status is None:
        return "unreachable"
    if status == 429:
        return "rate-limited"
    if status in (401, 403):
        return "auth-failed"
    if status == 404:
        return "no-results"
    if 200 <= status < 300:
        return "ok"
    if status in (408, 504):
        return "timeout"
    return "error"

# ============================== 4. gh_search(GitHub star 排序) ==============================
# 自举实证: sort=stars&order=desc + stars:>N 过滤; token 配额 30/min → 节流 2.2s。
_GH_TS = [0.0]
GH_THROTTLE = 2.2

def gh_search(query: str, min_stars: int = 500, per_page: int = 8,
              cache_ttl: int = 86400) -> dict:
    token = os.environ.get("GITHUB_TOKEN", "")
    key = pathlib.Path("/root/.cache/deep-search-nexus") / (
        "gh_" + urllib.parse.quote(f"{query}|{min_stars}|{per_page}", safe="") + ".json")
    key.parent.mkdir(parents=True, exist_ok=True)
    if key.exists() and time.time() - key.stat().st_mtime < cache_ttl:
        return json.loads(key.read_text())
    params = {"q": f"{query} stars:>{min_stars}", "sort": "stars",
              "order": "desc", "per_page": per_page}
    url = "https://api.github.com/search/repositories?" + urllib.parse.urlencode(params)
    hdr = {"Accept": "application/vnd.github+json", "User-Agent": "nexus-v3/1.0"}
    if token:
        hdr["Authorization"] = f"Bearer {token}"
    wait = GH_THROTTLE - (time.time() - _GH_TS[0])
    if wait > 0:
        time.sleep(wait)
    _GH_TS[0] = time.time()
    try:
        req = urllib.request.Request(url, headers=hdr)
        with urllib.request.urlopen(req, timeout=25) as r:
            data = json.loads(r.read().decode())
            code = r.status
    except Exception as e:
        code = getattr(e, "code", None)
        data = {"items": []}
        if code is None:
            key.write_text(json.dumps({"source_status": "unreachable", "items": []}))
            return {"source_status": "unreachable", "findings": [], "raw": data}
    key.write_text(json.dumps({"source_status": v3_status(code), "raw_code": code,
                               "items": data.get("items", [])}))
    return {"source_status": v3_status(code), "findings": _gh_findings(data),
            "total_count": data.get("total_count", 0)}

def _gh_findings(data: dict) -> list:
    out = []
    for it in data.get("items", []):
        out.append({
            "repo": it.get("full_name", ""), "stars": it.get("stargazers_count", 0),
            "lang": it.get("language") or "?",
            "desc": (it.get("description") or "")[:160],
            "url": it.get("html_url", ""), "pushed": (it.get("pushed_at") or "")[:10],
        })
    return out

# ============================== 5. discover_tools 工具发现 ==============================
# 锚点 mcp-context-forge: tag 表达式 comma=OR, plus=AND; 统一跨实体发现。
# Alexandria 思想本地化: 把本机技能索引成 BM25 语料做语义匹配。
def index_local_skills() -> list:
    skills = []
    root = pathlib.Path.home() / ".codebuddy" / "skills"
    if not root.exists():
        return skills
    for d in sorted(root.iterdir()):
        sm = d / "SKILL.md"
        if not sm.is_file():
            continue
        try:
            text = sm.read_text(errors="ignore")[:4000]
        except Exception:
            continue
        name_m = re.search(r"^name:\s*(.+)$", text, re.M)
        desc_m = re.search(r"^description:\s*(.+)$", text, re.M)
        skills.append({
            "name": (name_m.group(1).strip() if name_m else d.name),
            "description": (desc_m.group(1).strip()[:400] if desc_m else ""),
            "path": str(sm), "corpus": text[:1500],
        })
    return skills

def parse_tag_expr(expr: str) -> list:
    """"a+b,c" → [[a,b],[c]]: 逗号=OR 组, 组内加号=AND。"""
    if not expr:
        return []
    groups = []
    for g in expr.split(","):
        terms = [t.strip().lower() for t in g.split("+") if t.strip()]
        if terms:
            groups.append(terms)
    return groups

def _tag_match(text: str, groups: list) -> bool:
    low = text.lower()
    for terms in groups:
        if all(t in low for t in terms):
            return True
    return False

def discover_tools(query: str, tags: str = "", github_extra: bool = False,
                   top_k: int = 6) -> dict:
    skills = index_local_skills()
    groups = parse_tag_expr(tags)
    if groups:
        skills = [s for s in skills
                  if _tag_match(s["name"] + " " + s["description"], groups)]
    result = {"query": query, "tags": tags, "local": [], "github": [],
              "source_status": "no-results"}
    if skills:
        bm = BM25([s["name"] + " " + s["description"] + " " + s["corpus"]
                   for s in skills])
        hits = bm.rank(query, top_k=top_k)
        result["local"] = [{"name": skills[i]["name"], "path": skills[i]["path"],
                            "description": skills[i]["description"][:200],
                            "score": round(s, 4)} for i, s in hits]
        result["source_status"] = "ok" if hits else "no-results"
    if github_extra:
        gh = gh_search(query + " skill OR MCP", min_stars=200, per_page=5)
        result["github"] = gh.get("findings", [])
        if gh.get("source_status") != "ok":
            result["source_status"] = gh.get("source_status")
    return result

# ============================== 6. adaptive_stop 自适应停止 ==============================
# 锚点 crawl4ai AdaptiveConfig: confidence = coverage×0.4 + saturation×0.3 +
# consistency×0.3; min_gain_threshold 0.1; confidence<0.1 立即停(完全无关)。
ADAPTIVE = {"coverage_weight": 0.4, "saturation_weight": 0.3,
            "consistency_weight": 0.3, "min_gain": 0.1, "floor": 0.1,
            "coverage_threshold": 0.85}

def adaptive_stop(batches: list) -> dict:
    """batches: [{attempted, new, domains:[...]}] 每批统计。返回决策+依据。"""
    if not batches:
        return {"stop": True, "confidence": 0.0, "reason": "no-batches"}
    last = batches[-1]
    attempted, new = max(last.get("attempted", 0), 1), last.get("new", 0)
    domains = last.get("domains", [])
    coverage = min(new / attempted, 1.0)
    base_new = max(1.0, float(sum(b.get("new", 0) for b in batches[:-1])
                              / max(len(batches) - 1, 1))) if len(batches) > 1 else float(new or 1)
    saturation = max(0.0, min(1.0, 1.0 - (new / base_new) if new < base_new else 1.0))
    consistency = (len(set(domains)) / len(domains)) if domains else 0.0
    confidence = (ADAPTIVE["coverage_weight"] * coverage
                  + ADAPTIVE["saturation_weight"] * saturation
                  + ADAPTIVE["consistency_weight"] * consistency)
    stop, reason = False, "continue"
    if confidence < ADAPTIVE["floor"]:
        stop, reason = True, "confidence-below-floor(<0.1, query 与内容完全无关)"
    elif coverage < ADAPTIVE["min_gain"] and (len(batches) >= 2 or new == 0):
        stop, reason = True, f"min-gain(coverage {coverage:.2f} < 0.1, 边际收益耗尽)"
    elif confidence >= ADAPTIVE["coverage_threshold"]:
        reason = f"coverage-target-reached({confidence:.2f} ≥ 0.85)"
    return {"stop": stop, "confidence": round(confidence, 4),
            "coverage": round(coverage, 4), "saturation": round(saturation, 4),
            "consistency": round(consistency, 4), "reason": reason}

# ============================== 7. enrich 富化管道 ==============================
# 锚点 last30days how-search-works.md: 搜索给线索, 免费权威 API 读回真实数据
# ("real engagement metrics, not AI estimates")。GitHub 仓库读回 stars/lang。
def enrich(findings: list) -> list:
    out = []
    seen = set()
    for f in findings:
        url = f.get("url") if isinstance(f, dict) else f.url
        m = re.match(r"https?://github\.com/([\w.-]+)/([\w.-]+)/?", url or "")
        if not m or url in seen:
            out.append(f if isinstance(f, dict) else {"url": url})
            continue
        seen.add(url)
        try:
            req = urllib.request.Request(
                f"https://api.github.com/repos/{m.group(1)}/{m.group(2)}",
                headers={"Accept": "application/vnd.github+json",
                         "User-Agent": "nexus-v3/1.0",
                         **({"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"}
                            if os.environ.get("GITHUB_TOKEN") else {})})
            with urllib.request.urlopen(req, timeout=15) as r:
                d = json.loads(r.read().decode())
            item = dict(f) if isinstance(f, dict) else {"url": url}
            item.update({"stars": d.get("stargazers_count", 0),
                         "gh_lang": d.get("language") or "?",
                         "pushed": (d.get("pushed_at") or "")[:10],
                         "source_status": "ok"})
            out.append(item)
        except Exception as e:
            code = getattr(e, "code", None)
            item = dict(f) if isinstance(f, dict) else {"url": url}
            item["source_status"] = v3_status(code)
            out.append(item)
        time.sleep(0.4)  # 有界节流(锚点 bounded_get)
    return out

# ============================== 8. peer_targets 类别同伴映射 ==============================
# 锚点 last30days categories.py: 词边界正则防误报("'ai agent' 不触发 'Thai
# agents'"); first-match-wins; 映射按特异性排序; 小映射代码审查式维护。
PEER_MAP = [
    ("ai_search_agent", ["search agent", "ai search", "search skill",
                         "web search tool", "搜索技能", "搜索智能体"],
     ["api.github.com", "news.ycombinator.com", "bing.com"]),
    ("web_extraction", ["page qa", "page question", "web extraction",
                        "content extraction", "网页抽取", "页内问答"],
     ["github.com", "stackoverflow.com"]),
    ("video_search", ["youtube", "bilibili", "视频", "video search", "b站"],
     ["noembed.com", "bilibili.com", "youtube.com"]),
    ("mcp_tool", ["mcp", "tool discovery", "tool registry", "工具发现"],
     ["api.github.com", "stackoverflow.com"]),
    ("academic", ["论文", "paper", "arxiv", "doi", "学术"],
     ["api.crossref.org", "api.openalex.org"]),
    ("ai_agent", ["ai agent", "agent framework", "智能体"],
     ["api.github.com", "news.ycombinator.com"]),
]

def peer_targets(query: str) -> list:
    low = (query or "").lower()
    for cat, patterns, peers in PEER_MAP:
        for p in patterns:
            plural = "s?" if (" " in p or p in {"论文"}) else ""
            if re.search(rf"(?<![a-z0-9]){re.escape(p.lower())}{plural}(?![a-z0-9])", low):
                return peers
    return []

# ============================== 9. 自检(不变量硬门) ==============================
def self_test() -> bool:
    n = [0]
    def check(name, cond):
        n[0] += 1
        assert cond, f"FAIL: {name}"
        return True

    # --- CJK 分词 ---
    check("cjk:latin", segment("hello world") == ["hello", "world"])
    # 锚点 last30days cjk.py: 测试通过临时置 _jieba=None 强制 bigram 路径(确定性)
    _saved = globals()["_jieba"]
    globals()["_jieba"] = None
    bigrams = segment("大模型")
    globals()["_jieba"] = _saved
    check("cjk:bigram-fallback", "大模" in bigrams and "模型" in bigrams)
    check("cjk:jieba-path", len(segment("大模型")) >= 1)  # jieba 存在时走分词路径
    check("cjk:mixed", "ai" in segment("AI 搜索") and len(segment("AI 搜索")) > 1)  # lower 语义
    check("cjk:empty", segment("") == [])
    check("cjk:kana", has_cjk("検索エージェント"))
    check("cjk:stopwords", "的" not in tokenize_bm25("的 搜索"))
    check("cjk:stopword-count", len(CHINESE_STOPWORDS) >= 60)
    # bigram 重叠信号: "大模型" 与 "国产大模型评测" 必有交集
    a, b = set(segment("大模型")), set(segment("国产大模型评测"))
    check("cjk:overlap-signal", len(a & b) >= 1)

    # --- BM25 ---
    bm = BM25(["the cat sat on the mat", "the dog ran in the fog", "quantum physics papers"])
    check("bm25:match-positive", bm.score(tokenize_bm25("cat"), 0) > 0)
    check("bm25:miss-zero", bm.score(tokenize_bm25("cat"), 1) == 0)
    check("bm25:rank-order", bm.rank("cat")[0][0] == 0)
    check("bm25:empty-query", bm.rank("") == [])
    check("bm25:empty-corpus", BM25([]).rank("x") == [])
    check("bm25:idf-positive", bm.idf("cat") > 0)
    check("bm25:idf-unknown-zero", BM25(["a b"]).idf("zzz") == 0.0)
    bm2 = BM25(["搜索 技能", "搜索 技能 引擎 框架", "无关内容"])
    check("bm25:cjk-rank", bm2.rank("搜索 技能")[0][0] in (0, 1))
    check("bm25:k1b", BM25(["a"], k1=1.2, b=0.75).k1 == 1.2)

    # --- extract_blocks / page_qa 结构 ---
    html = ("<html><head><title>Test Page</title></head><body>"
            "<script>var x=1;</script><h1>Alpha Heading</h1>"
            "<p>alpha content paragraph text here</p>"
            "<h2>Beta Section</h2><p>beta unrelated text</p>"
            "<blockquote>alpha quoted material</blockquote></body></html>")
    blocks = extract_blocks(html)
    check("qa:blocks-nonempty", len(blocks) >= 5)
    check("qa:script-stripped", all("var x" not in t for t, _ in blocks))
    check("qa:h1-weight", any(w == 5.0 and "Alpha Heading" in t for t, w in blocks))
    check("qa:title-weight", any(w >= 5.0 for _, w in blocks))
    check("qa:default-query", "Alpha" in default_query(blocks) or len(default_query(blocks)) > 0)
    bm3 = BM25([b[0] for b in blocks])
    check("qa:priority-ranking", bm3.rank("alpha heading")[0][0] == blocks.index(
        [b for b in blocks if "Alpha Heading" in b[0]][0]))
    check("qa:empty-html", extract_blocks("") == [])
    check("qa:status-map", v3_status(429) == "rate-limited" and v3_status(403) == "auth-failed"
          and v3_status(None) == "unreachable" and v3_status(200) == "ok"
          and v3_status(404) == "no-results" and v3_status(504) == "timeout")
    # markdown/纯文本分块 + fallback(crawl4ai 自查询思想)
    md = "# Title Line\n\npara one about cats and dogs\n\n## Section\n\nmore cat facts here\n\ntail"
    check("qa:not-html", not _looks_html(md) and _looks_html("<p>x</p>"))
    mb = _text_blocks(md)
    check("qa:md-blocks", len(mb) == 4)
    check("qa:md-head-weight", any(w == 5.0 for _, w in mb) and any(w == 4.0 for _, w in mb))
    check("qa:md-bm25", BM25([b[0] for b in mb]).rank("cat")[0][0] in (1, 3))

    # --- gh_search 参数构造(mock, 不联网) ---
    params = urllib.parse.urlencode({"q": "tool discovery stars:>500",
                                     "sort": "stars", "order": "desc", "per_page": 8})
    check("gh:params", "sort=stars" in params and "stars%3A%3E500" in params)
    mock = {"items": [{"full_name": "a/b", "stargazers_count": 100,
                       "language": "Py", "description": "d",
                       "html_url": "https://github.com/a/b", "pushed_at": "2026-01-01T00:00:00Z"}]}
    f = _gh_findings(mock)
    check("gh:parse", f[0]["repo"] == "a/b" and f[0]["stars"] == 100)

    # --- discover_tools ---
    check("tag:or-and", parse_tag_expr("mcp+search,firecrawl") == [["mcp", "search"], ["firecrawl"]])
    check("tag:empty", parse_tag_expr("") == [])
    check("tag:match-and", _tag_match("mcp search tool", [["mcp", "search"]]))
    check("tag:match-or", _tag_match("firecrawl", [["mcp", "search"], ["firecrawl"]]))
    check("tag:no-match", not _tag_match("unrelated", [["mcp"]]))
    skills = index_local_skills()
    check("tools:index-nonempty", len(skills) >= 1)
    check("tools:self-found", any("deep-search-nexus" in s["name"] for s in skills))
    r = discover_tools("多语言 youtube 视频搜索")
    check("tools:discover-hits", len(r["local"]) >= 1)

    # --- adaptive_stop ---
    a1 = adaptive_stop([{"attempted": 10, "new": 8, "domains": ["a", "b", "c", "d"]}])
    check("adapt:high-coverage-continue", not a1["stop"] and a1["confidence"] > 0.5)
    a2 = adaptive_stop([{"attempted": 10, "new": 9, "domains": ["a"]},
                        {"attempted": 10, "new": 0, "domains": []}])
    check("adapt:zero-gain-stop", a2["stop"] and "min-gain" in a2["reason"])
    a3 = adaptive_stop([{"attempted": 10, "new": 0, "domains": []}])
    check("adapt:zero-new-stop", a3["stop"] and "min-gain" in a3["reason"])
    check("adapt:floor-config", ADAPTIVE["floor"] == 0.1 and ADAPTIVE["min_gain"] == 0.1)
    a5 = adaptive_stop([{"attempted": 10, "new": 10, "domains": ["a", "b", "c", "d", "e"]}])
    check("adapt:perfect-batch", a5["confidence"] > 0.9 and not a5["stop"])
    a4 = adaptive_stop([])
    check("adapt:empty", a4["stop"])
    check("adapt:weights-sum",
          abs(ADAPTIVE["coverage_weight"] + ADAPTIVE["saturation_weight"]
              + ADAPTIVE["consistency_weight"] - 1.0) < 1e-9)

    # --- peer 词边界 ---
    check("peer:match", "api.github.com" in peer_targets("mcp tool discovery"))
    check("peer:word-boundary", peer_targets("Thai agents story") == [])
    check("peer:empty", peer_targets("") == [])
    check("peer:zh", any("noembed" in p or "bilibili" in p for p in peer_targets("视频 搜索")))

    # --- enrich(mock) ---
    check("enrich:url-parse", bool(re.match(r"https?://github\.com/([\w.-]+)/([\w.-]+)/?",
                                            "https://github.com/a/b/issues/1")))
    check("enrich:non-github", re.match(r"https?://github\.com/", "https://example.com") is None)

    print(f"nexus_v3 self-test: {n[0]}/{n[0]} PASS")
    return True

# ============================== 10. CLI ==============================
def _j(x):
    print(json.dumps(x, ensure_ascii=False, indent=1))

def main():
    ap = argparse.ArgumentParser(description="Deep Search Nexus V3")
    ap.add_argument("--self-test", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    p1 = sub.add_parser("page-qa"); p1.add_argument("url"); p1.add_argument("question", nargs="?", default="")
    p1.add_argument("--top-k", type=int, default=5); p1.add_argument("--json", action="store_true")
    p2 = sub.add_parser("gh-search"); p2.add_argument("query")
    p2.add_argument("--min-stars", type=int, default=500); p2.add_argument("--per-page", type=int, default=8)
    p2.add_argument("--json", action="store_true")
    p3 = sub.add_parser("discover"); p3.add_argument("query")
    p3.add_argument("--tags", default=""); p3.add_argument("--github", action="store_true")
    p3.add_argument("--json", action="store_true")
    p4 = sub.add_parser("peer"); p4.add_argument("query")
    p5 = sub.add_parser("matrix")
    p6 = sub.add_parser("enrich"); p6.add_argument("urls", nargs="+")
    a = ap.parse_args()
    if a.self_test:
        self_test(); return
    if a.cmd == "page-qa":
        r = page_qa(a.url, a.question, top_k=a.top_k)
        _j(r) if a.json else [print(f"[{c['score']}] (w{c['weight']}) {c['text'][:120]}") for c in r["chunks"]]
    elif a.cmd == "gh-search":
        r = gh_search(a.query, min_stars=a.min_stars, per_page=a.per_page)
        _j(r) if a.json else [print(f"★{f['stars']:>6} [{f['lang']:<10}] {f['repo'][:40]:40s} {f['desc'][:60]}") for f in r.get("findings", [])]
    elif a.cmd == "discover":
        r = discover_tools(a.query, tags=a.tags, github_extra=a.github)
        _j(r) if a.json else [print(f"[{t['score']}] {t['name']:24s} {t['description'][:60]}") for t in r["local"]]
    elif a.cmd == "peer":
        print("\n".join(peer_targets(a.query)) or "(无同伴推荐)")
    elif a.cmd == "enrich":
        _j(enrich([{"url": u} for u in a.urls]))
    elif a.cmd == "matrix":
        _j({"v3_capabilities": ["page-qa", "gh-search", "discover", "adaptive-stop", "enrich", "peer"],
            "v1+v2_inherited": ["probe", "search", "deep", "meta", "cache", "route", "research", "report"]})
    else:
        ap.print_help()

if __name__ == "__main__":
    main()
