#!/usr/bin/env python3
"""R19-1: GitHub Data API 六语区检索，找能升级 deep-search-nexus 的库/技能。
WB 零算力：GitHub Data API(token) + 本地文件，不调内置 WebSearch/模型。
查询词 = 确定性母语词表（6 维度 × 6 语区 + 通用技术词），不依赖网关。
排除 r17_known.json(666 已知)。候选落 /workspace/r19_candidates.json。
"""
import json, urllib.request, urllib.error, time

TOK = open('/workspace/tools/cronjob_credentials.env').read().split('GH_DISPATCH_TOKEN=')[1].split('\n')[0].strip()
H = {'Authorization': 'token ' + TOK, 'Accept': 'application/vnd.github+json',
     'User-Agent': 'r19-nexus-upgrade-research'}
API = 'https://api.github.com/search/repositories'

# 6 维度 × 母语查询词（确定性，含语区技术社区惯用表达）
QUERIES = [
    # query-expansion
    ('query-expansion', 'en', 'query expansion search rewriting library'),
    ('query-expansion', 'en', 'LLM query rewriting retrieval'),
    ('query-expansion', 'zh', '查询扩展 检索 改写 同义词'),
    ('query-expansion', 'ja', 'クエリ拡張 検索 言い換え'),
    ('query-expansion', 'de', 'Query Expansion Suche Bibliothek'),
    ('query-expansion', 'ru', 'расширение запроса поиск библиотека'),
    # rerank
    ('rerank', 'en', 'cross encoder reranker search results'),
    ('rerank', 'zh', '重排序 交叉编码器 检索 rerank'),
    ('rerank', 'ja', '検索結果 リランキング クロスエンコーダ'),
    ('rerank', 'de', 'Reranking Suchergebnisse Cross Encoder'),
    # dedup
    ('dedup', 'en', 'near duplicate detection minhash simhash document'),
    ('dedup', 'zh', '文本去重 相似重复检测 MinHash SimHash'),
    ('dedup', 'ja', '重複排除 類似文書 MinHash'),
    ('dedup', 'ru', 'дедупликация документов minhash simhash'),
    # html-parse
    ('html-parse', 'en', 'web content extraction readability boilerplate removal'),
    ('html-parse', 'en', 'trafilatura article extraction'),
    ('html-parse', 'zh', '网页正文提取 正文抽取 去噪'),
    ('html-parse', 'ja', 'Webページ 本文抽出 スクレイピング'),
    ('html-parse', 'de', 'Webinhalt Extraktion Readability'),
    # http-fetch / anti-bot
    ('http-fetch', 'en', 'curl impersonate anti bot browser fingerprint'),
    ('http-fetch', 'en', 'stealth HTTP client anti detection'),
    ('http-fetch', 'zh', '爬虫 反爬 指纹 模拟浏览器请求'),
    ('http-fetch', 'ru', 'curl impersonate обход антибот'),
    # cache / rate-limit
    ('cache-ratelimit', 'en', 'adaptive rate limiter web crawler TTL cache'),
    ('cache-ratelimit', 'en', 'robots.txt respectful crawler rate limit'),
    ('cache-ratelimit', 'zh', '限流器 爬虫 速率控制 缓存'),
    ('cache-ratelimit', 'ja', 'レートリミット クローラー キャッシュ'),
    ('cache-ratelimit', 'de', 'Rate Limiter Webcrawler Cache'),
    # 工具发现/维基离线（R19-4 复用）
    ('wiki-offline', 'en', 'local wikipedia offline search dump'),
    ('wiki-offline', 'en', 'wikipedia dump parser search'),
    ('wiki-offline', 'zh', '维基百科 离线 镜像 搜索 转储'),
    ('wiki-offline', 'ja', 'Wikipedia オフライン 検索 ダンプ'),
]
MAX_PER_Q = 12

def search(q):
    url = API + '?q=' + urllib.parse.quote(q) + '&sort=stars&order=desc&per_page=' + str(MAX_PER_Q)
    req = urllib.request.Request(url, headers=H)
    r = urllib.request.urlopen(req, timeout=25)
    return json.load(r)

def main():
    import urllib.parse
    known = set(json.load(open('/workspace/r17_known.json')))
    seen, items, errors = set(), [], []
    for dim, lang, q in QUERIES:
        try:
            d = search(q)
        except urllib.error.HTTPError as e:
            errors.append({'q': q, 'http': e.code}); print('ERR', e.code, q, flush=True); time.sleep(3); continue
        except Exception as e:
            errors.append({'q': q, 'err': str(e)[:80]}); print('ERR', str(e)[:60], q, flush=True); time.sleep(3); continue
        for it in d.get('items', []):
            fn = it['full_name']
            if fn in seen or fn.lower() in known:
                continue
            seen.add(fn)
            items.append({'full_name': fn, 'stars': it.get('stargazers_count', 0),
                          'description': (it.get('description') or '')[:300],
                          'url': it.get('html_url', ''), 'dim': dim, 'lang': lang, 'q': q,
                          'pushed_at': it.get('pushed_at', ''), 'language': it.get('language', '')})
        print(f'[{dim}/{lang}] +{len(d.get("items",[]))} cum={len(items)}  {q}', flush=True)
        time.sleep(1.2)
    items.sort(key=lambda x: -x['stars'])
    json.dump({'total_queries': len(QUERIES), 'errors': errors, 'known_excluded': len(known),
               'total': len(items), 'items': items},
              open('/workspace/r19_candidates.json', 'w'), ensure_ascii=False, indent=2)
    print('DONE total=', len(items), 'errors=', len(errors))

if __name__ == '__main__':
    main()
