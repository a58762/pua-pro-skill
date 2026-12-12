#!/usr/bin/env python3.11
"""R14: 安装唯一 VERIFIED 的跨仓技能 memory-forensics（wshobson/agents）。
依据 r12_eval_artifact.json 三值门：VERIFIED=装；NOT-EARNED/UNVERIFIABLE=不装。
- 用 GitHub Data API base64 通道（raw.githubusercontent 曾卡死 4min，#1 换通道）
- 2 文件：SKILL.md + references/details.md，零外部依赖，user-invocable=true
- 同时落地两个发现目录（CLI 全局 + WorkBuddy），逐字节一致
- 读回验证 frontmatter name/description + 依赖引用可解析（#23 外部客观信号）
"""
import json, os, urllib.request, base64, hashlib, sys, stat

CRED = "/workspace/tools/cronjob_credentials.env"
TOKEN = ""
for l in open(CRED):
    if "=" in l:
        v = l.split("=", 1)[1].strip().strip('"\'')
        if v.startswith(("ghp_", "github_pat_")):
            TOKEN = v
            break
H = {"Authorization": "token " + TOKEN, "User-Agent": "pua-r14-install/1.0"}
REPO = "wshobson/agents"
PREFIX = "plugins/reverse-engineering/skills/memory-forensics/"
FILES = ["SKILL.md", "references/details.md"]
ROOTS = ["/root/.agents/skills/memory-forensics", "/root/.codebuddy/skills/memory-forensics"]

def fetch(path):
    url = f"https://api.github.com/repos/{REPO}/contents/{PREFIX}{path}?ref=main"
    d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=30))
    return base64.b64decode(d["content"])

data = {}
for f in FILES:
    for attempt in range(3):
        try:
            data[f] = fetch(f)
            break
        except Exception as e:
            if attempt == 2:
                print("FATAL fetch", f, repr(e), file=sys.stderr)
                sys.exit(1)
            import time
            time.sleep(1.5)
    print(f"fetched {f}: {len(data[f])}B sha={hashlib.sha256(data[f]).hexdigest()[:12]}")

for root in ROOTS:
    if os.path.islink(root) or (os.path.exists(root) and os.listdir(root)):
        print("SKIP non-empty/symlink:", root)
        continue
    for f, b in data.items():
        out = os.path.join(root, f)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "wb") as fh:
            fh.write(b)
    print("installed ->", root)

# 读回验证（#23）
ok = True
for root in ROOTS:
    sm = os.path.join(root, "SKILL.md")
    if not os.path.exists(sm):
        print("FAIL missing SKILL.md:", root); ok = False; continue
    txt = open(sm, encoding="utf-8").read()
    has_name = "name: memory-forensics" in txt
    has_desc = "description:" in txt[:600]
    dep = os.path.join(root, "references/details.md")
    dep_ok = os.path.exists(dep)
    print(f"verify {root}: name={has_name} desc={has_desc} dep_details={dep_ok} bytes={len(txt.encode())}")
    ok = ok and has_name and has_desc and dep_ok

# 逐字节一致（两个发现目录）
if all(os.path.exists(os.path.join(r, "SKILL.md")) for r in ROOTS):
    a = open(os.path.join(ROOTS[0], "SKILL.md"), "rb").read()
    b = open(os.path.join(ROOTS[1], "SKILL.md"), "rb").read()
    print("cross-root byte-identical:", a == b)
    ok = ok and (a == b)

json.dump({"verdict": "VERIFIED", "installed": ok, "files": FILES,
           "roots": ROOTS,
           "sha": {f: hashlib.sha256(v).hexdigest()[:16] for f, v in data.items()}},
          open("/workspace/r14_install_result.json", "w"), ensure_ascii=False, indent=1)
print("OVERALL:", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
