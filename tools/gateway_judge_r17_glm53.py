#!/usr/bin/env python3
"""R17（第10轮）语义增量判定——用户指定 GLM-5.3 主判，降级链 qwen3.8-flash / spark-x2 / Kimi-k2.6。
主题=harness（投递面/技能加载/上下文压缩/评测装配）。零 WB 算力，花网关按次额度。
沿用 r7 的 max_tokens 自适应+salvage+content 空鲁棒，沿用 r11 的控速（GAP 2s，429 退避换模型）。
r7 SALVAGE/parse 直接复用（importlib），不派生复制——避免 v7.14 记录的"派生脚本继承旧 bug"。
"""
import json, urllib.request, urllib.error, time, sys, importlib.util

spec = importlib.util.spec_from_file_location('r7', '/workspace/tools/gateway_judge_r7_glm53.py')
r7 = importlib.util.module_from_spec(spec); spec.loader.exec_module(r7)
parse = r7.parse

GK = open('/root/.loomy-quota-bridge/gateway_key.txt').read().strip()
URL = 'http://127.0.0.1:17890/v1/chat/completions'
H = {'Authorization': 'Bearer ' + GK, 'Content-Type': 'application/json'}
MODELS = ['GLM-5.3-Flash', 'qwen3.8-flash', 'spark-x', 'Kimi-k2.6']
GAP = 2.0
MAX_PER_ITEM = 4
MAX = int(sys.argv[1]) if len(sys.argv) > 1 else 76

SYSTEM = '''你是 PUA（自研 Agent 可靠性工程协议 v7.15）升级审稿人。PUA 已有：完成门/三值判定/有界重试/反射门/断点恢复/回放/source-binding/上下文压缩敏感度分层与 headroom 源码因果链/投递面 harness-check(7 harness 体积上限矩阵)/渐进披露三层/技能安装三态/自进化8态机/proof-carrying completion/元验证三件套/常驻护栏/控制面四边界/背压七态/可逆性预分类。
判定候选是否含 PUA 尚未吸收的【可操作纪律或方法论】（不是泛泛的"agent 很好"，也不是纯产品介绍）。
只输出严格 JSON: {"verdict":"YES|NO","increments":["具体增量1","具体增量2"],"reason":"一句话"}
判据：YES=有 PUA 未有且能提炼成纪律的具体机制（给出一手可核对的名称/数字/步骤）；NO=重复已有/纯工具无方法论/营销噪音。宁缺毋滥。'''

def call(item, model, max_tokens):
    prompt = (SYSTEM + '\n\n候选: ' + item['full_name'] + '\n热度: ' + str(item.get('stars', 0)) +
              '\n描述: ' + item.get('description', '')[:280])
    body = {'model': model, 'messages': [{'role': 'user', 'content': prompt}],
            'max_tokens': max_tokens, 'temperature': 0, 'reasoning_effort': 'none'}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers=H)
    r = urllib.request.urlopen(req, timeout=70)
    d = json.load(r)
    return d['choices'][0]['message'].get('content') or '', d.get('usage', {}).get('points_consumed', 1)

def main():
    items = json.load(open('/workspace/r17_candidates.json'))['items'][:MAX]
    results, pts, model_use = [], 0, {}
    mi = 0
    for i, it in enumerate(items):
        ok = False
        for attempt in range(MAX_PER_ITEM):
            model = MODELS[mi % len(MODELS)] if attempt else MODELS[0]
            mi += 1
            try:
                txt, p = call(it, model, 1200 if attempt == 0 else 2000)
                pts += p
                model_use[model] = model_use.get(model, 0) + 1
                parsed = parse(txt)
                if parsed and parsed.get('verdict') in ('YES', 'NO'):
                    results.append({'full_name': it['full_name'], 'stars': it.get('stars'), 'source': it['source'],
                                    'model': model, **parsed})
                    ok = True
                    break
            except urllib.error.HTTPError as e:
                if e.code in (429, 503):
                    time.sleep(6)
                    continue
            except Exception:
                time.sleep(4)
            time.sleep(GAP)
        if not ok:
            results.append({'full_name': it['full_name'], 'stars': it.get('stars'), 'source': it['source'], 'verdict': 'ERR'})
        r = results[-1]
        print('[%02d/%d] %-46s %-5s %s' % (i + 1, len(items), it['full_name'][:46], r.get('verdict'),
              (r.get('reason') or '')[:60]), flush=True)
        time.sleep(GAP)
    yes = [r for r in results if r.get('verdict') == 'YES']
    json.dump({'model_default': MODELS[0], 'total': len(results), 'yes_count': len(yes), 'points': pts,
               'model_use': model_use, 'results': results},
              open('/workspace/gateway_r17_glm53.json', 'w'), ensure_ascii=False, indent=1)
    print('=== DONE total=%d YES=%d points=%d model_use=%s ===' % (len(results), len(yes), pts, model_use))

if __name__ == '__main__':
    main()
