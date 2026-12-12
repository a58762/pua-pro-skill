#!/bin/bash
# gw_lib.sh — 网关自愈决策纯函数库 (R21, 2026-12-12)
# 设计: 决策与执行分离(#64 控制面), 纯函数只吃布尔参数, 可被测试 source。
# 根因(#4 定性后修): 旧 gw_ensure.sh 用 curl -m 2 误判慢响应 + 无端口预检 ->
#   旧进程仍 LISTEN 时 nohup 第二实例 -> gw_ensure.log 实证 18x "Address already in use"
#   + 客户端 -m 2 超时断开触发服务端大量 BrokenPipeError。

HEALTH_TIMEOUT_SEC=8

# should_restart <port_listening> <health_ok> <degraded>
#   port_listening: 1=17890 有进程 LISTEN, 0=端口空闲
#   health_ok:      1=/health 返回 status=ok, 0=否则
#   degraded:       1=/health 有响应但 status=degraded(降级存活), 0=否则
# stdout: yes=应拉起新实例, no=不应拉起
# 不变式: 端口被占用时永不拉起第二实例(幂等键=端口占用, 非时间戳)。
should_restart() {
  local port_listening="$1" health_ok="$2" degraded="$3"
  if [ "$health_ok" = "1" ]; then
    echo "no"; return
  fi
  if [ "$port_listening" = "1" ]; then
    echo "no"; return
  fi
  if [ "$degraded" = "1" ]; then
    echo "no"; return
  fi
  echo "yes"
}
