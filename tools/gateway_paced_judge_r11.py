#!/usr/bin/env python3
"""第10轮控速语义判定——目标:尽量多判但不硬凑,避开429。
策略(#4根因:429是瞬态抖动+账号池续期,密集探测加剧):
- 4模型轮换池(deepseek-v4.1-flash/Hy4-Flash/GLM-5.3-Flash/spark-x2.6),不死锁单一provider
- 每次调用间隔 3s,429 时退避 6s 并换下一模型
- reasoning_effort='none' 防 thinking 吃光 max_tokens
- content 空也视为 transient(账号池抖动),换模型重试
- 内容寻址幂等不影响(纯判定无写操作)
零 WB 算力,花网关按次额度。
"""
import json, urllib.request, urllib.error, time

GK = open('/root/.loomy-quota-bridge/gateway_key.txt').read().strip()
URL = 'http://127.0.0.1:17890/v1/chat/completions'
H = {'Authorization': 'Bearer ' + GK, 'Content-Type': 'application/json'}
MODELS = ['deepseek-v4.1-flash-1017', 'Hy4-Flash', 'GLM-5.3-Flash', 'spark-x2.6']
GAP = 3.0  # 每次调用基础间隔秒
MAX_PER_ITEM = 4  # 每项最多尝试次数(模型轮换)

SYSTEM = '''你是技能选型审稿人。判定候选技能是否在其类别里"最强"(覆盖面/可操作性/工具链深度/维护活跃度)。
只输出严格 JSON: {"verdict":"STRONG|WEAK","score":0-10,"reason":"一句话","best_for":"一句话适用场景"}
判据:STRONG=该类别里能力最强且可操作(installs/stars/一手源码/更新活跃综合);WEAK=范围窄/过时/纯营销/依赖缺失。'''

def call(item, model, max_tokens=1000):
    prompt = SYSTEM + '\n\n技能: ' + item['full_name'] + '\n类别: ' + item.get('cat','') + \
             '\ninstalls: ' + str(item.get('installs',0)) + '\n描述: ' + item.get('description','')[:400]
    body = {'model': model, 'messages': [{'role': 'user', 'content': prompt}],
            'max_tokens': max_tokens, 'temperature': 0, 'reasoning_effort': 'none'}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers=H)
    r = urllib.request.urlopen(req, timeout=45)
    d = json.load(r)
    return d['choices'][0]['message'].get('content') or '', d.get('usage', {}).get('points_consumed', 1)

def parse(txt):
    if not txt: return None
    import re
    m = re.search(r'\{[\s\S]*\}', txt)
    if not m: return None
    try:
        d = json.loads(m.group())
        if d.get('verdict') in ('STRONG','WEAK'): return d
    except Exception: pass
    # salvage verdict
    vm = re.search(r'"verdict"\s*:\s*"(STRONG|WEAK)"', txt)
    if vm: return {'verdict': vm.group(1), 'reason': 'salvaged'}
    return None

def main():
    items = json.load(open('/workspace/r11_candidates.json'))['items']
    results, pts, model_use = [], 0, {}
    mi = 0
    for i, it in enumerate(items):
        ok = False
        for attempt in range(MAX_PER_ITEM):
            model = MODELS[mi % len(MODELS)]
            mi += 1
            try:
                txt, p = call(it, model)
                pts += p
                model_use[model] = model_use.get(model, 0) + 1
                parsed = parse(txt)
                if parsed:
                    results.append({'full_name': it['full_name'], 'cat': it.get('cat'),
                                    'installs': it.get('installs'), 'model': model, **parsed})
                    ok = True
                    break
                else:
                    print(f'  [{i+1}/{len(items)}] {it["full_name"][:35]:35s} {model} PARSE_FAIL(empty/bad)', flush=True)
            except urllib.error.HTTPError as e:
                if e.code in (429, 503):
                    print(f'  [{i+1}/{len(items)}] {it["full_name"][:35]:35s} {model} HTTP429→换模型', flush=True)
                    time.sleep(6)
                    continue
                print(f'  [{i+1}/{len(items)}] {it["full_name"][:35]:35s} {model} HTTP{e.code}', flush=True)
            except Exception as e:
                print(f'  [{i+1}/{len(items)}] {it["full_name"][:35]:35s} {model} {type(e).__name__}', flush=True)
                time.sleep(4)
            time.sleep(GAP)
        if not ok:
            results.append({'full_name': it['full_name'], 'cat': it.get('cat'),
                            'installs': it.get('installs'), 'verdict': 'ERR'})
        v = results[-1].get('verdict', '?')
        if ok:
            print(f'  [{i+1}/{len(items)}] {it["full_name"][:35]:35s} {v} score={results[-1].get("score")} [{model}]', flush=True)
        time.sleep(GAP)
    strong = [r for r in results if r.get('verdict') == 'STRONG']
    json.dump({'total': len(results), 'strong_count': len(strong), 'points': pts,
               'model_use': model_use, 'results': results},
              open('/workspace/gateway_r11_paced.json', 'w'), ensure_ascii=False, indent=1)
    print(f'\n=== DONE total={len(results)} STRONG={len(strong)} points={pts} model_use={model_use} ===')

if __name__ == '__main__':
    main()
