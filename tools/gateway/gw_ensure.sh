#!/bin/bash
# 网关探活自愈(幂等): 健康则 no-op, 不健康才拉起 + 有界等待确认。
# 设计依据(2026-12-09 多语区实证): nohup 在 SSH/沙箱会话结束不可靠
# ("nohup Lies to You Over SSH"), 外部 watchdog 自身也会被沙箱回收,
# 故自愈下沉到调用方(#64 控制面)——谁要用网关谁先探活。
# R21 修复(2026-12-12):
#   根因=旧版 curl -m 2 误判慢响应 + 无端口占用预检 -> 旧进程仍 LISTEN 时
#   nohup 第二实例 -> 18x "Address already in use" + 服务端 BrokenPipeError。
#   修法: ①端口 LISTEN 预检(占用则不拉第二实例) ②健康超时 2s->8s
#         ③probe 三态诊断(ok/degraded/down) ④决策下沉 gw_lib.sh 纯函数(#64)。
# 幂等键: 端口 17890 占用 或 /health status=ok -> 不重复拉起(非时间戳)。
GW_URL="${LOOMY_BASE:-${LOOMY_BASE_URL:-${LOOMY_GATEWAY_URL:-http://127.0.0.1:17890}}}"
REPO=/root/.loomy-quota-bridge/loomy2api
LOG=/root/.loomy-quota-bridge/gw_ensure.log
LIB=/root/.loomy-quota-bridge/gw_lib.sh
PORT=17890
[ -f "$LIB" ] && . "$LIB" || { echo "网关决策库缺失: $LIB" >> "$LOG"; exit 2; }
# 兼容: HEALTH_TIMEOUT_SEC 来自 gw_lib.sh, 缺省兜底 8
HT="${HEALTH_TIMEOUT_SEC:-8}"

# 端口是否被本机进程占用(LISTEN)。优先 ss, 退化 /dev/tcp, 再退化 lsof。
port_listening() {
  if command -v ss >/dev/null 2>&1; then
    ss -ltn 2>/dev/null | grep -qE "[:.]${PORT}[[:space:]]" && return 0
  fi
  if command -v lsof >/dev/null 2>&1; then
    lsof -nP -iTCP:"${PORT}" -sTCP:LISTEN >/dev/null 2>&1 && return 0
  fi
  (echo >/dev/tcp/127.0.0.1/"${PORT}") >/dev/null 2>&1 && return 0
  return 1
}

# 健康三态: ok(有账号正常) / degraded(无账号/降级,仍存活) / down(无响应)
# stdout: ok|degraded|down
health_state() {
  local body code
  body=$(curl -sS -m "$HT" "${GW_URL}/health" 2>/dev/null); code=$?
  [ $code -ne 0 ] && { echo "down"; return; }
  echo "$body" | grep -q '"status"[[:space:]]*:[[:space:]]*"ok"' && { echo "ok"; return; }
  echo "$body" | grep -q '"status"[[:space:]]*:[[:space:]]*"degraded"' && { echo "degraded"; return; }
  echo "down"
}

ST=$(health_state)
case "$ST" in
  ok|degraded) exit 0 ;;  # 幂等: 存活(含降级), 零副作用, 绝不拉起
esac

# 到这里 ST=down。用纯函数决策: 端口占用 -> 不拉; 端口空闲+真down -> 拉。
PL=0; port_listening && PL=1
DEC=$(should_restart "$PL" 0 0)
if [ "$DEC" != "yes" ]; then
  echo "[$(date '+%F %T')] 网关/health=down 但端口${PORT}已占用(疑似旧进程慢响应), 按幂等不重复拉起" >> "$LOG"
  exit 0
fi

cd "$REPO" || exit 1
echo "[$(date '+%F %T')] 网关不健康且端口空闲, 自愈拉起" >> "$LOG"
nohup python3.11 -m loomy2api -c config.json serve >> "$LOG" 2>&1 &
# 有界等待(#66): 最多 8s, 每 0.25s 探一次
for i in $(seq 1 32); do
  ST=$(health_state)
  [ "$ST" = "ok" ] || [ "$ST" = "degraded" ] && break
  sleep 0.25
done
ST=$(health_state)
if [ "$ST" = "ok" ] || [ "$ST" = "degraded" ]; then
  echo "[$(date '+%F %T')] 自愈成功, /health=$ST" >> "$LOG"
  exit 0
else
  echo "[$(date '+%F %T')] [告警] 自愈失败, 查 $LOG" >> "$LOG"
  exit 1
fi
