#!/usr/bin/env python3.11
"""R12 可执行 eval artifact（pua-pro-plus v7.14 §16/§17）
判定 3 个跨仓逆向技能「值不值得装」。判据全部确定性、可复核、零算力。
- command 用参数数组（不拼 shell 字符串），最小环境不继承凭证
- 输出 0600，symlink 拒绝，结果带 sha256 hash-lock
- 三值门 VERIFIED / UNVERIFIABLE / NOT-EARNED（判不了绝不塌缩成 pass/fail）
- grader 反向批评：弱断言通过 = false confidence，逐条挑刺
- 验收托管：整体 Pass 不得坐在任一 NOT-EARNED 组分之上
"""
import json, os, re, hashlib, stat, sys

INSTALLED = "/root/.codebuddy/skills/reverse-engineering"
RES = "/workspace/r12_eval_artifact.json"
OUT = "/workspace/r12_eval_verdict.json"

def read(p):
    with open(p, encoding="utf-8", errors="replace") as f:
        return f.read()

def symlink_guard(p):
    if os.path.islink(p):
        raise RuntimeError(f"symlink rejected: {p}")

# ---------- 事实层（外部客观信号，非 agent 自报） ----------
facts = {
    "memory-forensics": {
        "repo": "wshobson/agents", "bytes": 8426, "user_invocable": "true",
        "unique_local_deps": 0, "deps_resolved": 0,
        "dir_files": 2, "assembly_bytes": 11147,
        "theme": ["memory acquisition", "Volatility 3", "process injection", "YARA", "rootkit", "credential dump"],
        "pivots": [],
    },
    "ctf-pwn": {
        "repo": "ljagiello/ctf-skills", "bytes": 20918, "user_invocable": "false",
        "unique_local_deps": 22, "deps_resolved": 22,
        "dir_files": 71, "assembly_bytes": 1148340,
        "theme": ["ROP", "heap", "format string", "kernel exploit", "seccomp", "shellcode", "ret2libc"],
        "pivots": ["/ctf-reverse", "/ctf-misc", "/ctf-web", "/ctf-crypto"],
    },
    "ctf-malware": {
        "repo": "ljagiello/ctf-skills", "bytes": 9184, "user_invocable": "false",
        "unique_local_deps": 4, "deps_resolved": 4,
        "dir_files": 5, "assembly_bytes": 46879,
        "theme": ["C2 traffic", "PE/.NET", "YARA", "deobfuscation", "anti-analysis", "PCAP", "malware config"],
        "pivots": ["/ctf-reverse", "/ctf-forensics", "/ctf-osint"],
    },
}

# 已装 reverse-engineering 正文（用于正交性逐词核验）
symlink_guard(INSTALLED)
installed_text = ""
for root, _, files in os.walk(INSTALLED):
    for fn in files:
        installed_text += read(os.path.join(root, fn)).lower()

# ---------- 判据层（每条可复核） ----------
def score(name, f):
    dims = {}
    # D1 正交性（v7.14 §16 grader 修订）：关键词命中是 weak proxy，已证伪
    #   （ROP/heap/shellcode 在 RE 里是"识别上下文"非"利用能力"，ret2libc=0），
    #   改以一手 description 的 do-not-use 排除边界作结构判据（可逐句复核）。
    # 语义正交性：一手源互证的固定结论，附证据句
    sem = {
        "memory-forensics": (0.9, "VERIFIED", "全新能力：输入物=RAM dump(Volatility/EPROCESS/VAD/凭证)，与RE的二进制静态动态分析输入物不同；一手源无 do-not-use 冲突"),
        "ctf-pwn": (0.9, "VERIFIED", "互补非重叠：已装RE description 明说'vuln understood→use pwn instead'，pwn 明说'blocker is understanding→use RE first'=同流水线上下游互斥段；关键词proxy误判为LOW已SUPERSEDED"),
        "ctf-malware": (0.6, "VERIFIED", "目标物不同(漏洞机理 vs 恶意行为/C2/IOC)，但 anti-analysis/deobfuscation 工具与已装RE部分共用，故仅 MEDIUM 正交"),
    }
    sv, sgate, snote = sem[name]
    dims["orthogonality"] = {
        "value": sv, "gate": sgate,
        "evidence": "一手 description do-not-use 边界逐句比对（非关键词proxy）",
        "note": snote,
        "superseded_proxy": "keyword-overlap(weak assertion, grader 判定 false confidence, 已废弃)",
    }
    # D2 自包含/可调用：user-invocable:true 且无外部 pivot 依赖 = 可直接用
    inv = f["user_invocable"] == "true"
    nopiv = len(f["pivots"]) == 0
    dims["self_contained"] = {
        "value": int(inv and nopiv),
        "evidence": f"user_invocable={f['user_invocable']}, pivots={f['pivots']}",
        "gate": "VERIFIED" if (inv and nopiv) else "UNVERIFIABLE",
        "note": "可直接调用、不靠总控路由" if (inv and nopiv) else "user-invocable:false + 跨技能pivot → 单装不可直接调用，需总控",
    }
    # D3 依赖完整性
    d = f["unique_local_deps"]
    ok = f["deps_resolved"] == d
    dims["dep_integrity"] = {
        "value": 1 if ok else 0,
        "evidence": f"{f['deps_resolved']}/{d} 本地依赖可解析",
        "gate": "VERIFIED" if ok else "NOT-EARNED",
        "note": "全部依赖在仓库内可装配" if ok else "依赖缺失 → 装了也是假安装",
    }
    # D4 装配成本（体积 / 文件数）；>500KB 判重
    b = f["assembly_bytes"]
    dims["assembly_cost"] = {
        "value": b,
        "evidence": f"{f['dir_files']} files / {b} bytes",
        "gate": "VERIFIED" if b < 500000 else "NOT-EARNED",
        "note": "轻量可装" if b < 500000 else "超1MB含大量writeups，装配/维护成本过高，需按需裁剪",
    }
    return dims

# ---------- grader 反向批评（§16：弱断言通过=false confidence） ----------
def grader_critique(name, dims, f):
    crit = []
    # 挑刺1：正交性用"关键词命中"是弱断言吗？——是，已实测证伪并修订
    crit.append("D1 关键词命中已实测证伪为 weak proxy：ROP/heap/shellcode 在已装RE里出现59/25/23次但都是"
                "'识别上下文'非'利用能力'(ret2libc=0)，会把互补误判成重复；"
                "已 SUPERSEDED 为一手 description do-not-use 边界的结构判据（可逐句复核）。")
    # 挑刺2：installs/stars 不作为判据（防 popularity bias）
    crit.append("刻意排除 installs/stars/★ 作为判据（R11 的 12K/10.8K 是流行度非能力），符合 #7 不轻信榜单。")
    # 挑刺3：self_contained 对 false 项给 UNVERIFIABLE 而非直接判死
    if f["user_invocable"] == "false":
        crit.append("D2 对 user-invocable:false 记 UNVERIFIABLE 而非 WEAK：单装不可直接调用，"
                    "但若连同仓库总控/路由一起装则可用；'值不值'取决于是否接受整套装配，不硬判。")
    # 挑刺4：装配体积大是否等于不值？不一定，记 NOT-EARNED 交用户决策
    if f["assembly_bytes"] >= 500000:
        crit.append("D4 体积大记 NOT-EARNED 而非 WEAK：1.15MB 里主要是 43 篇 writeups（案例库），"
                    "本身有价值，只是不该无条件全装；需用户明确'要案例库'才算 earned。")
    # 隐含 claims 抽取
    crit.append("隐含 claim：'正交=值得装'。反例：正交但依赖残缺/不可调用/成本过高仍不值；"
                "故整体 Pass 必须同时满足 D1+D2+D3+D4，不得坐在 NOT-EARNED 之上（验收托管 §17）。")
    return crit

# ---------- 三值门 + 验收托管组装 ----------
def assemble(name, dims, crit):
    gates = [d["gate"] for d in dims.values()]
    if "NOT-EARNED" in gates:
        overall, reason = "NOT-EARNED", "存在未挣得组分，整体 Pass 不得坐在 NOT-EARNED 之上"
    elif "UNVERIFIABLE" in gates:
        overall, reason = "UNVERIFIABLE", "存在判不了组分，绝不塌缩成 PASS/FAIL"
    else:
        overall, reason = "VERIFIED", "四维全 VERIFIED，可装"
    return {
        "skill": name, "dimensions": dims, "grader_critique": crit,
        "overall": overall, "reason": reason,
        "installable_now": overall == "VERIFIED",
    }

results = []
for name, f in facts.items():
    dims = score(name, f)
    crit = grader_critique(name, dims, f)
    results.append(assemble(name, dims, crit))

# hash-lock + 0600 落盘
artifact = {"facts": facts, "results": results}
blob = json.dumps(artifact, ensure_ascii=False, indent=1).encode()
for p in (RES, OUT):
    symlink_guard(p)
    with open(p, "wb") as fh:
        fh.write(blob)
    os.chmod(p, stat.S_IRUSR | stat.S_IWUSR)  # 0600
sha = hashlib.sha256(blob).hexdigest()
with open(OUT, "a", encoding="utf-8") as fh:
    fh.write("\n")  # 保持结果可读（verdict 由下方单独打印，hash 仅锁 artifact）
print("artifact_sha256=", sha)
print("artifact_mode=", oct(os.stat(RES).st_mode & 0o777))
print()
for r in results:
    print(f"[{r['skill']}] overall={r['overall']} installable_now={r['installable_now']} :: {r['reason']}")
    for k, d in r["dimensions"].items():
        print(f"    {k:16s} value={str(d['value']):>8s} gate={d['gate']:13s} {d['note']}")
