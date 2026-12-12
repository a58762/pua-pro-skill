#!/usr/bin/env python3
"""用 GitHub Data API 把 pua-pro-plus v7.13 推到 a58762/pua-pro-skill。
blobs -> tree -> commit -> ref，绕开 git-over-HTTPS 长传输被切。
只读本地暂存目录，不修改任何技能源文件。"""
import os, base64, json, urllib.request, urllib.error, time, random, socket, http.client

TOKEN = open('/workspace/tools/cronjob_credentials.env').read().split('GH_DISPATCH_TOKEN=')[1].split('\n')[0].strip()
REPO = 'a58762/pua-pro-skill'
STAGE = '/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d76-0f3a811e8000/pua_push_stage'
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

def main():
    # 1. 读远端当前 ref 与 base tree（保留未改的文件）
    ref = call('GET', API + '/git/ref/heads/main')['object']['sha']
    base_commit = call('GET', API + '/git/commits/' + ref)
    base_tree = base_commit['tree']['sha']
    print(f'远端基线: {ref[:10]} tree={base_tree[:10]}')

    # 2. 递归收集远端现有 tree 全部 blob（#71 可逆性/防丢文件：远端独有文件必须保留）
    remote_tree = call('GET', API + '/git/trees/' + base_tree + '?recursive=1')['tree']
    remote_blobs = {e['path']: e for e in remote_tree if e['type'] == 'blob'}
    print(f'远端递归 blob 数: {len(remote_blobs)}')

    # 3. 为暂存目录每个文件建 blob
    tree_entries = []
    staged_paths = set()
    for root, dirs, files in os.walk(STAGE):
        dirs[:] = [d for d in dirs if d != '__pycache__']
        for fn in files:
            if fn.endswith(('.pyc', '.bak')) or '.bak.' in fn:
                continue
            path = os.path.relpath(os.path.join(root, fn), STAGE)
            staged_paths.add(path)
            content = open(os.path.join(root, fn), 'rb').read()
            blob = call('POST', API + '/git/blobs', {'content': base64.b64encode(content).decode(), 'encoding': 'base64'})
            tree_entries.append({'path': path, 'mode': '100644', 'type': 'blob', 'sha': blob['sha']})
            print(f'  blob {path}: {blob["sha"][:10]}')
            time.sleep(0.25)  # v7.14: 降低连续 POST 频率,避开 GitHub secondary rate limit

    # 4. 合并远端独有文件（内容寻址 sha 直接复用，不重传），防丢 references/scripts 等
    kept = [remote_blobs[p] for p in remote_blobs if p not in staged_paths]
    print(f'保留远端独有文件 {len(kept)} 个: {[e["path"] for e in kept]}')
    tree_entries += kept
    new_tree = call('POST', API + '/git/trees', {'base_tree': base_tree, 'tree': tree_entries})
    print(f'新 tree: {new_tree["sha"][:10]} ({len(tree_entries)} 文件)')

    # 5. 建 commit
    msg = ('v7.14-contract: 第9轮find-skills实测最强(self-improving-agent 36.6K/skill-creator 459.4K '
           'installs)一手SKILL/eval-artifact/comparator/grader逐行读+真bug修复(晋升机制"重复3+会话→晋升"'
           '过度泛化→occurrence↑≠truth,须passing可执行eval+唯一owner+change-ref+8态机,active-rules是'
           'generated projection,进程锁+临时文件+同目录rename原子写)+完成门硬化(可执行eval artifact:'
           'command参数数组拒shell/最小环境不继承凭证/0600/symlink拒绝+重算一致性;grader反向批评eval弱'
           '断言通过=false confidence;盲评content/structure双维度断言次要)。落self-evolution§7/'
           'completion-gate§16/SKILL§九+#23,91模式连续不变。headroom R9一手源长文档压缩7/7锚点全存活'
           '(两处"丢锚点"经#4定性为测试脚本写反/大小写假警报非工具bug)。增量审计35/35+push回归3/3+6/6'
           '+py_compile PASS。全程WB零算力')
    commit = call('POST', API + '/git/commits', {'message': msg, 'tree': new_tree['sha'], 'parents': [ref]})
    print(f'新 commit: {commit["sha"][:10]}')

    # 6. 更新 ref（force=False，并发安全）
    upd = call('PATCH', API + '/git/refs/heads/main', {'sha': commit['sha'], 'force': False})
    print(f'ref 更新: {upd["object"]["sha"][:10]}')
    print(f'\n✅ 推送成功: https://github.com/{REPO}/commit/{commit["sha"][:12]}')

if __name__ == '__main__':
    main()
