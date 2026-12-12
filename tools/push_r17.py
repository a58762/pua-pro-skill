#!/usr/bin/env python3.11
"""R17: 推 PUA v7.16 + headroom-pua v2.0 + tools/evidence/docs 到 a58762/pua-pro-skill(Data API,保留远端其余文件)。"""
import os, base64, json, time, random, socket, http.client, urllib.request, urllib.error
STAGE = '/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d76-0f3a811e8000/pua_push_stage_r17_root'
TOKEN = open('/workspace/tools/cronjob_credentials.env').read().split('GH_DISPATCH_TOKEN=')[1].split('\n')[0].strip()
REPO = 'a58762/pua-pro-skill'
API = f'https://api.github.com/repos/{REPO}'
H = {'Authorization': 'token ' + TOKEN, 'Accept': 'application/vnd.github+json',
     'Content-Type': 'application/json', 'User-Agent': 'pua-api-push'}

# transient 重试（#66/#67）：连接层断连/超时/5xx/429 有界重试；4xx(除429) permanent 立即失败。
# 幂等性前提(#71)：GET 天然幂等；POST blobs/trees/commits 内容寻址同 payload 同 SHA；
# PATCH ref force=False 并发安全。全部操作可安全重试。
MAX_RETRIES = 5  # v7.14: GitHub secondary rate limit 需更多次有界退避(内容寻址幂等安全)
BASE_BACKOFF = 0.8
CALL_DEADLINE = 120.0  # 单次 call 总预算秒
TRANSIENT_HTTP = {429, 500, 502, 503, 504}
# GitHub secondary rate limit(abuse detection)会对高频连续 POST 返回 400 + HTML "Bad request"
# 页面(非 JSON API error)。此 400 是瞬态、可安全重试(内容寻址幂等)；真 400 带 JSON
# API error 体(如 invalid tree)仍 fail fast。判据:响应体含 '<html' 或 'Bad request'。
def _is_abuse_400(code, body):
    if code != 400:
        return False
    b = (body or '').lower()
    return '<html' in b or 'bad request' in b or 'rate limit' in b

def _is_transient(e):
    if isinstance(e, urllib.error.HTTPError):
        return e.code in TRANSIENT_HTTP
    if isinstance(e, (http.client.RemoteDisconnected, ConnectionError,
                      socket.timeout, TimeoutError)):
        return True
    if isinstance(e, urllib.error.URLError):
        # 网络层 reason 多为 transient（DNS 抖动/连接重置）；permanent 的 HTTPError 已被上面分支处理
        return True
    return False

def call(method, url, payload=None, _sleep=time.sleep):
    """有界重试的 API 调用。_sleep 可注入用于回归测试。"""
    data = json.dumps(payload).encode() if payload is not None else None
    short = url.split('/')[-1][:40]
    deadline = time.monotonic() + CALL_DEADLINE
    last = None
    for attempt in range(1, MAX_RETRIES + 1):
        req = urllib.request.Request(url, data=data, headers=H, method=method)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors='replace')[:400]
            abuse400 = _is_abuse_400(e.code, body)
            if (e.code in TRANSIENT_HTTP or abuse400) and attempt < MAX_RETRIES:
                wait = BASE_BACKOFF * (2 ** (attempt - 1)) + random.uniform(0, BASE_BACKOFF)
                print(f'  [retry {attempt}/{MAX_RETRIES}] {method} {short} HTTP {e.code} '
                      f'-> {wait:.2f}s')
                _sleep(wait)
                last = e
                continue
            print(f'API {method} {short} -> HTTP {e.code}: {body}')
            raise  # 4xx permanent 或重试耗尽，fail fast
        except (http.client.RemoteDisconnected, urllib.error.URLError,
                ConnectionError, socket.timeout, TimeoutError) as e:
            if attempt < MAX_RETRIES and time.monotonic() < deadline:
                wait = BASE_BACKOFF * (2 ** (attempt - 1)) + random.uniform(0, BASE_BACKOFF)
                print(f'  [retry {attempt}/{MAX_RETRIES}] {method} {short} '
                      f'{type(e).__name__} -> {wait:.2f}s')
                _sleep(wait)
                last = e
                continue
            print(f'API {method} {short} -> {type(e).__name__} (重试耗尽)')
            raise
    raise last

MSG = ("v7.16-contract: 修正上个 commit 的布局错误——v7.16 被误放进 pua-pro-plus/ 子目录而仓库根 SKILL.md 仍是 v7.15;本 commit 把 v7.16 写回根布局并删除 pua-pro-plus/ 旁支副本。"
       "v7.16 内容: 第10轮 harness 专题(find-skills 19 查询词 83 技能+GitHub 六语区 30 查询 187 新候选;GLM-5.3 主判 76= YES3/NO72/ERR1)+一手源逐行读落地六块:"
       "(1)技能拆分决策 samber@skill-progressive-disclosure-design(触发只由 description 定/默认不拆/三轴/罕见但关键不下沉/加载率<20%内联 20-80%甜点 >80%提升/架构eval)落 skill-engineering 2h;"
       "(2)上下文金丝雀+压缩时机+headroom 有损/无损+常驻预算落 context-heatmap 14;"
       "(3)会话诊断证据纪律 obra@diagnosing-superpowers 落 causal-debugging 6;"
       "(4)仓内 harness 六件套 github@harness-engineering+奖励黑客'改写清单掩盖未完成'落 self-evolution 9,新增 scripts/checklist_guard.py;"
       "(5)修两个真 bug:抓取 urllib 读大 tree 抛 IncompleteRead 被当瞬态重试致卡死->curl --compressed;headroom-pua v1.0 判据'CSV会压'被实测证伪->v2.0+tools/predict.py 自测40/40;"
       "(6)fail-to-pass 契约+未评分不计零(Tracely-ai/mirobody-eval)落 self-evolution 10。91 模式标题逐字不变(只行尾追加)。回归测试 3/3(修后写,RED 未取到,如实标注)。全程 WB 零算力。"
       "headroom-pua v2.0-pua: SKILL.md 重写+tools/predict.py+references/source-causal.md。")

def main():
    ref = call('GET', API + '/git/ref/heads/main')['object']['sha']
    base_tree = call('GET', API + '/git/commits/' + ref)['tree']['sha']
    remote_tree = call('GET', API + '/git/trees/' + base_tree + '?recursive=1')['tree']
    remote_blobs = {e['path']: e for e in remote_tree if e['type'] == 'blob'}
    print('远端基线: %s blob=%d' % (ref[:10], len(remote_blobs)), flush=True)
    tree_entries, staged = [], set()
    for root, dirs, files in os.walk(STAGE):
        dirs[:] = [d for d in dirs if d != '__pycache__']
        for fn in files:
            if fn.endswith(('.pyc', '.bak')) or '.bak.' in fn:
                continue
            path = os.path.relpath(os.path.join(root, fn), STAGE)
            staged.add(path)
            content = open(os.path.join(root, fn), 'rb').read()
            blob = call('POST', API + '/git/blobs', {'content': base64.b64encode(content).decode(), 'encoding': 'base64'})
            tree_entries.append({'path': path, 'mode': '100644', 'type': 'blob', 'sha': blob['sha']})
            print('  blob %s: %s' % (path, blob['sha'][:10]), flush=True)
            time.sleep(0.25)
    kept = [remote_blobs[p] for p in remote_blobs if p not in staged and not p.startswith('pua-pro-plus/')]
    print('删除远端旁支目录 pua-pro-plus/ 的文件数: %d' % sum(1 for p in remote_blobs if p.startswith('pua-pro-plus/')), flush=True)
    print('保留远端独有文件 %d 个' % len(kept), flush=True)
    # 显式删除:base_tree 会继承未列出条目,删除必须传 sha=None 的显式条目
    for p in remote_blobs:
        if p.startswith('pua-pro-plus/'):
            tree_entries.append({'path': p, 'mode': '100644', 'type': 'blob', 'sha': None})
    new_tree = call('POST', API + '/git/trees', {'base_tree': base_tree, 'tree': tree_entries})
    commit = call('POST', API + '/git/commits', {'message': MSG, 'tree': new_tree['sha'], 'parents': [ref]})
    upd = call('PATCH', API + '/git/refs/heads/main', {'sha': commit['sha'], 'force': False})
    json.dump({'commit': commit['sha'], 'ref': upd['object']['sha'], 'tree': new_tree['sha'],
               'base': ref, 'staged': len(staged), 'kept': len(kept), 'remote_before': len(remote_blobs)},
              open('/workspace/r17_push_receipt.json', 'w'), indent=1)
    print('推送成功 %s staged=%d kept=%d' % (commit['sha'][:12], len(staged), len(kept)))

if __name__ == '__main__':
    main()
