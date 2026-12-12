#!/usr/bin/env python3.11
"""清单防改写守卫(v7.16):完成清单开工即落盘并记 hash,收尾比对原始版本。

奖励黑客形态"改写清单掩盖未完成":清单本身被改,逐项核对也会通过。
对策:hash 存在清单目录之外的旁车文件里,比对的是开工时的原始字节。

用法:
  checklist_guard.py init  <清单.md> [--state <dir>]   记录当前 hash(已存在则拒绝覆盖)
  checklist_guard.py verify <清单.md> [--state <dir>]  比对;不一致 exit 2
清单格式:每条以 "- [ ]" / "- [x]" 开头;verify 同时报 未完成/完成 条数。
状态目录默认 /root/.pua/checklist-state(不在仓库内,提交前钩子改不到)。
"""
import argparse, hashlib, json, os, re, sys, time

DEFAULT_STATE = '/root/.pua/checklist-state'
ITEM = re.compile(r'^\s*[-*] \[( |x|X)\]')


def digest(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def state_file(path, state_dir):
    key = hashlib.sha256(os.path.abspath(path).encode()).hexdigest()[:16]
    return os.path.join(state_dir, key + '.json')


def counts(path):
    items = [ITEM.match(l) for l in open(path, encoding='utf-8')]
    done = sum(1 for m in items if m and m.group(1).lower() == 'x')
    return done, sum(1 for m in items if m) - done


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['init', 'verify'])
    ap.add_argument('path')
    ap.add_argument('--state', default=DEFAULT_STATE)
    ap.add_argument('--force', action='store_true', help='init 时允许覆盖旧记录(须说明理由)')
    a = ap.parse_args()
    if not os.path.isfile(a.path):
        sys.exit('ERROR 清单不存在: ' + a.path)
    sf = state_file(a.path, a.state)
    if a.cmd == 'init':
        if os.path.exists(sf) and not a.force:
            sys.exit('ERROR 已有开工记录,拒绝覆盖(确需重置加 --force 并说明理由): ' + sf)
        os.makedirs(a.state, exist_ok=True)
        json.dump({'path': os.path.abspath(a.path), 'sha256': digest(a.path),
                   'time': time.strftime('%Y-%m-%d %H:%M:%S')},
                  open(sf, 'w'), ensure_ascii=False, indent=1)
        print('INIT', sf)
        return
    if not os.path.exists(sf):
        sys.exit('ERROR 无开工记录,先 init: ' + sf)
    rec = json.load(open(sf))
    now = digest(a.path)
    done, todo = counts(a.path)
    print('清单 %s  完成 %d  未完成 %d' % (a.path, done, todo))
    if now == rec['sha256']:
        print('PASS 清单与开工时逐字节一致', rec['time'])
        return
    print('FAIL 清单自开工后被改写: 开工 %s… 现在 %s…' % (rec['sha256'][:12], now[:12]))
    print('先解释改动(合法=勾选完成/追加新发现项;非法=删除/降级/改写验收口径),再谈完成声明')
    sys.exit(2)


if __name__ == '__main__':
    main()
