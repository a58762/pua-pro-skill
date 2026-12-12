#!/usr/bin/env python3.11
"""R17 headroom 路由矩阵补测（零算力）：内容类型 × 工具名 → saved/锚点。为 headroom-pua 判据表提供一手数据。
#4 纪律：G2(CSV×logs)=0 与 R16(markdown表格×logs)=压 相互矛盾，必须实测消歧，不猜。"""
import os, sys, json
os.environ.setdefault('TIKTOKEN_CACHE_DIR', '/tmp/tiktoken_cache'); os.environ.setdefault('HEADROOM_OFFLINE', '1')
sys.path.insert(0, '/root/.local/share/headroom-venv/lib/python3.11/site-packages')
from headroom import compress
from headroom.transforms.content_detector import detect_content_type

def build(tool_content, tool):
    return [{'role': 'user', 'content': 'audit the tool output and keep every identifier'},
            {'role': 'assistant', 'content': None, 'tool_calls': [{'id': 'c0', 'type': 'function', 'function': {'name': tool, 'arguments': '{}'}}]},
            {'role': 'tool', 'tool_call_id': 'c0', 'content': tool_content}]

csv = ''.join('sku-%04d,warehouse-%d,qty-%d\n' % (i, i % 7, i * 13) for i in range(220))
md = '| sku | warehouse | qty |\n|---|---|---|\n' + ''.join('| sku-%04d | warehouse-%d | %d |\n' % (i, i % 7, i * 13) for i in range(220))
js = json.dumps([{'id': 'req-%04d' % i, 'owner': 'team-%d' % (i % 5), 'status': ['VERIFIED', 'NOT-EARNED'][i % 2]} for i in range(150)])
yml = ''.join('service_%d:\n  name: svc-%d\n  replicas: %d\n  port: %d\n' % (i, i, i % 5, 8000 + i) for i in range(120))
code = ''.join('def fn_%d(a, b):\n    """doc %d"""\n    if a > %d:\n        return a ^ b\n    return b - a\n\n' % (i, i, i) for i in range(90))
ANC = {'csv': ['sku-0107', 'warehouse-6'], 'md': ['sku-0107', 'warehouse-6'], 'json': ['req-0107', 'team-3', 'NOT-EARNED'],
       'yaml': ['service_77', 'port: 8077'], 'code': ['def fn_77', 'return b - a']}
out = []
for name, content in (('csv', csv), ('md', md), ('json', js), ('yaml', yml), ('code', code)):
    assert all(a in content for a in ANC[name]), name
    for tool in ('read_file', 'logs', 'bash', 'unknown_tool'):
        r = compress(build(content, tool), model='gpt-4o'); s = str(r.messages)
        d = detect_content_type(content)
        rec = {'content': name, 'tool': tool, 'type': d.content_type.value, 'conf': round(d.confidence, 2), 'before': r.tokens_before,
               'saved': r.tokens_saved, 'pct': round(100 * r.tokens_saved / r.tokens_before, 1),
               'alive': sum(a in s for a in ANC[name]), 'total': len(ANC[name])}
        out.append(rec); print('%-5s %-12s type=%-17s saved=%5d (%5.1f%%) anchors %d/%d' % (name, tool, rec['type'], rec['saved'], rec['pct'], rec['alive'], rec['total']), flush=True)
json.dump(out, open('/workspace/r17_headroom_matrix.json', 'w'), indent=1)
