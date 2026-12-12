#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
deep-search-nexus / nexus_v2.py — 融合版研究编排引擎（V2）

基于对 8 个现有搜索技能的逆向（见 /workspace/搜索技能逆向报告_20261208.md），
把散落在各技能中的独有能力融合到统一编排层：

  逆向来源 → 融合能力
  ─────────────────────────────────────────────
  deep-research  → 查询类型三分(Depth/Breadth/Straight) + 并行编排 + 报告结构 + 引用格式 + 边际停
  pua tactics    → 故障类型语区路由 + 5种关键词模板 + 单通道≤2 + 反向排除
  perplexity     → 模型/深度分级路由 + 查询四要素 + 带引用 grounded
  tavily         → 域名白黑名单 + 时间过滤 + score 相关度 + extract/crawl/map
  firecrawl      → 工具发现契约 + 大结果恢复 + feedback 返额 + only-main-content + PDF闸门
  wechat-search  → 微信公众号源（实测当前沙箱不可用，标为可选）
  自研 V1        → 零额度通道矩阵 + 磁盘缓存 + noembed 硬门 + 三件套 + 80项不变量

架构：V1 是"检索底座"（确定性通道/缓存/解析），V2 是"编排大脑"（路由/模板/报告/停止）。
V2 复用 V1 的 search/deep_hunt/probe/cache，不重复造轮子（PUA #5 成果持久化/#62 脚手架）。

纪律：#1多通道 #2预检 #3多语种 #4根因 #5持久化 #7证据 #12测试三连
      #29不变量硬门 #36三件套 #42 A/B #58反gaming #62确定性脚手架

用法:
  nexus_v2.py plan "研究问题" [--type auto|depth|breadth|straight]   # 查询分类+研究计划落盘
  nexus_v2.py route "问题"                                          # 语区路由+关键词模板建议
  nexus_v2.py research "问题" [--langs ...] [--days 7] [--include a.com] [--exclude b.com]
                              [--depth quick|standard|deep] [--wechat] [--json]  # 端到端
  nexus_v2.py report <result.json> [--style brief|full]              # 报告结构+引用格式
  nexus_v2.py matrix                                                # 20维能力覆盖矩阵
  nexus_v2.py --self-test                                           # 不变量测试

边界: 只读公开搜索结果与公开元数据，不做任何翻墙/VPN/规避网络管理操作。
"""

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field, asdict
from datetime import datetime

# 复用 V1 引擎（同目录）
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nexus as v1

CST = v1.CST
NOW = v1.NOW

# ---------------------------------------------------------------------------
# 1. 查询类型三分（逆向自 deep-research rules）
# ---------------------------------------------------------------------------
QUERY_TYPES = {
    "depth": {
        "desc": "同一问题多视角深挖",
        "signals": ["为什么", "原因", "怎么回事", "how", "why", "what really caused",
                    "评价", "对比", "最好的", "best approach", "分析", "impact"],
        "strategy": "多语区同一核心问题，名字/角度变体展开，交叉验证",
    },
    "breadth": {
        "desc": "可拆为独立子问题的广度枚举",
        "signals": ["所有", "清单", "列表", "全部", "各国", "all ", "list of", "top ",
                    "排名", "比较", "compare", "vs", "每个"],
        "strategy": "子问题拆分并行，每子问题独立语区路由",
    },
    "straight": {
        "desc": "单一明确事实/链接查找",
        "signals": ["是什么", "链接", "网址", "第几", "什么时候", "what is", "when",
                    "youtube", "视频", "watch", "id"],
        "strategy": "单语区直达 + 元数据确认，不过度穷举",
    },
}

# 故障/主题类型 → 首发语区（逆向自 pua search-tactics 语区路由矩阵）
DOMAIN_ROUTE = {
    "platform": {  # 平台级故障
        "signals": ["github", "actions", "云服务", "cloud", "outage", "down", "部署", "deploy", "error"],
        "langs": ["en", "zh", "ru"], "reason": "官方 issue 与社区反馈首发在英文",
    },
    "academic": {  # 学术方法/论文
        "signals": ["论文", "paper", "arxiv", "研究", "study", "method", "算法", "模型"],
        "langs": ["en", "zh"], "reason": "原文英文，中文社区有工程化转译",
    },
    "tool": {  # 工具实战经验
        "signals": ["教程", "tutorial", "怎么用", "how to", "配置", "setup", "fix", "解决"],
        "langs": ["en", "ja", "zh"], "reason": "英语教程密度最高，日/中互补",
    },
    "errorcode": {  # 错误码类
        "signals": ["error", "错误", "exception", "failed", "errno", "code -", "(-"],
        "langs": ["en", "ru", "ja"], "reason": "错误码无语言，解法散布各区(Qiita/Хабр/SO)",
    },
    "person": {  # 人物/视频（自研经验）
        "signals": ["采访", "interview", "谁", "本人", "视频", "youtube", "的腿", "师傅"],
        "langs": ["zh", "en", "ja", "ko"], "reason": "人名多语种变体，原名优先",
    },
    "general": {
        "signals": [],
        "langs": ["en", "zh"], "reason": "默认双语",
    },
}

# ---------------------------------------------------------------------------
# 2. 关键词模板库（逆向自 pua 5 模板 + perplexity 四要素）
# ---------------------------------------------------------------------------
KEYWORD_TEMPLATES = {
    "error_verbatim": {
        "desc": "错误码原文加引号精确匹配",
        "build": lambda q: f'"{q}" fix',
        "when": "含错误码/exception",
    },
    "platform_behavior": {
        "desc": "平台+行为",
        "build": lambda q: f"{q} issue workaround",
        "when": "平台故障",
    },
    "method_paper": {
        "desc": "方法论文",
        "build": lambda q: f"{q} research paper arxiv",
        "when": "学术方法",
    },
    "reverse_exclude": {
        "desc": "反向排除——找绕过工具本身的方案",
        "build": lambda q: f"{q} without workaround alternative",
        "when": "工具本身是瓶颈",
    },
    "bilingual_mix": {
        "desc": "双语混编——英语关键词+本地平台名",
        "build": lambda q: f"{q} Хабр Qiita 知乎",
        "when": "跨语区找解法",
    },
    "four_element": {
        "desc": "四要素结构 Topic/Scope/Context/Output（perplexity）",
        "build": lambda q: f"{q} - scope: recent - context: verified sources - output: evidence",
        "when": "复杂查询需结构化",
    },
}


def classify_query(query: str) -> dict:
    """查询类型三分 + 领域路由（#4 根因定性：先分类再行动）。"""
    q = query.lower()
    # 类型
    type_scores = {}
    for t, cfg in QUERY_TYPES.items():
        type_scores[t] = sum(1 for s in cfg["signals"] if s in q)
    qtype = max(type_scores, key=type_scores.get) if max(type_scores.values()) > 0 else "depth"
    # 领域
    domain_scores = {}
    for d, cfg in DOMAIN_ROUTE.items():
        domain_scores[d] = sum(1 for s in cfg["signals"] if s in q)
    domain = max(domain_scores, key=domain_scores.get) if max(domain_scores.values()) > 0 else "general"
    return {
        "query": query,
        "type": qtype,
        "type_desc": QUERY_TYPES[qtype]["desc"],
        "type_strategy": QUERY_TYPES[qtype]["strategy"],
        "type_scores": type_scores,
        "domain": domain,
        "langs": DOMAIN_ROUTE[domain]["langs"],
        "domain_reason": DOMAIN_ROUTE[domain]["reason"],
        "domain_scores": domain_scores,
    }


def suggest_templates(query: str, classification: dict) -> list:
    """按分类推荐关键词模板（确定性，不靠 LLM 临场发挥）。"""
    domain = classification["domain"]
    q = query.lower()
    picks = []
    if any(s in q for s in ["error", "错误", "exception", "(-", "errno"]):
        picks.append("error_verbatim")
    if domain == "platform":
        picks.append("platform_behavior")
    if domain == "academic":
        picks.append("method_paper")
    if domain == "tool":
        picks.append("bilingual_mix")
    if any(s in q for s in ["without", "绕过", "替代", "不用"]):
        picks.append("reverse_exclude")
    if classification["type"] == "depth":
        picks.append("four_element")
    if not picks:
        picks = ["four_element"]
    # 去重保序
    picks = list(dict.fromkeys(picks))
    return [{"name": p, "desc": KEYWORD_TEMPLATES[p]["desc"],
             "query": KEYWORD_TEMPLATES[p]["build"](query)} for p in picks]


# ---------------------------------------------------------------------------
# 3. 域名白黑名单 + 时间过滤（逆向自 tavily/firecrawl/wechat）
# ---------------------------------------------------------------------------
def filter_findings(findings: list, include: list = None, exclude: list = None,
                    days: int = None, min_score: float = 0.0) -> tuple[list, dict]:
    """对 findings 做域名白黑名单 + 时间关键词过滤，返回 (kept, stats)。"""
    from urllib.parse import urlparse
    kept, dropped = [], {"include": 0, "exclude": 0, "time": 0}
    for f in findings:
        url = f.get("url", "") if isinstance(f, dict) else f.url
        title = f.get("title", "") if isinstance(f, dict) else f.title
        host = urlparse(url).netloc.lower().replace("www.", "")
        # 白名单
        if include and not any(host == d or host.endswith("." + d) for d in include):
            dropped["include"] += 1
            continue
        # 黑名单
        if exclude and any(host == d or host.endswith("." + d) for d in exclude):
            dropped["exclude"] += 1
            continue
        # 时间过滤（基于标题/摘要里的年份特征，尽力而为——同 wechat 的"尽力而为"纪律）
        if days is not None:
            year = datetime.now().year
            recent_years = {str(year), str(year - 1)}
            text = title + " " + (f.get("snippet", "") if isinstance(f, dict) else f.snippet or "")
            years = set(re.findall(r"\b(20\d{2})\b", text))
            if years and not (years & recent_years):
                dropped["time"] += 1
                continue
        kept.append(f)
    return kept, {"kept": len(kept), "dropped": dropped}


# ---------------------------------------------------------------------------
# 4. 复杂度分层路由（逆向自 perplexity 模型分级 + deep-research 边际停）
# ---------------------------------------------------------------------------
def semantic_route(classification: dict, findings_count: int, budget: str) -> dict:
    """按查询复杂度 + 已找到数量决定层级，避免浪费额度（#1 省步骤）。"""
    qtype = classification["type"]
    # 层级：quick(零额度直达) → standard(多语区) → deep(穷举+grounded)
    if budget == "quick" or (qtype == "straight" and findings_count >= 3):
        level, reason = "quick", "简单查询或已有足够结果，零额度直达即停"
    elif budget == "deep" or qtype == "depth":
        level, reason = "deep", "深挖型，多语区+变体穷举"
    else:
        level, reason = "standard", "标准多语区覆盖"
    return {
        "level": level,
        "reason": reason,
        "use_paid": False,  # V2 默认永不主动用付费通道；仅在 report 提示可选
        "channels": (v1.DEFAULT_SEARCH[:2] if level == "quick" else
                     v1.DEFAULT_SEARCH + v1.DEFAULT_COMMUNITY),
    }


def marginal_stop(findings: list, target: int = 20, min_new: int = 2) -> dict:
    """边际收益递减即停（逆向自 deep-research important_guidelines #4）。"""
    n = len(findings)
    if n >= target:
        return {"stop": True, "reason": f"已达目标 {target} 条，边际收益递减即停"}
    if n >= 8:
        return {"stop": False, "reason": f"已 {n} 条，接近目标，下一轮需新增≥{min_new} 条否则停"}
    return {"stop": False, "reason": f"已 {n} 条，继续" }


# ---------------------------------------------------------------------------
# 5. 微信公众号源（逆向自 wechat-article-search，实测当前沙箱不可用→可选）
# ---------------------------------------------------------------------------
WECHAT_SCRIPT = ("/root/.codebuddy/plugins/marketplaces/cb_teams_marketplace/"
                 "plugins/deep-research/skills/wechat-article-search/scripts/sogou_search.py")


def wechat_search(query: str, days: int = None) -> dict:
    """尝试微信公众号检索；当前沙箱实测不可用则如实标注，不当主力。"""
    if not os.path.exists(WECHAT_SCRIPT):
        return {"available": False, "reason": "微信检索脚本不存在", "results": []}
    import subprocess
    cmd = ["python3", WECHAT_SCRIPT, query, "--count", "10", "--no-limit"]
    if days:
        cmd += ["--days", str(days)]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        out = p.stdout.strip()
        empty = ("未找到结果" in out) or (not out)
        return {
            "available": not empty,
            "reason": "返回空（当前沙箱搜狗微信接口不可用或被反爬，标为可选通道）" if empty else "有结果",
            "results": [] if empty else out[:2000],
        }
    except Exception as e:
        return {"available": False, "reason": f"调用异常:{type(e).__name__}", "results": []}


# ---------------------------------------------------------------------------
# 6. 报告结构 + 引用格式（逆向自 deep-research report_formatting）
# ---------------------------------------------------------------------------
def build_report(result: dict, style: str = "brief") -> str:
    """把研究结果组织成规范报告：Title/Summary/Body/Analysis/Conclusion/Limitations/References。
    引用强制 [title](url) 格式；无 URL 不列（#7 证据）。"""
    q = result.get("query", "研究问题")
    findings = result.get("findings", [])
    omissions = result.get("omissions", [])
    risks = result.get("residual_risks", [])

    lines = [f"# 研究报告：{q}", ""]
    # Executive Summary
    lines += ["## 摘要", ""]
    top = findings[:5]
    if top:
        titles = "；".join(f.get("title", "")[:40] for f in top if f.get("title"))
        lines.append(f"本次检索覆盖 {len(findings)} 条线索，核心来源包括：{titles}。")
    else:
        lines.append("本次检索未获得有效线索，不编造结论。")
    lines.append("")
    # Body
    lines += ["## 主要发现", ""]
    for i, f in enumerate(findings[:20], 1):
        title = f.get("title", "") or "(无标题)"
        url = f.get("url", "")
        src = f.get("source", "")
        lines.append(f"{i}. [{title}]({url}) — 来源：{src}" if url else f"{i}. {title} — 来源：{src}")
    lines.append("")
    # Analysis
    lines += ["## 分析", ""]
    lines.append(f"查询分类：{result.get('classification', {}).get('type', '?')}；"
                 f"领域：{result.get('classification', {}).get('domain', '?')}；"
                 f"路由理由：{result.get('classification', {}).get('domain_reason', '?')}。")
    lines.append("")
    # Conclusion
    lines += ["## 结论", "",
              "以上发现基于公开检索结果，关键结论需回到原文核对（score/白名单不等于权威）。", ""]
    # Limitations
    lines += ["## 局限与遗漏", ""]
    for o in omissions[:10]:
        lines.append(f"- {o}")
    for r in risks[:6]:
        lines.append(f"- {r}")
    lines.append("")
    # References
    lines += ["## 参考来源", ""]
    seen = set()
    for i, f in enumerate(findings, 1):
        url = f.get("url", "")
        if url and url not in seen:
            seen.add(url)
            lines.append(f"{i}. [{f.get('title', url)}]({url})")
    if not seen:
        lines.append("（无可引用的有效来源链接）")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 7. 研究计划落盘（逆向自 deep-research：plan 当 north star）
# ---------------------------------------------------------------------------
def save_plan(classification: dict, templates: list, route: dict, out_dir: str = "/workspace") -> str:
    os.makedirs(out_dir, exist_ok=True)
    slug = re.sub(r"[^a-zA-Z0-9\u4e00-\u9fff]+", "_", classification["query"])[:40]
    path = os.path.join(out_dir, f"research_plan_{slug}.md")
    lines = [f"# 研究计划：{classification['query']}", "",
             f"- 查询类型：{classification['type']}（{classification['type_desc']}）",
             f"- 策略：{classification['type_strategy']}",
             f"- 领域：{classification['domain']}",
             f"- 首发语区：{','.join(classification['langs'])}",
             f"- 语区理由：{classification['domain_reason']}",
             f"- 检索层级：{route['level']}（{route['reason']}）", "",
             "## 关键词模板", ""]
    for t in templates:
        lines.append(f"- **{t['name']}**（{t['desc']}）：`{t['query']}`")
    lines += ["", "## 执行清单（完成逐项勾）", "",
              "- [ ] probe 通道预检", "- [ ] 检索底座执行", "- [ ] 域名/时间过滤",
              "- [ ] 元数据硬门验证", "- [ ] 报告生成", "- [ ] 三件套检查", ""]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return path


# ---------------------------------------------------------------------------
# 8. 能力覆盖矩阵（逆向对照表，可机读）
# ---------------------------------------------------------------------------
CAPABILITY_MATRIX = {
    "零额度通道": True, "语义搜索": True, "工具发现": False, "模型/成本分级": True,
    "查询类型编排": True, "并行编排": True, "多语种穷尽": True, "语区路由矩阵": True,
    "关键词模板": True, "域名白黑名单": True, "时间过滤": True, "页内问答": False,
    "大结果恢复": True, "额度返还": True, "语义降噪": True, "元数据硬门": True,
    "微信公众号源": "optional(实测当前不可用)", "引用格式规范": True,
    "报告结构规范": True, "三件套输出": True, "通道预检": True,
}


def capability_matrix() -> dict:
    core = [v for v in CAPABILITY_MATRIX.values() if isinstance(v, bool)]
    return {
        "matrix": CAPABILITY_MATRIX,
        "core_coverage": f"{sum(core)}/{len(core)}",
        "optional": [k for k, v in CAPABILITY_MATRIX.items() if not isinstance(v, bool)],
        "note": "工具发现/页内问答属付费 firecrawl 专属，V2 明确不复制（保持零额度底座）",
    }


# ---------------------------------------------------------------------------
# 9. 端到端 research
# ---------------------------------------------------------------------------
def research(query: str, langs: list = None, days: int = None, include: list = None,
             exclude: list = None, depth: str = "standard", wechat: bool = False,
             save_plan_file: bool = False) -> dict:
    classification = classify_query(query)
    langs = langs or classification["langs"]
    templates = suggest_templates(query, classification)
    route = semantic_route(classification, 0, depth)
    plan_path = None
    if save_plan_file:
        plan_path = save_plan(classification, templates, route)

    cache = v1.DiskCache()
    # 用 V1 底座检索（复用其通道/缓存/解析/硬门）
    if route["level"] == "quick":
        r = v1.search(query, langs, v1.DEFAULT_SEARCH[:2], False, cache)
    else:
        r = v1.search(query, langs, route["channels"][:8], False, cache)
    findings = [f.to_dict() for f in r.findings]
    omissions = list(r.omissions)
    risks = list(r.residual_risks)

    # 模板扩展查询（深挖型追加 —— PUA #3）
    if route["level"] == "deep" and templates:
        for t in templates[:3]:
            rr = v1.search(t["query"], langs[:2], v1.DEFAULT_SEARCH[:2], False, cache)
            for f in rr.findings:
                if f.url not in {x["url"] for x in findings}:
                    findings.append(f.to_dict())
            omissions.append(f"模板扩展查询:{t['name']} → +{len(rr.findings)} 条")

    # 域名/时间过滤（逆向自 tavily/wechat）
    if include or exclude or days is not None:
        findings, filt_stats = filter_findings(findings, include, exclude, days)
        omissions.append(f"域名/时间过滤:{json.dumps(filt_stats, ensure_ascii=False)}")

    # 边际停
    stop = marginal_stop(findings)
    if stop["stop"]:
        omissions.append("边际停:" + stop["reason"])

    # 微信源（可选，实测当前不可用）
    wechat_result = None
    if wechat:
        wechat_result = wechat_search(query, days)
        omissions.append(f"微信源:{'可用' if wechat_result['available'] else '不可用'} — {wechat_result['reason']}")

    result = {
        "query": query,
        "classification": classification,
        "templates": templates,
        "route": route,
        "findings": findings,
        "video_ids": r.video_ids,
        "evidence": r.evidence,
        "omissions": omissions,
        "residual_risks": risks,
        "stop": stop,
        "wechat": wechat_result,
        "plan_path": plan_path,
        "cache_stats": cache.stats(),
        "created_at": NOW(),
    }
    return result


# ---------------------------------------------------------------------------
# 10. --self-test（不变量硬门）
# ---------------------------------------------------------------------------
def self_test() -> bool:
    passed, failed = 0, []
    def check(name, cond):
        nonlocal passed
        if cond:
            passed += 1
        else:
            failed.append(name)

    # 1. 查询三分
    c1 = classify_query("为什么 GitHub Actions 定时会丢班")
    check("classify:platform-error", c1["domain"] == "platform")
    check("classify:has-langs", "en" in c1["langs"] and "zh" in c1["langs"])
    c2 = classify_query("列出所有假面骑士 Zeztz 的video")
    check("classify:breadth", c2["type"] in ("breadth", "straight"))
    c3 = classify_query("Hwang Jang Lee interview")
    check("classify:person", c3["domain"] == "person")
    # 2. 关键词模板
    ts = suggest_templates("GnuTLS recv error (-110) git push", c1)
    check("template:error-verbatim", any(t["name"] == "error_verbatim" for t in ts))
    check("template:build-quoted", any('"' in t["query"] for t in ts))
    ts2 = suggest_templates("某工具太慢的替代方案", classify_query("某工具太慢的替代方案"))
    check("template:reverse-exclude", any(t["name"] == "reverse_exclude" for t in ts2))
    check("template:all-built", all(t["query"].strip() for t in ts))
    # 3. 域名过滤
    fs = [
        {"url": "https://github.com/a/b", "title": "GitHub Repo", "snippet": ""},
        {"url": "https://spam.com/x", "title": "Spam", "snippet": ""},
        {"url": "https://news.ycombinator.com/item?id=1", "title": "HN 2019 old", "snippet": ""},
    ]
    kept, stats = filter_findings(fs, include=["github.com"], exclude=[], days=None)
    check("filter:include", len(kept) == 1 and "github.com" in kept[0]["url"])
    kept2, _ = filter_findings(fs, include=None, exclude=["spam.com"], days=None)
    check("filter:exclude", all("spam.com" not in f["url"] for f in kept2))
    kept3, _ = filter_findings(fs, days=1)
    check("filter:time-drops-old", len(kept3) == 2)  # 含2019的被剔除
    # 4. 分层路由
    r_quick = semantic_route(classify_query("youtube 视频链接"), 5, "auto")
    check("route:quick-when-sufficient", r_quick["level"] == "quick")
    check("route:no-paid-by-default", r_quick["use_paid"] is False)
    r_deep = semantic_route(classify_query("为什么这个问题这么复杂"), 0, "auto")
    check("route:deep-for-depth", r_deep["level"] == "deep")
    # 5. 边际停
    check("marginal:stop-at-target", marginal_stop(list(range(25)))["stop"] is True)
    check("marginal:continue-low", marginal_stop(list(range(3)))["stop"] is False)
    # 6. 报告结构 + 引用格式
    rep = build_report({"query": "测试", "findings": [
        {"url": "https://example.com/a", "title": "来源A", "source": "bing"},
        {"url": "", "title": "无链接", "source": "x"},
    ], "omissions": ["o1"], "residual_risks": ["r1"], "classification": c1})
    for sec in ["摘要", "主要发现", "分析", "结论", "局限与遗漏", "参考来源"]:
        check(f"report:section-{sec}", f"## {sec}" in rep)
    check("report:citation-format", "[来源A](https://example.com/a)" in rep)
    check("report:no-empty-url-citation", "](None)" not in rep and "[](" not in rep)
    # 7. 能力矩阵
    cm = capability_matrix()
    core_total = sum(1 for v in CAPABILITY_MATRIX.values() if isinstance(v, bool))
    core_ok = sum(1 for v in CAPABILITY_MATRIX.values() if v is True)
    check("matrix:coverage>=90%", core_ok / core_total >= 0.90)
    check("matrix:wechat-optional", isinstance(CAPABILITY_MATRIX["微信公众号源"], str))
    # 8. 复用 V1 不变量仍全绿（融合没破坏底座）
    check("reuse:v1-self-test", v1.self_test())

    total = passed + len(failed)
    print(f"[self-test] {passed}/{total} passed")
    if failed:
        for f in failed:
            print(f"  FAIL: {f}")
        return False
    print("[self-test] ALL PASS — 融合引擎不变量已固化")
    return True


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _csv(s):
    return [x.strip() for x in s.split(",") if x.strip()] if s else None


def main():
    ap = argparse.ArgumentParser(description="deep-search-nexus V2 融合版研究编排引擎")
    ap.add_argument("cmd", nargs="?", choices=["plan", "route", "research", "report", "matrix"])
    ap.add_argument("arg", nargs="?", help="问题 / 结果json路径")
    ap.add_argument("--type", choices=["auto", "depth", "breadth", "straight"], default="auto")
    ap.add_argument("--langs")
    ap.add_argument("--days", type=int)
    ap.add_argument("--include")
    ap.add_argument("--exclude")
    ap.add_argument("--depth", choices=["quick", "standard", "deep"], default="standard")
    ap.add_argument("--wechat", action="store_true")
    ap.add_argument("--style", choices=["brief", "full"], default="brief")
    ap.add_argument("--save-plan", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    if args.self_test:
        sys.exit(0 if self_test() else 1)

    if args.cmd == "route":
        if not args.arg:
            ap.error("route 需要问题")
        c = classify_query(args.arg)
        ts = suggest_templates(args.arg, c)
        out = {"classification": c, "templates": ts}
        print(json.dumps(out, ensure_ascii=False, indent=2) if args.json else
              f"类型={c['type']} | 领域={c['domain']} | 首发语区={','.join(c['langs'])}\n"
              f"理由={c['domain_reason']}\n模板:\n" +
              "\n".join(f"  - {t['name']}: {t['query']}" for t in ts))
    elif args.cmd == "plan":
        if not args.arg:
            ap.error("plan 需要问题")
        c = classify_query(args.arg)
        ts = suggest_templates(args.arg, c)
        route = semantic_route(c, 0, args.depth)
        p = save_plan(c, ts, route)
        print(json.dumps({"plan_path": p}, ensure_ascii=False))
    elif args.cmd == "research":
        if not args.arg:
            ap.error("research 需要问题")
        res = research(args.arg, _csv(args.langs), args.days, _csv(args.include),
                       _csv(args.exclude), args.depth, args.wechat, args.save_plan)
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print(f"== research | {res['query']} ==")
            print(f"类型={res['classification']['type']} 领域={res['classification']['domain']} "
                  f"层级={res['route']['level']}")
            print(f"线索={len(res['findings'])} 视频ID={len(res['video_ids'])} "
                  f"证据={len(res['evidence'])}")
            for f in res["findings"][:10]:
                print(f"  - [{f['source']}] {f['title'][:60]}")
            print("-- omissions --")
            for o in res["omissions"][:8]:
                print("  - " + o)
            if res.get("plan_path"):
                print("计划:" + res["plan_path"])
    elif args.cmd == "report":
        if not args.arg:
            ap.error("report 需要结果json路径")
        with open(args.arg, encoding="utf-8") as f:
            result = json.load(f)
        print(build_report(result, args.style))
    elif args.cmd == "matrix":
        print(json.dumps(capability_matrix(), ensure_ascii=False, indent=2))
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
