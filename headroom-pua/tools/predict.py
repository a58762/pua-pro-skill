#!/usr/bin/env python3.11
"""headroom-pua 可执行判据：这段工具输出会不会被 headroom 压？标识符会不会丢？
确定性优先：类型识别直接调 headroom 自己的 detect_content_type + 工具排除集常量，不自己写正则猜。
headroom 不可导入时降级为内置近似，并在输出里标注 degraded（不静默降级，PUA #9）。

用法:
  python3 predict.py --selftest                    回测内置实测矩阵（RED/GREEN 门）
  python3 predict.py --tool logs < big.txt         预测
  python3 predict.py --tool bash --json < big.txt
零 WB 算力：纯本地，不调任何模型。
"""
import argparse, json, os, re, sys

os.environ.setdefault('HEADROOM_OFFLINE', '1')
HR = os.environ.get('HEADROOM_SITE_PACKAGES',
                    '/root/.local/share/headroom-venv/lib/python3.11/site-packages')

_engine = {'degraded': False, 'why': ''}
detect = None
EXCLUDED = frozenset()
try:
    if HR not in sys.path:
        sys.path.insert(0, HR)
    from headroom.transforms.content_detector import detect_content_type as detect
    from headroom.config import (DEFAULT_EXCLUDE_TOOLS, DEFAULT_BYTE_EXACT_EXCLUDE_TOOLS,
                                 DEFAULT_VERBATIM_EXCLUDE_TOOLS)
    EXCLUDED = frozenset(DEFAULT_EXCLUDE_TOOLS) | frozenset(DEFAULT_BYTE_EXACT_EXCLUDE_TOOLS) | \
        frozenset(DEFAULT_VERBATIM_EXCLUDE_TOOLS)
except Exception as e:  # 降级必须可见
    _engine = {'degraded': True, 'why': '%s: %s' % (type(e).__name__, str(e)[:80])}

# ---- 判据表（全部来自 0.46.0 实测，见 references/source-causal.md；改判据先改这里再跑 --selftest）----
# kind: skip=不压 | lossless=压但值还在 | lossy=压且标识符丢
ROUTE = {
    'json_array': 'lossless', 'tabular': 'format', 'build': 'lossy', 'search': 'lossy',
    'diff': 'skip', 'html': 'skip', 'structured_config': 'skip', 'source_code': 'skip', 'text': 'skip',
}
FORMAT_ROUTE = {'csv': 'skip', 'tsv': 'skip', 'fixed_width': 'skip'}  # tabular 内部：其余格式(markdown 表)=lossless
READ_ALIASES = re.compile(r'^(read|read_file|view|cat_file)$')


def detect_type(content):
    """返回 (content_type_value, metadata, confidence)。"""
    if detect is not None:
        try:
            d = detect(content)
            return d.content_type.value, dict(d.metadata), d.confidence
        except Exception as e:
            _engine.update(degraded=True, why='detect raised %s' % type(e).__name__)
    # ---- degraded 近似（与上游顺序一致但只覆盖高确定度特征）----
    s = content.strip()
    if s[:1] in '{[':
        try:
            json.loads(s)
            return 'json_array', {}, 0.9
        except Exception:
            pass
    if re.search(r'^@@ -\d+(?:,\d+)? \+\d+(?:,\d+)? @@', content, re.M):
        return 'diff', {}, 1.0
    if re.search(r'<(?:html|body|div|p|table)[\s>]', content[:2000], re.I):
        return 'html', {}, 0.7
    if sum(bool(re.search(r'^\S+:\d+:\d+', l)) for l in content.splitlines()[:50]) >= 10:
        return 'search', {}, 1.0
    lines = content.splitlines()[:200]
    logish = sum(bool(re.search(r'\b(INFO|WARN|ERROR|DEBUG)\b|\d{2}:\d{2}:\d{2}', l)) for l in lines)
    conf = 0.3 + (logish / max(1, len(lines))) * 0.5
    if lines and conf >= 0.5:
        return 'build', {}, conf
    if re.search(r'^\s*\|.*\|\s*$', content, re.M) and re.search(r'^\s*\|?[\s:-]*\|[\s:|-]*$', content, re.M):
        return 'tabular', {'format': 'markdown'}, 0.8
    if sum(',' in l for l in lines) / max(1, len(lines)) > 0.8:
        return 'tabular', {'format': 'csv'}, 0.8
    return 'text', {}, 0.5


def predict(content, tool):
    ctype, meta, conf = detect_type(content)
    is_read = bool(READ_ALIASES.match(tool or '')) or (tool or '') in EXCLUDED
    kind = ROUTE.get(ctype, 'skip')
    if kind == 'format':
        kind = FORMAT_ROUTE.get(meta.get('format', ''), 'lossless')
    if is_read:
        kind, reason = 'skip', '工具名在排除集(read/grep/view…)，整条不压'
    else:
        reason = {
            'skip': '该内容类型路由到 passthrough，不压',
            'lossless': '会被压，但走 lossless-first，值仍在（仍须压后验锚点）',
            'lossy': '会被压且标识符实测全丢——Exact 标识符必须挪到单独消息',
        }[kind]
    advice = {
        'skip': '不需要防护',
        'lossless': '压后验锚点；要求零丢失则改用 densify()/mode="agent"',
        'lossy': '把标识符抽成单独一条结构化消息（read 类工具名或纯清单），不要和日志/检索结果同条',
    }[kind]
    return {'content_type': ctype, 'format': meta.get('format'), 'confidence': round(conf, 2),
            'tool': tool, 'will_compress': kind != 'skip', 'kind': kind,
            'identifier_risk': kind == 'lossy', 'reason': reason, 'advice': advice,
            'engine': 'degraded' if _engine['degraded'] else 'headroom-detect',
            'engine_note': _engine['why']}


# ---- 实测矩阵（token 绝对值来自 R14/R17 实验，saved>0 即实测被压）----
def _fixtures():
    rows_csv = ''.join('sku-%04d,warehouse-%d,qty-%d\n' % (i, i % 7, i * 13) for i in range(220))
    rows_md = '| sku | warehouse | qty |\n|---|---|---|\n' + ''.join('| sku-%04d | warehouse-%d | %d |\n' % (i, i % 7, i * 13) for i in range(220))
    js = json.dumps([{'id': 'req-%04d' % i, 'owner': 'team-%d' % (i % 5)} for i in range(150)])
    logs = ''.join('2026-12-12 08:%02d:%02d INFO  worker-%d handled job-%d ok\n' % (i % 60, i % 60, i % 9, i) for i in range(260))
    search = ''.join('src/module_%d/handler.py:%d:%d:    def handle_%d(self, key_%d):\n' % (i % 11, i * 3, 12 + i % 40, i, i) for i in range(240))
    diff = ''.join('@@ -%d,3 +%d,4 @@\n context line %d\n-removed_line_%d\n+added_fn_%d(a, b)\n' % (i * 9, i * 9, i, i, i) for i in range(110))
    html = '<html><body>' + ''.join('<div class="row r%d" id="item-%d"><p>Product %d</p></div>\n' % (i, i, i) for i in range(180)) + '</body></html>'
    yml = ''.join('service_%d:\n  name: svc-%d\n  port: %d\n' % (i, i, 8000 + i) for i in range(120))
    code = ''.join('def fn_%d(a, b):\n    if a > %d:\n        return a ^ b\n    return b - a\n\n' % (i, i) for i in range(90))
    skill = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'SKILL.md'), encoding='utf-8').read()
    out = []
    for name, content in (('csv', rows_csv), ('md', rows_md), ('json', js), ('log', logs), ('search', search),
                          ('diff', diff), ('html', html), ('yaml', yml), ('code', code), ('text', skill)):
        for tool in ('read_file', 'logs', 'bash', 'unknown_tool'):
            out.append((name, tool, content))
    return out


# (内容, 工具) -> 实测 saved>0 ?
OBSERVED = {}
for _c in ('csv', 'md', 'json', 'log', 'search', 'diff', 'html', 'yaml', 'code', 'text'):
    for _t in ('read_file', 'logs', 'bash', 'unknown_tool'):
        hot = _t != 'read_file' and _c in ('md', 'json', 'log', 'search')
        OBSERVED[(_c, _t)] = hot
# read_file 路由的 log/search 取自 R14 A2/B2/D4(saved=0)与 U 组 read_file(saved=0)：一律不压


def selftest():
    bad, n = [], 0
    for name, tool, content in _fixtures():
        exp = OBSERVED[(name, tool)]
        got = predict(content, tool)['will_compress']
        n += 1
        if got != exp:
            bad.append((name, tool, exp, got))
    for name, tool, exp, got in bad:
        print('MISMATCH %-6s %-12s observed=%s predicted=%s' % (name, tool, exp, got))
    print('selftest %d/%d  engine=%s %s' % (n - len(bad), n, 'degraded' if _engine['degraded'] else 'headroom-detect', _engine['why']))
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--selftest', action='store_true')
    ap.add_argument('--tool', default='unknown_tool')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    if a.selftest:
        sys.exit(selftest())
    content = sys.stdin.read()
    r = predict(content, a.tool)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
    else:
        print('类型=%s format=%s conf=%.2f 工具=%s' % (r['content_type'], r['format'], r['confidence'], r['tool']))
        print('会不会压=%s (%s)' % ('会' if r['will_compress'] else '不会', r['kind']))
        print('标识符风险=%s' % ('高——实测全丢' if r['identifier_risk'] else '低'))
        print('依据: %s' % r['reason'])
        print('建议: %s' % r['advice'])
        if _engine['degraded']:
            print('!! 引擎降级: %s（结论置信度低于 headroom 原生检测）' % _engine['why'])
        print('提醒: 这是默认有损模式的路由预测；要零丢失用 densify()/mode="agent"，压后必须验锚点')


if __name__ == '__main__':
    main()
