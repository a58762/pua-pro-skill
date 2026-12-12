#!/bin/bash
# Loomy 每日积分巡检(20261208 用户约定): 每日 5000 积分由上游自动发放,
# 无需签到动作; 本脚本核对额度/session 剩余天数/网关存活。
# 注意: 账号走短信登录无密码, session 过期(约14天)无法自动重登, 只能告警。
LOG=/root/.loomy-quota-bridge/checkin.log
REPO=/root/.loomy-quota-bridge/loomy2api
cd "$REPO" || exit 1
echo "[$(date '+%F %T')] === 每日巡检 ===" >> "$LOG"
Q=$(python3.11 -m loomy2api quota 2>&1 | tail -1)
echo "[$(date '+%F %T')] $Q" >> "$LOG"
PTS=$(echo "$Q" | grep -oE '合计可用积分：[0-9]+' | grep -oE '[0-9]+')
DAYS=$(python3.11 -m loomy2api accounts 2>&1 | grep -oE '[0-9]+\.[0-9]' | head -1)
if [ -z "$PTS" ] || [ "$PTS" -lt 1000 ]; then
  echo "[$(date '+%F %T')] [告警] 可用积分仅 $PTS(<1000): 每日额度未到账或耗尽, 需人工查看面板" >> "$LOG"
fi
if [ -n "$DAYS" ] && python3 -c "exit(0 if float('$DAYS')<3 else 1)"; then
  echo "[$(date '+%F %T')] [告警] session 仅剩 ${DAYS} 天, 短信登录无密码无法自动重登——需重新短信验证" >> "$LOG"
fi
# R21: 网关探活复用 gw_ensure.sh 统一决策(端口预检+8s超时+三态), 消除重复启动逻辑(#67 逻辑债)
if ! bash /root/.loomy-quota-bridge/gw_ensure.sh; then
  echo "[$(date '+%F %T')] [告警] 网关自愈失败(端口占用但health持续down, 需人工查进程), 查 gw_ensure.log" >> "$LOG"
fi
echo "[$(date '+%F %T')] 巡检完成: 积分=${PTS:-?} session剩余=${DAYS:-?}天" >> "$LOG"
