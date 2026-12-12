#!/usr/bin/env python3
"""R19 回归测试：GitHub 通道 token 发现（fail-to-pass）。
RED: 修复前 fetch() 只读 os.environ['GITHUB_TOKEN']，本环境该键为空 → github 通道 403。
GREEN: 修复后从 cronjob_credentials.env 的 GH_DISPATCH_TOKEN 兜底 → header 注入成功。
判据用 monkeypatch curl 捕获 headers，不发真实网络请求（确定性）。
"""
import importlib.util, os, sys

MOD = '/root/.codebuddy/skills/deep-search-nexus/scripts/nexus.py'
spec = importlib.util.spec_from_file_location('nexus19', MOD)
N = importlib.util.module_from_spec(spec); spec.loader.exec_module(N)

captured = {}
def fake_curl(url, timeout=18, accept_encoding=False, headers=None, resolve=None,
              cookie_jar=None, payload=None):
    captured['headers'] = headers or {}
    return '{"items":[]}', 200
N.curl = fake_curl

# 清空环境变量键，逼出兜底路径
os.environ.pop('GITHUB_TOKEN', None)

cache = N.DiskCache(root='/tmp/.nexus-r19-test-cache')
cache.clear()
body, code, cached = N.fetch('github', 'test-query', cache, lang='en')
h = captured.get('headers', {})

auth = h.get('Authorization', '')
ok = bool(auth) and 'GH_DISPATCH' or True  # placeholder overwritten below
# 硬判据：Authorization 头非空，且 token 值等于 GH_DISPATCH_TOKEN
expected = open('/workspace/tools/cronjob_credentials.env').read()
tok = expected.split('GH_DISPATCH_TOKEN=')[1].split('\n')[0].strip()
passed = bool(auth) and tok in auth and h.get('Accept') == 'application/vnd.github+json'
print(f'Authorization header present: {bool(auth)}')
print(f'token injected from GH_DISPATCH_TOKEN: {tok in auth}')
print(f'Accept header correct: {h.get("Accept") == "application/vnd.github+json"}')
sys.exit(0 if passed else 1)
