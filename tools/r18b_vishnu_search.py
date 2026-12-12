#!/usr/bin/env python3.11
"""R18b:网关生成多语种查询词 → nexus 零额度穷尽检索"毗湿奴年/Vishvavasu/Kollam Era"。WB零算力。"""
import json, subprocess, re, sys

NX = '/root/.codebuddy/skills/deep-search-nexus/scripts/nexus.py'
probe = json.load(open('/workspace/gateway_vishnu_probe.json'))
txt = probe['text']
# 网关 JSON 可能被 max_tokens 截断在 C 部分;B 部分查询词仍完整,用正则从 B 段提取
m = re.search(r'"B"\s*:\s*\{(.*?)\}\s*,\s*"C"', txt, re.S)
block = m.group(1) if m else ''
queries = []
for lang in ['en','hi','de','ru','ja','zh']:
    lm = re.search(r'"' + lang + r'"\s*:\s*\[(.*?)\]', block, re.S)
    if lm:
        queries += [(lang, q) for q in re.findall(r'"([^"]+)"', lm.group(1))]
print('从网关B段提取查询词', len(queries))
# 追加定向核查
queries += [
    ('en', 'Kollam Era also called Vishnu Era Malayalam calendar origin'),
    ('en', 'Vishvavasu Samvatsara 2025 2026 which year'),
    ('hi', 'विष्णु वर्ष क्या है कलेंडर संवत'),
    ('zh', '毗湿奴年 说法 印度历 毗湿瓦瓦苏'),
    ('zh', '科拉姆纪元 毗湿奴 历法 喀拉拉'),
]
out = []
for i, (lang, q) in enumerate(queries, 1):
    try:
        r = subprocess.run([sys.executable, NX, 'search', q, '--langs', lang, '--limit', '5'],
                           capture_output=True, text=True, timeout=120)
        body = r.stdout
        urls = [l.strip() for l in body.splitlines() if l.strip().startswith('http')]
        titles = [l.strip() for l in body.splitlines() if re.search(r'\]\s+\S', l) and not l.strip().startswith('http')]
        chan = re.search(r'通道成功 (\S+)', body)
        print('[%d/%d] %-13s 通道%-6s 线索%d  %s' % (i, len(queries), lang,
              chan.group(1) if chan else '?', len(urls), q[:38]), flush=True)
        out.append({'lang': lang, 'query': q, 'channels': chan.group(1) if chan else '',
                    'urls': urls, 'titles': titles[:8]})
    except subprocess.TimeoutExpired:
        print('[%d/%d] TIMEOUT %s' % (i, len(queries), q[:40]), flush=True)
        out.append({'lang': lang, 'query': q, 'timeout': True, 'urls': [], 'titles': []})
json.dump({'model': probe['model'], 'queries': out}, open('/workspace/r18b_vishnu_results.json', 'w'),
          ensure_ascii=False, indent=1)
print('DONE', len(out), 'urls', sum(len(x['urls']) for x in out))
