#!/usr/bin/env python3.11
"""R14 headroom 零算力对照实验：'试试看区别'。
WB 零算力：纯本地 CLI（HEADROOM_OFFLINE=1 + 预热 tiktoken cache），不调网关/内置模型。
复用 R9 验证过的 headroom.compress 调用方式，报 token 绝对值(PUA #9) + 锚点存活。

对照维度（真区别，非凑数）：
A 已下沉的技能正文(memory-forensics SKILL 8426B + details 2721B) vs
B 未下沉的散文大正文(ctf-pwn SKILL 20918B, writeup 风格) vs
C 结构化 JSON(eval artifact) —— 三类不同内容类型
× 工具路由 read_file / logs / bash —— v7.10 已证'内容类型竞争'非纯行数阈值
关键纪律：标识符/命令/硬数字放结构化清单 vs 散文，锚点存活差异。
"""
import os, json, sys
os.environ.setdefault('TIKTOKEN_CACHE_DIR', '/tmp/tiktoken_cache')
os.environ.setdefault('HEADROOM_OFFLINE', '1')
sys.path.insert(0, '/root/.local/share/headroom-venv/lib/python3.11/site-packages')
from headroom import compress

MF = '/root/.codebuddy/skills/memory-forensics/'
mf_skill = open(MF + 'SKILL.md', encoding='utf-8').read()
mf_details = open(MF + 'references/details.md', encoding='utf-8').read()
pwn = open('/tmp/skill_ctf-pwn.md', encoding='utf-8').read()
evj = open('/workspace/r12_eval_artifact.json', encoding='utf-8').read()

def build(tool_content, tool='read_file'):
    return [{'role': 'user', 'content': '判定逆向技能是否值得安装并保全关键锚点'},
            {'role': 'assistant', 'content': None,
             'tool_calls': [{'id': 'c0', 'type': 'function',
                             'function': {'name': tool, 'arguments': '{}'}}]},
            {'role': 'tool', 'tool_call_id': 'c0', 'content': tool_content}]

def run(tag, content, anchors, tool):
    r = compress(build(content, tool), model='gpt-4o')
    out = str(r.messages)
    alive = [a for a in anchors if a in out]
    missing = [a for a in anchors if a not in out]
    rec = {'tag': tag, 'tool': tool, 'chars': len(content),
           'before': r.tokens_before, 'after': r.tokens_after, 'saved': r.tokens_saved,
           'saved_pct': round(100 * r.tokens_saved / r.tokens_before, 1) if r.tokens_before else 0,
           'alive': len(alive), 'total': len(anchors), 'missing': missing}
    print(f"[{tag:42s}] tool={tool:9s} {len(content):6d}字符 "
          f"tok {r.tokens_before}->{r.tokens_after} saved={r.tokens_saved}({rec['saved_pct']}%) "
          f"锚点{len(alive)}/{len(anchors)}")
    if missing:
        print(f"    !! 丢失: {missing[:6]}")
    return rec

# 三类真实锚点（#4 修正：必须是一手源里逐字存在的字面，且真的写进输入；
#   否则是 v7.14 §16 明令禁止的 weak assertion / 假警报）
A = ['winpmem_mini_x64.exe', 'windows.malfind', 'windows.pstree', 'Volatility 3',
     'LiME', 'PAGE_EXECUTE_READWRITE', 'Cobalt_Strike_Beacon', 'Chain of custody']
B = ['ret2libc', 'House of Apple 2', 'one_gadget', '__free_hook', 'seccomp',
     'cyclic(200)', 'modprobe_path', 'ret2csu']
C = ['NOT-EARNED', 'UNVERIFIABLE', 'VERIFIED', 'user-invocable', 'assembly_cost',
     'grader_critique', 'orthogonality', 'superseded_proxy']
# details.md 真实锚点（Volatility 3 无 profile 概念，profile 是 v2 的臆造词，已剔除）
DET = ['volatility3', 'symbol tables', 'Volatility 3 Framework', 'windows.pslist']

reports = []
# A 已下沉正文：整条 SKILL / 整条 details / SKILL+details 合并 / 混入 logs 路由
reports.append(run('A1 已下沉 SKILL(read_file)', mf_skill, A, 'read_file'))
reports.append(run('A2 已下沉 SKILL(logs路由)', mf_skill, A, 'logs'))
reports.append(run('A3 已下沉 details(read_file)', mf_details, DET, 'read_file'))
reports.append(run('A4 SKILL+details 合并', mf_skill + '\n\n' + mf_details, A, 'read_file'))
# B 未下沉散文大正文
reports.append(run('B1 ctf-pwn 散文(read_file)', pwn, B, 'read_file'))
reports.append(run('B2 ctf-pwn 散文(logs路由)', pwn, B, 'logs'))
reports.append(run('B3 ctf-pwn 散文(bash路由)', pwn, B, 'bash'))
# C 结构化 JSON
reports.append(run('C1 eval JSON(read_file)', evj, C, 'read_file'))
reports.append(run('C2 eval JSON(logs路由)', evj, C, 'logs'))

# 附加对照（#4 修正 D3）：把关键锚点抽成结构化清单 vs 埋进长散文（v7.10 内容类型竞争）。
# D3 必须让锚点真的出现在散文句子里，否则是"锚点不在输入"的无效场景=weak assertion。
checklist = 'KEY ANCHORS (verbatim):\n' + '\n'.join('- ' + a for a in A)
prose = ('In memory forensics practice one captures RAM, then surveys processes and '
         'looks for injected code, checks network connections, dumps suspicious '
         'executables, scans with signatures, and validates findings. ' * 8)
# 把每个锚点嵌进散文句子（长叙述中分散出现，验证"标识符埋进散文"是否可恢复）
embedded = prose + '\n\n' + '\n'.join(
    f'During step {i+1} the analyst confirms the artifact {a} before continuing the narrative of the investigation, '
    f'noting that {a} must be recorded verbatim in the final report for reproducibility of the whole workflow. '
    for i, a in enumerate(A))
assert all(a in embedded for a in A), 'D3 输入必须真的含全部锚点'
assert all(a in checklist for a in A), 'D1 输入必须真的含全部锚点'
reports.append(run('D1 锚点=结构化清单', checklist, A, 'read_file'))
reports.append(run('D2 散文+结构化清单', prose + '\n' + checklist, A, 'read_file'))
reports.append(run('D3 锚点埋进长散文(无清单)', embedded, A, 'read_file'))
reports.append(run('D4 长散文(logs路由)', embedded, A, 'logs'))

json.dump({'reports': reports,
           'summary': {
               'A_saved_pct': [r['saved_pct'] for r in reports if r['tag'].startswith('A')],
               'B_saved_pct': [r['saved_pct'] for r in reports if r['tag'].startswith('B')],
               'C_saved_pct': [r['saved_pct'] for r in reports if r['tag'].startswith('C')],
               'total_scenarios': len(reports),
               'all_anchors_alive': all(r['alive'] == r['total'] for r in reports),
           }}, open('/workspace/r14_headroom_compare.json', 'w'), ensure_ascii=False, indent=1)
print('\n=== SUMMARY ===')
print('A(已下沉正文) saved%:', [r['saved_pct'] for r in reports if r['tag'].startswith('A')])
print('B(散文大正文) saved%:', [r['saved_pct'] for r in reports if r['tag'].startswith('B')])
print('C(结构化JSON) saved%:', [r['saved_pct'] for r in reports if r['tag'].startswith('C')])
print('D(清单vs散文) 锚点存活:', [(r['tag'], f"{r['alive']}/{r['total']}") for r in reports if r['tag'].startswith('D')])
print('全场景锚点全存活:', all(r['alive'] == r['total'] for r in reports))
