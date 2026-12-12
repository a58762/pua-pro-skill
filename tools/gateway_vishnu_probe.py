#!/usr/bin/env python3.11
"""R18b:网关算力深挖"毗湿奴年"——生成多语种查询词+概念定性。用户指出上一轮漏掉此说法。WB零算力。"""
import json, urllib.request, time, sys

GK = open('/root/.loomy-quota-bridge/gateway_key.txt').read().strip()
URL = 'http://127.0.0.1:17890/v1/chat/completions'
H = {'Authorization': 'Bearer ' + GK, 'Content-Type': 'application/json'}
MODELS = ['GLM-5.3-Flash', 'qwen3.8-flash', 'spark-x2.6', 'deepseek-v4.1-flash-1017']


def ask(prompt, max_tokens=2600):
    body = {'messages': [{'role': 'user', 'content': prompt}], 'temperature': 0.2, 'max_tokens': max_tokens}
    for a in range(len(MODELS)):
        body['model'] = MODELS[a % len(MODELS)]
        try:
            req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers=H)
            with urllib.request.urlopen(req, timeout=100) as r:
                d = json.load(r)
            txt = (d.get('choices') or [{}])[0].get('message', {}).get('content', '')
            if txt and len(txt) > 60:
                return body['model'], txt
        except Exception as e:
            print('  retry', a, type(e).__name__, str(e)[:70], file=sys.stderr, flush=True)
            time.sleep(3)
    return None, None


P = '''用户明确指出:印度历法/传统里【有"毗湿奴年"的说法】,是我之前漏掉了。请认真核查,不要直接否定用户。

背景:"奎师那"=Krishna,"湿婆"=Shiva,"毗湿奴"=Vishnu。印度历有60年Samvatsara周期,60个年名里我查到有 Vishvavasu(毗湿瓦瓦苏,第39位)、Vishvavasu 2025-2026。用户说"有毗湿奴年的说法"。

请做:
【A 核查"毗湿奴年"的各种可能所指】逐条列出并判断真伪/出处:
1. Vishvavasu Samvatsara(毗湿瓦瓦苏年)是否被中文/英文称作"毗湿奴年"?2025-2026 是不是 Vishvavasu 年?
2. 是否存在"Vishnu Samvat / Vishnu year / 毗湿奴纪元"这种独立纪年法(如喀拉拉 Kollam Era 别名、Vaishnava 历)?
3. "Vaishnava Samvat"或毗湿奴派自己的历法纪年?
4. 其他任何把年份与 Vishnu 绑定的传统说法。
每条给出你确信度(高/中/低)和可核查关键词,不确定的明说不确定,不要编造。

【B 六语区地道查询词】为下面每个语区生成2条真正本地化的检索词(不是直译),用于查证"毗湿奴年/Vishvavasu/Vishnu Samvat":
en, hi(हिन्दी), de, ru, ja, zh
特别注意印度教/吠陀/占星语境的地道用词(如 samvatsara, samvat, panchang, वर्ष, سال)。

【C 2026年到底是哪年】综合看:
- 2025-2026 与 2026-2027 的 Vikram Samvat / Shaka Samvat / Vishvavasu 分别对应什么?
- 如果有人说"今年(2026)是毗湿奴年",最可能指什么?有没有可能是把 Vishvavasu(2025-26)延续称法、或 Kollam/Vishnu 纪元换算、或纯误传?

输出 JSON 键 A/B/C。用中文。'''

m, txt = ask(P)
print('MODEL', m)
print(txt)
json.dump({'model': m, 'text': txt}, open('/workspace/gateway_vishnu_probe.json', 'w'), ensure_ascii=False, indent=1)
