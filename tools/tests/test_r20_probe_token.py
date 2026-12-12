#!/usr/bin/env python3
"""R20 回归：probe() 的 github 诊断必须与 fetch() 运行路径一致（带 token）。
RED: 修复前 probe.one() 对所有目标用裸 curl(url,12)，github 匿名探测 → 配额满时 403 假阴性。
GREEN: 修复后 probe 对 github 目标带 Authorization token 头。
用 monkeypatch curl 捕获 headers，确定性不发网络请求。
"""
import importlib.util, os, sys

MOD = '/root/.codebuddy/skills/deep-search-nexus/scripts/nexus.py'
spec = importlib.util.spec_from_file_location('nexus20', MOD)
N = importlib.util.module_from_spec(spec); spec.loader.exec_module(N)

captured = []
def fake_curl(url, timeout=18, accept_encoding=False, headers=None, **kw):
    captured.append({'url': url, 'headers': headers or {}})
    return '{"items":[]}', 200
N.curl = fake_curl

N.probe()  # 会遍历所有 PROBE_TARGETS
gh = [c for c in captured if 'api.github.com' in c['url']]
assert gh, 'github 目标未探测'
auth = gh[0]['headers'].get('Authorization', '')
print(f'github probe Authorization header: {bool(auth)}')
tok = open('/workspace/tools/cronjob_credentials.env').read().split('GH_DISPATCH_TOKEN=')[1].split('\n')[0].strip()
passed = bool(auth) and tok in auth
print(f'token injected: {tok in auth}')
sys.exit(0 if passed else 1)
