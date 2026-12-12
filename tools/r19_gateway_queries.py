#!/usr/bin/env python3
"""R19: 用网关 GLM-5.3 生成六语区地道 GitHub 查询词，目标是找能升级 deep-search-nexus 的库/技能。
升级维度固定 6 类（源自 nexus.py 逆向前的已知能力面）：
  query-expansion / rerank / dedup-near-duplicate / html-parse-extract / http-fetch-anti-bot / cache-rate-limit
WB 零算力：只走 Loomy 网关。输出 /workspace/r19_queries.json
"""
import json, urllib.request, urllib.error, sys

GK = open('/root/.loomy-quota-bridge/gateway_key.txt').read().strip()
URL = 'http://127.0.0.1:17890/v1/chat/completions'
H = {'Authorization': 'Bearer ' + GK, 'Content-Type': 'application/json'}
MODEL = 'GLM-5.3-Flash'

DIMS = [
    ('query-expansion', 'query rewriting / query expansion for search engines'),
    ('rerank', 'cross-encoder reranking search results'),
    ('dedup', 'near-duplicate / MinHash / SimHash document deduplication'),
    ('html-parse', 'HTML content extraction readability boilerplate removal'),
    ('http-fetch', 'HTTP fetch with anti-bot / stealth headers / proxy rotation'),
    ('cache-ratelimit', 'adaptive rate limiter + TTL cache for web crawlers'),
]
LANGS = [('zh', '中文'), ('en', 'English'), ('ja', '日本語'), ('de', 'Deutsch'), ('ru', 'Русский'), ('ko', '한국어')]

SYSTEM = '''你是搜索系统工程师。为自研多语种检索引擎找能升级它的开源库/工具。
给定升级维度和语种，输出 2 条该语区开发者真正会用的 GitHub 搜索关键词（地道母语，含常用术语/工具名，不要直译腔）。
只输出一个 JSON 字符串数组，不要任何解释、不要对象: ["<query1>","<query2>"]'''

FALLBACK = ['qwen3.8-flash', 'spark-x']
GAP = 3.0

def call(dim, lcode, lname, model=MODEL):
    prompt = f'{SYSTEM}\n\n升级维度: {dim[0]} — {dim[1]}\n语种: {lcode} ({lname})'
    body = {'model': model, 'messages': [{'role': 'user', 'content': prompt}],
            'max_tokens': 900, 'temperature': 0.2, 'reasoning_effort': 'none'}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers=H)
    r = urllib.request.urlopen(req, timeout=70)
    d = json.load(r)
    return d['choices'][0]['message'].get('content') or ''

def parse(txt):
    import re
    # 优先匹配数组（新格式），兼容对象（旧格式）
    m = re.search(r'\[\s*".*?"\s*(,\s*".*?"\s*)*\]', txt, re.S)
    if m:
        try:
            q = json.loads(m.group(0))
            if isinstance(q, list) and q and all(isinstance(x, str) for x in q):
                return q
        except Exception:
            pass
    m = re.search(r'\{[^{}]*"queries"\s*:\s*\[[^\]]*\][^{}]*\}', txt, re.S)
    if m:
        try:
            o = json.loads(m.group(0))
            if o.get('queries'):
                return o['queries']
        except Exception:
            pass
    return None

def main():
    import time, urllib.error
    out = []
    pts = 0
    native = 0
    for dim in DIMS:
        for lcode, lname in LANGS:
            q = None
            for attempt, model in enumerate([MODEL] + FALLBACK):
                try:
                    txt = call(dim, lcode, lname, model)
                    pts += 1
                    q = parse(txt)
                    if q:
                        break
                except urllib.error.HTTPError as e:
                    if e.code == 429:
                        time.sleep(8); continue
                except Exception:
                    time.sleep(4)
            if not q:
                # 确定性兜底：英文维度词（如实标注非母语）
                q = [dim[1]]
            else:
                native += 1
            out.append({'dim': dim[0], 'lang': lcode, 'queries': q, 'native': bool(q and q[0] != dim[1])})
            print(f'{dim[0]:16s} {lcode} -> {q}', flush=True)
            time.sleep(GAP)
    json.dump({'model': MODEL, 'points': pts, 'native_pairs': native, 'total_pairs': len(out),
               'items': out}, open('/workspace/r19_queries.json', 'w'), ensure_ascii=False, indent=2)
    print('OTAL queries:', sum(len(x['queries']) for x in out), 'native pairs:', native, '/', len(out))

if __name__ == '__main__':
    main()
