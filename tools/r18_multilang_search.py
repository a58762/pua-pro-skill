#!/usr/bin/env python3.11
"""R18: 用网关生成的六语区地道查询词跑 nexus 零额度检索,线索落盘。WB 零算力。"""
import json, subprocess, re, sys, time

NX = '/root/.codebuddy/skills/deep-search-nexus/scripts/nexus.py'
probe = json.load(open('/workspace/gateway_lang_probe.json'))
txt = probe['text']
j = json.loads(txt[txt.index('{'):txt.rindex('}') + 1])
queries = []
for lang, arr in j['B'].items():
    for q in arr:
        queries.append((lang, q))
# 追加核查查询:60 Samvatsara 列表 + 2026 年份名
queries += [
    ('en', 'list of 60 Samvatsara names Hindu calendar Prabhava Vibhava Shukla'),
    ('en', '2026 Vikram Samvat which Samvatsara name year'),
    ('en', '2026 Shaka Samvat 1948 Samvatsara name'),
    ('zh', '六十 萨姆瓦特萨拉 年名 列表 印度历'),
]

out = []
for i, (lang, q) in enumerate(queries, 1):
    langs = lang if lang != 'en' else 'en'
    cmd = [sys.executable, NX, 'search', q, '--langs', langs, '--limit', '5']
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        body = r.stdout
        # nexus 输出格式: "  - [chan/lang] 标题" 后跟缩进行 "      https://url"
        lines = [l.strip() for l in body.splitlines() if l.strip().startswith('http')]
        chan = re.search(r'通道成功 (\S+)', body)
        print('[%d/%d] %s [%s] 通道%s 线索%d' % (i, len(queries), q[:42], lang,
              chan.group(1) if chan else '?', len(lines)), flush=True)
        out.append({'lang': lang, 'query': q, 'channels': chan.group(1) if chan else '',
                    'lines': lines})
    except subprocess.TimeoutExpired:
        print('[%d/%d] TIMEOUT %s' % (i, len(queries), q[:42]), flush=True)
        out.append({'lang': lang, 'query': q, 'timeout': True, 'lines': []})

json.dump({'model': probe['model'], 'queries': out}, open('/workspace/r18_multilang_results.json', 'w'),
          ensure_ascii=False, indent=1)
print('DONE 查询数', len(out), '总线索', sum(len(x['lines']) for x in out))
