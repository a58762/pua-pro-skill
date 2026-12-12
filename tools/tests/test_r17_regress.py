#!/usr/bin/env python3.11
"""R17 两个生产 bug 的回归测试。用法: python3.11 tools/tests/test_r17_regress.py

fail-to-pass 状态(self-evolution §10a,如实标注):两个用例都是修复**之后**写的,修复前版本未留档,
RED 未取到 => 本文件只证明"修复后 GREEN",不证明"用例能抓到原 bug"。属 residual,不是已满足契约的回归用例。
t2 只做源码级断言(call() 不含 urlopen),不是行为级复现;行为级复现需 >600KB 的 GitHub tree 响应,未做。"""
import json, os, subprocess, sys, tempfile

PY = '/root/.codebuddy/skills/headroom-pua/tools/predict.py'
FETCH = '/workspace/tools/fetch_r17_source.py'


def t1():  # headroom-pua v1.0 判据 bug:CSV 不压;predict 自测全绿
    r = subprocess.run([sys.executable, PY, '--selftest'], capture_output=True, text=True, timeout=300)
    out = r.stdout + r.stderr
    assert r.returncode == 0 and '40/40' in out and 'headroom-detect' in out, out[-800:]


def t2():  # 抓取 bug:urllib 读大 tree 抛 IncompleteRead;修复后用 curl --compressed
    src = open(FETCH, encoding='utf-8').read()
    assert 'curl' in src and '--compressed' in src and "'-m', '60'" in src, 'curl 超时参数缺失'
    assert 'import urllib.request' not in src.split('def call')[0].split('def main')[0] if 'def main' in src else True
    body = src[src.index('def call'):src.index('def call') + 900]
    assert 'urlopen' not in body, 'call() 仍用 urllib'


def t3():  # 清单守卫
    G = '/root/.codebuddy/skills/pua-pro-plus/scripts/checklist_guard.py'
    with tempfile.TemporaryDirectory() as d:
        p, st = os.path.join(d, 'c.md'), os.path.join(d, 'st')
        open(p, 'w').write('- [ ] A\n- [x] B\n')
        run = lambda *x: subprocess.run([sys.executable, G, *x, '--state', st], capture_output=True, text=True)
        assert run('init', p).returncode == 0
        assert run('init', p).returncode != 0, '重复 init 未拒绝'
        v = run('verify', p); assert v.returncode == 0 and '完成 1  未完成 1' in v.stdout, v.stdout
        open(p, 'a').write('- [ ] C\n')
        assert run('verify', p).returncode == 2, '改写未检出'
        assert run('verify', os.path.join(d, 'no.md')).returncode != 0


if __name__ == '__main__':
    for name, fn in [('predict 自测', t1), ('抓取 curl', t2), ('清单守卫', t3)]:
        fn(); print('PASS', name)
    print('3/3')
