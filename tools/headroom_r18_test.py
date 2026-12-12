#!/usr/bin/env python3.11
"""R18: 用新版 headroom-pua v2.0 判据对"奎师那年/湿婆年"任务的真实语料做压缩实测。
WB 零算力:纯本地 venv(HEADROOM_OFFLINE=1)。报 token 绝对值(PUA #9)+锚点存活。
验证 v2.0 判据:predict.py 的路由预测 vs 引擎真实行为是否一致。"""
import os, json, subprocess, sys

HDR = '/root/.local/share/headroom-venv/lib/python3.11/site-packages'
os.environ.setdefault('TIKTOKEN_CACHE_DIR', '/tmp/tiktoken_cache')
os.environ.setdefault('HEADROOM_OFFLINE', '1')

SRC = r'''
import os, json, sys
sys.path.insert(0, __HDR__)
from headroom import compress
from headroom.transforms.content_detector import detect_content_type

def build(content, tool):
    return [{'role':'user','content':'audit and keep every identifier'},
            {'role':'assistant','content':None,'tool_calls':[{'id':'c0','type':'function',
             'function':{'name':tool,'arguments':'{}'}}]},
            {'role':'tool','tool_call_id':'c0','content':content}]

def run(tag, content, anchors, tool, mode=None):
    kw={'model':'gpt-4o'}
    if mode: kw['mode']=mode
    r=compress(build(content,tool),**kw)
    out=str(r.messages)
    det=detect_content_type(content)
    rec={'tag':tag,'tool':tool,'mode':mode or 'default','chars':len(content),
         'detected':det.content_type.value,'conf':round(det.confidence,2),
         'before':r.tokens_before,'after':r.tokens_after,'saved':r.tokens_saved,
         'saved_pct':round(100*r.tokens_saved/r.tokens_before,1) if r.tokens_before else 0,
         'alive':sum(a in out for a in anchors),'total':len(anchors),
         'lossless':getattr(r,'lossless',None),
         'reverted':(lambda v: v if isinstance(v,int) else len(v or []))(getattr(r,'reverted_messages',None))}
    core=[a.split(',')[-1] for a in anchors]
    assert all(x in content for x in core),'anchor not in input: '+tag
    print(f"[{tag:38s}] tool={tool:9s} mode={rec['mode']:7s} type={rec['detected']:16s} conf={rec['conf']:.2f} "
          f"tok {r.tokens_before:5d}->{r.tokens_after:5d} saved={rec['saved_pct']:5.1f}% "
          f"anchors {rec['alive']}/{rec['total']} lossless={rec['lossless']} reverted={rec['reverted']}",flush=True)
    return rec

d=json.load(open('/workspace/r18_multilang_results.json'))
# 场景1: nexus 裸URL检索结果(本轮真实语料,logs工具)
urls='\n'.join(l for q in d['queries'][:6] for l in q['lines'][:6])
U=['en.wikipedia.org/wiki/2026','adishakti.org','timeanddate.com']
# 场景2: 同批URL但带path:line式检索结果格式(search特征)
search='\n'.join(f"results.md:{i+1}: {l}" for i,l in enumerate(urls.splitlines()[:120]))
S=['results.md:1:','en.wikipedia.org','adishakti.org']
# 场景3: 60年名 markdown 表格(本轮一手源提取)
from bs4 import BeautifulSoup
import re
s=BeautifulSoup(open('/tmp/sam.html',encoding='utf-8',errors='replace').read(),'html.parser')
t=s.get_text(' ',strip=True); i=t.find('1. Prabhava'); j=t.find('Reply')
names=re.findall(r'(\d+)\.\s*([A-Za-z][A-Za-z ]*?)\s*[–-]\s*[\u0C80-\u0CFF]',t[i:j])
md='| 位 | 年名 |\n|---|---|\n'+'\n'.join(f'| {a} | {b.strip()} |' for a,b in names)
M=['40,Parabhava','30,Durmukhi','31,Hevilambi']  # 压缩后md表转CSV:锚点用纯值+逗号,不用|分隔符(R17 port-8077同类)
# 场景4: Exact锚点清单单独成消息(v2.0建议)
exact='KEY ANCHORS:\n- 60 Samvatsara names contain NO Krishna and NO Shiva\n- 2016-2017 Durmukhi(30), 2017-2018 Hevilambi(31)\n- 2026-2027 Parabhava(40)\n- sources: meerasubbarao.wordpress.com + mypanchang.com'
E=['Parabhava(40)','NO Krishna and NO Shiva','mypanchang.com']
# 场景5: 锚点与日志混一条(v2.0禁止)
mixed=exact+'\n'+urls
X=['Parabhava(40)','mypanchang.com']

recs=[]
for tag,content,anchors,tool,mode in [
    ('1_urls_default',urls,U,'logs',None),
    ('1_urls_agent',urls,U,'logs','agent'),
    ('2_search_default',search,S,'logs',None),
    ('2_search_agent',search,S,'logs','agent'),
    ('3_mdtable_default',md,M,'logs',None),
    ('3_mdtable_agent',md,M,'logs','agent'),
    ('4_exact_default',exact,E,'logs',None),
    ('5_mixed_default',mixed,X,'logs',None),
    ('5_mixed_agent',mixed,X,'logs','agent'),
]:
    recs.append(run(tag,content,anchors,tool,mode))
json.dump(recs,open('/workspace/r18_headroom_result.json','w'),ensure_ascii=False,indent=1)
print('DONE',len(recs))
'''
body = SRC.replace('__HDR__', "'" + HDR + "'")
open('/tmp/r18_h.py', 'w', encoding='utf-8').write(body)
r = subprocess.run([sys.executable, '/tmp/r18_h.py'], capture_output=True, text=True, timeout=300)
print(r.stdout[-4000:])
if r.returncode != 0:
    print('STDERR', r.stderr[-2000:])
