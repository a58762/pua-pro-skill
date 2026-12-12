#!/usr/bin/env python3
"""第10轮（R17）GitHub 多语种锁 harness 新角度，排除前9轮 666 已知。零 WB 算力。
主题（PUA 第一性原理"Harness——可靠性住在模型外"的投递/装配/加载面）：
harness check / skill loader / description routing / context compaction policy / subagent harness /
tool schema contract / hooks enforcement / sandbox harness / scaffold ablation / harness-aware eval。
多语种：英/中/日/俄/德/韩。沿用教训：短查询词 + 去重 + 403/429 退避。
"""
import json, urllib.request, urllib.error, urllib.parse, time

TOKEN = open('/workspace/tools/cronjob_credentials.env').read().split('GH_DISPATCH_TOKEN=')[1].split('\n')[0].strip()
H = {'Authorization': 'token ' + TOKEN, 'Accept': 'application/vnd.github+json', 'User-Agent': 'gh-r17'}
KNOWN = set(x.lower() for x in json.load(open('/workspace/r17_known.json')))

QUERIES = [
    'agent harness evaluation', 'harness engineering llm agent', 'agent harness benchmark scaffold',
    'skill description routing eval', 'skill loader harness', 'context compaction agent policy',
    'context engineering agent', 'subagent orchestration harness', 'tool schema contract agent',
    'agent hooks enforcement', 'llm harness ablation', 'harness aware evaluation llm',
    'agent scaffold comparison', 'context window management agent', 'prompt compression agent tool',
    'agent observability trace replay', 'agent regression eval harness', 'claude code harness',
    'harness skills agent load', 'agent runtime guardrails hooks',
    '智能体 测试框架 评测', '上下文 压缩 智能体', '技能 路由 描述',
    'エージェント 評価 ハーネス', 'コンテキスト 圧縮 エージェント',
    'агент оценка харнес', 'сжатие контекста агент',
    'agent harness bewertung', 'kontextkompression agent llm',
    '에이전트 하네스 평가', '컨텍스트 압축 에이전트',
]

def search(q):
    url = ('https://api.github.com/search/repositories?q=' + urllib.parse.quote(q)
           + '&sort=stars&order=desc&per_page=10')
    req = urllib.request.Request(url, headers=H)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.load(r).get('items', [])
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):
                time.sleep(10 + attempt * 10)
                continue
            return []
        except Exception:
            time.sleep(2)
    return []

def main():
    seen, findings = set(), []
    for q in QUERIES:
        items = search(q)
        new = 0
        for it in items:
            fn = it.get('full_name', '').lower()
            if not fn or fn in seen or fn in KNOWN:
                continue
            seen.add(fn)
            findings.append({'full_name': it['full_name'], 'stars': it.get('stargazers_count', 0),
                'description': (it.get('description') or '')[:300], 'url': it.get('html_url'),
                'language': it.get('language'), 'pushed_at': it.get('pushed_at'), 'query': q})
            new += 1
        print('[%s] +%d (total %d)' % (q[:36], new, len(findings)), flush=True)
        time.sleep(1.2)
    findings.sort(key=lambda x: -x['stars'])
    json.dump({'known_count': len(KNOWN), 'total': len(findings), 'findings': findings},
              open('/workspace/gh_round10_results.json', 'w'), ensure_ascii=False, indent=1)
    print('=== DONE total=%d ===' % len(findings))

if __name__ == '__main__':
    main()
