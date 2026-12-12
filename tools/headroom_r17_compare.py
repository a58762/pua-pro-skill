#!/usr/bin/env python3.11
"""R17 headroom 零算力对照实验：加强自创技能 headroom-pua（G3 源码级 + 实测）。
WB 零算力：纯本地 venv（HEADROOM_OFFLINE=1），不调网关/内置模型。报 token 绝对值(PUA #9)。

R17 读 0.46.0 源码的两个【新发现】必须实测才采信：
  N1 compress(mode='agent') / densify()：无损-only，强制 verify_lossless round-trip，
     不能证明则回退原文；禁用 ML 压缩 → 确定性、prompt-cache 前缀稳定。
  N2 HEADROOM_PROTECT_READS（默认 '0' 关闭）：opt-in 的文件读字节级保护，
     识别 cat/head/tail/nl/bat/less/more 与 sed -n，防 agent 重复读文件恢复精确字节。
组3 补 R16 残留：diff / html / search / git_status 四类内容 × read_file/logs/bash 路由。
"""
import os, json, sys, subprocess

HDR = '/root/.local/share/headroom-venv/lib/python3.11/site-packages'
os.environ.setdefault('TIKTOKEN_CACHE_DIR', '/tmp/tiktoken_cache')
os.environ.setdefault('HEADROOM_OFFLINE', '1')

SRC = r'''
import os, json, sys, re
sys.path.insert(0, __HDR__)
from headroom import compress
from headroom.transforms.content_detector import detect_content_type

def build(tool_content, tool, args=None):
    return [{'role': 'user', 'content': 'audit the tool output and keep every identifier'},
            {'role': 'assistant', 'content': None,
             'tool_calls': [{'id': 'c0', 'type': 'function',
                             'function': {'name': tool, 'arguments': json.dumps(args or {})}}]},
            {'role': 'tool', 'tool_call_id': 'c0', 'content': tool_content}]

def run(tag, content, anchors, tool, mode=None, args=None):
    kw = {'model': 'gpt-4o'}
    if mode: kw['mode'] = mode
    r = compress(build(content, tool, args), **kw)
    out = str(r.messages)
    det = detect_content_type(content)
    rec = {'tag': tag, 'tool': tool, 'mode': mode or 'default', 'chars': len(content),
           'detected': det.content_type.value, 'conf': round(det.confidence, 2),
           'before': r.tokens_before, 'after': r.tokens_after, 'saved': r.tokens_saved,
           'saved_pct': round(100 * r.tokens_saved / r.tokens_before, 1) if r.tokens_before else 0,
           'alive': sum(a in out for a in anchors), 'total': len(anchors),
           'lossless': getattr(r, 'lossless', None),
           'reverted': (lambda v: v if isinstance(v, int) else len(v or []))(getattr(r, 'reverted_messages', None))}
    assert all(a in content for a in anchors), 'invalid scenario: anchor not in input: ' + tag
    print(f"[{tag:40s}] tool={tool:9s} mode={rec['mode']:7s} type={rec['detected']:17s} conf={rec['conf']:.2f} "
          f"tok {r.tokens_before:6d}->{r.tokens_after:6d} saved={r.tokens_saved:5d} ({rec['saved_pct']:5.1f}%) "
          f"anchors {rec['alive']}/{rec['total']} lossless={rec['lossless']} reverted={rec['reverted']}", flush=True)
    return rec

# ---------- 输入材料（锚点全部逐字写进输入，assert 兜底） ----------
evj = open('/workspace/r12_eval_artifact.json', encoding='utf-8').read()
C = ['NOT-EARNED', 'UNVERIFIABLE', 'VERIFIED', 'user-invocable', 'assembly_cost', 'grader_critique']
rows = ''.join('sku-%04d,warehouse-%d,qty-%d,bin-A%d\n' % (i, i % 7, i * 13, i % 3) for i in range(220))
T = ['sku-0000', 'sku-0107', 'sku-0219', 'warehouse-6', 'bin-A2']
logs = ''.join('2026-12-12 08:%02d:%02d INFO  worker-%d handled job-%d ok latency=%dms\n' % (i % 60, i % 60, i % 9, i, i * 7) for i in range(260))
L = ['worker-8', 'job-259', 'latency=1813ms']
diff = ''.join('@@ -%d,3 +%d,4 @@\n context line %d\n-removed_line_%d\n+added_fn_%d(a, b)\n+  return a ^ b\n' % (i * 9, i * 9, i, i, i) for i in range(110))
D = ['added_fn_109', 'removed_line_54', '@@ -981,3']
html = '<html><body>' + ''.join('<div class="row r%d" id="item-%d"><p>Product %d description text for the catalog page.</p></div>\n' % (i, i, i) for i in range(180)) + '</body></html>'
H = ['id="item-179"', 'class="row r77"', 'Product 42']
search = ''.join('src/module_%d/handler.py:%d:%d:    def handle_%d(self, key_%d):\n' % (i % 11, i * 3, 12 + i % 40, i, i) for i in range(240))
S = ['module_7/handler.py', 'key_199', 'handle_239']

reports = []
# 组1: 默认(可能有损) vs mode=agent(无损)
for tag, content, anc, tool, args in [
    ('G1 eval JSON', evj, C, 'logs', None),
    ('G2 CSV 表格', rows, T, 'logs', None),
    ('G3 规整日志', logs, L, 'logs', None),
    ('G4 unified diff', diff, D, 'logs', None),
]:
    reports.append(run(tag, content, anc, tool, None, args))
    reports.append(run(tag, content, anc, tool, 'agent', args))
# 组2: 读命令保护 PROTECT_READS=0/1（子进程切换环境变量）
import sys as _s
if _s.argv[1] == 'reads':
    reports.append(run('R1 bash cat 日志', logs, L, 'bash', None, {'command': 'cat /tmp/app.log'}))
    reports.append(run('R2 bash cat 日志+锚点清单', 'KEY ANCHORS:\n' + '\n'.join('- ' + a for a in L) + '\n' + logs, L, 'bash', None, {'command': 'cat /tmp/app.log'}))
    reports.append(run('R3 bash grep 输出', search, S, 'bash', None, {'command': 'grep -rn "def handle" src/'}))
# 组3: 未覆盖类型 × 路由
if _s.argv[1] == 'types':
    for tag, content, anc in [('diff', diff, D), ('html', html, H), ('search', search, S)]:
        for tool in ('read_file', 'logs', 'bash'):
            reports.append(run('U %s' % tag, content, anc, tool))
    print(json.dumps(reports))
else:
    print(json.dumps(reports))
'''.replace('__HDR__', repr(HDR))

def child(kind, protect):
    env = dict(os.environ, HEADROOM_PROTECT_READS=protect)
    r = subprocess.run([sys.executable, '-c', SRC, kind], env=env, capture_output=True, text=True, timeout=280)
    for ln in r.stdout.split('\n'):
        if ln.startswith('[{'):
            return json.loads(ln), r.stderr[-600:]
        if ln.startswith('['):
            print(('[PROTECT=%s] ' % protect) + ln, flush=True)
    return None, r.stderr[-600:]

def main():
    out = {'mode': [], 'reads': [], 'types': []}
    a, e1 = child('mode', '0'); out['mode'] = a
    for protect in ('0', '1'):
        b, e2 = child('reads', protect); out['reads'].append({'protect_reads': protect, 'records': b})
    c, e3 = child('types', '0'); out['types'] = c
    if not (a and c and all(x['records'] for x in out['reads'])):
        print('CHILD ERROR', e1, e2, e3)
    json.dump(out, open('/workspace/r17_headroom_compare.json', 'w'), ensure_ascii=False, indent=1)
    print('=== DONE mode=%d reads=%d types=%d ===' % (len(a or []), sum(len(x['records'] or []) for x in out['reads']), len(c or [])))

if __name__ == '__main__':
    main()
