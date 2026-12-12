#!/usr/bin/env python3
"""R17 一手源抓取（零 WB 算力）：GitHub Data API tree?recursive=1 + contents base64。
教训沿用（v7.15 §2g ③）：不走 raw.githubusercontent（曾卡死 4min）、不 clone。
"""
import json, urllib.request, urllib.error, urllib.parse, time, base64, os, re, sys

TOKEN = open('/workspace/tools/cronjob_credentials.env').read().split('GH_DISPATCH_TOKEN=')[1].split('\n')[0].strip()
H = {'Authorization': 'token ' + TOKEN, 'Accept': 'application/vnd.github+json', 'User-Agent': 'gh-r17-src'}
OUT = '/workspace/r17_source'
os.makedirs(OUT, exist_ok=True)

# (repo, skill 目录名或 None=仓库根, 附加文件 glob 关键词列表, 最多抓几个文件)
TARGETS = [
    ('trailofbits/skills', 'harness-writing', None, 6),
    ('obra/superpowers', 'diagnosing-superpowers', None, 2),
    ('affaan-m/ECC', 'eval-harness', None, 3),
    ('affaan-m/ECC', 'strategic-compact', None, 3),
    ('affaan-m/ECC', 'context-budget', None, 3),
    ('affaan-m/ECC', 'gan-style-harness', None, 3),
    ('juliusbrussee/skills', 'context-canary', None, 3),
    ('github/awesome-copilot', 'harness-engineering', None, 2),
    ('samber/cc-skills', 'skill-progressive-disclosure-design', None, 2),
    ('langchain-ai/langchain-skills', 'eval-engineering', None, 3),
    ('walkinglabs/learn-harness-engineering', None, ['README'], 1),
    ('wquguru/harness-books', None, ['README'], 1),
    ('NVIDIA/SkillEvaluator', None, ['README', 'TIER'], 2),
    ('humanlayer/advanced-context-engineering-for-coding-agents', None, ['README', 'ace-andy'], 3),
    ('broomva/harness-engineering', 'harness-engineering-playbook', None, 3),
    ('shareAI-lab/learn-claude-code', None, ['README'], 1),
    ('coleam00/Archon', None, ['README'], 1),
    ('FailproofAI/failproofai', None, ['README'], 1),
    ('rpamis/comet', None, ['README'], 1),
    ('claw-eval/claw-eval', None, ['README'], 1),
]

def call(path):
    """#4 根因定性(2026-12-12 R17): urllib 读 >600KB 的 tree 响应抛 IncompleteRead(读到约600KB被截断),
    旧实现把它当瞬态异常静默重试 3 次×(3s+30s超时)=单仓卡死数分钟; 限流正常(core 4947)。
    修法: 改 curl --compressed(实测 2426 entries 的 tree 一次成功), 非零退出/坏 JSON 才重试。"""
    import subprocess
    url = 'https://api.github.com' + path
    for a in range(3):
        try:
            r = subprocess.run(['curl', '-s', '--compressed', '-m', '60', '-H', 'Authorization: token ' + TOKEN,
                                '-H', 'Accept: application/vnd.github+json', url],
                               capture_output=True, timeout=70)
            if r.returncode == 0 and r.stdout[:1] in (b'{', b'['):
                return json.loads(r.stdout.decode('utf-8'))
            if r.returncode == 0 and b'"message": "Not Found"' in r.stdout:
                return None
        except Exception:
            pass
        time.sleep(4 + a * 4)
    return None

def main():
    report = []
    DONE = {('affaan-m/ECC','eval-harness'), ('affaan-m/ECC','context-budget'), ('obra/superpowers','diagnosing-superpowers')}
    for repo, skill, extra, cap in TARGETS:
        if (repo, skill) in DONE: continue
        r = call('/repos/' + repo)
        if not r:
            report.append({'repo': repo, 'skill': skill, 'error': 'repo 404'}); continue
        br = r.get('default_branch', 'main')
        t = call('/repos/%s/git/trees/%s?recursive=1' % (repo, br))
        if not t or 'tree' not in t:
            report.append({'repo': repo, 'skill': skill, 'error': 'tree fail'}); continue
        paths = [e['path'] for e in t['tree'] if e['type'] == 'blob']
        tag = repo.replace('/', '__') + ('__' + skill if skill else '')
        chosen = []
        if skill:
            cands = [p for p in paths if p.endswith('SKILL.md') and skill in p.lower().replace('_', '-').replace(' ', '-')]
            if not cands:
                cands = [p for p in paths if p.endswith('SKILL.md') and skill.split('-')[-1] in p.lower()]
            chosen = cands[:1]
            if chosen:
                base = os.path.dirname(chosen[0])
                chosen += [p for p in paths if p.startswith(base + '/') and p != chosen[0]
                           and p.endswith('.md')][:cap - 1]
        if extra:
            for k in extra:
                chosen += [p for p in paths if p.lower().endswith('.md') and k.lower() in p.lower() and p not in chosen][:1]
        if not chosen:
            chosen = [p for p in paths if p.lower() in ('readme.md',)][:1]
        files = []
        for p in chosen[:max(cap, 1) + (1 if skill else 0)]:
            c = call('/repos/%s/contents/%s' % (repo, urllib.parse.quote(p)))
            if not c or 'content' not in c:
                continue
            data = base64.b64decode(c['content'].replace('\n', ''))
            fn = os.path.join(OUT, tag + '__' + os.path.basename(p))
            open(fn, 'wb').write(data)
            files.append({'path': p, 'bytes': len(data), 'local': fn})
            time.sleep(0.3)
        report.append({'repo': repo, 'skill': skill, 'stars': r.get('stargazers_count'), 'files': files,
                       'repo_files': len(paths)})
        print('%-52s ★%-6s files=%s' % (repo + ('@' + skill if skill else ''), r.get('stargazers_count'),
                                         [(f['path'][-40:], f['bytes']) for f in files]), flush=True)
        time.sleep(0.5)
    json.dump(report, open('/workspace/r17_source_report.json', 'w'), ensure_ascii=False, indent=1)
    print('DONE repos=%d files=%d' % (len(report), sum(len(x.get('files', [])) for x in report)))

if __name__ == '__main__':
    main()
