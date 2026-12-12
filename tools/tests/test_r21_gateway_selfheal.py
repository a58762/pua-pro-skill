#!/usr/bin/env python3.11
# R21 fail-to-pass 回归测试: 网关自愈幂等性
# 根因: gw_ensure.sh 用 curl -m 2 误判慢响应 + 无端口占用预检 -> 旧进程仍 LISTEN 时重复拉起
#       导致 18 次 "Address already in use" + 大量 BrokenPipeError
# 测试方法(确定性, 不碰真实网关): 把健康探测函数/端口占用检查逻辑抽成纯函数, 注入假响应验证决策。
# 用法: python3.11 test_r21_gateway_selfheal.py
#   RED  = 修复前决策函数不存在或行为错误 -> EXIT 1
#   GREEN= 修复后全部断言通过 -> EXIT 0
import sys
import os

# 修复后脚本会 source 出来的决策函数库; 修复前不存在 -> RED
LIB = "/root/.loomy-quota-bridge/gw_lib.sh"

results = []


def check(name, cond):
    results.append((name, bool(cond)))


# ---- 场景1(核心根因): 端口仍 LISTEN 但 /health 超时/降级 -> 禁止重复拉起 ----
# 期望决策函数 should_restart(port_listening=True, health_ok=False, degraded=False) == False
# ---- 场景2: 端口空闲 + 真失败 -> 应当拉起 ----
# 期望 should_restart(port_listening=False, health_ok=False, degraded=False) == True
# ---- 场景3: 健康 ok -> 绝不拉起 ----
# 期望 should_restart(port_listening=True, health_ok=True, degraded=False) == False
# ---- 场景4: degraded(有账号但降级) 与真失败区分 -> degraded 不拉起 ----
# 期望 should_restart(port_listening=True, health_ok=False, degraded=True) == False
# ---- 场景5: 超时阈值 >= 5s (原 -m 2 太短致误判) ----
# 期望 HEALTH_TIMEOUT_SEC >= 5

if not os.path.exists(LIB):
    print(f"RED: 决策函数库不存在: {LIB}")
    sys.exit(1)

# source 后取Pure函数
script = f"""
set -e
. {LIB}
printf '%s|%s|%s|%s|%s\\n' \\
  "$(should_restart 1 0 0)" \\
  "$(should_restart 0 0 0)" \\
  "$(should_restart 1 1 0)" \\
  "$(should_restart 1 0 1)" \\
  "$HEALTH_TIMEOUT_SEC"
"""
import subprocess
p = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
if p.returncode != 0:
    print("RED: 决策函数库 source/调用失败:", p.stderr.strip())
    sys.exit(1)
vals = p.stdout.strip().split("|")
check("端口占用+不健康 -> 不重复拉起", vals[0] == "no")
check("端口空闲+真失败 -> 拉起", vals[1] == "yes")
check("健康ok -> 不拉起", vals[2] == "no")
check("degraded(进程存活) -> 不拉起", vals[3] == "no")
try:
    check("健康探测超时阈值>=5s", int(vals[4]) >= 5)
except ValueError:
    check("健康探测超时阈值>=5s", False)

for name, ok in results:
    print(("PASS" if ok else "FAIL") + " " + name)
sys.exit(0 if all(ok for _, ok in results) else 1)
