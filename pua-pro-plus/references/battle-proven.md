# 实战案例库(battle-proven)

> wb-checkin 项目 34 章实战教训 → 协议条目映射。每个案例 = 协议的判例法来源。
> 项目:WorkBuddy「Buddy 加油站」签到全自动(a58762/wb-checkin,GH Actions 6 班)。

## 案例索引(按协议分组)

### 多通道降级(内化模式 #1/#2)

| 事件 | 通道降级链 | 教训 |
|---|---|---|
| 2026-11-23 push 被 GnuTLS -110 反复切断 | git push(PAT URL)→ Git Data API 四连(blobs→tree→commit→ref)+ tree SHA 逐字节校验 | 短请求通 ≠ 长传输通;API 通道与 git 通道可达性是两回事 |
| 2026-11-22 沙箱 credential helper 返回空 | helper → PAT 内嵌 URL | 凭据失效属失败类别④,重试无意义 |
| Release 下载 12.9KB/s | 直连 → ghfast.top(825KB/s,64×)→ gh.ddlc.top | 镜像清单持久化 /workspace/tools/ + IMA 云端 |

### 根因定性(内化模式 #4)

| 事件 | 错误定性 → 实测定性 | 教训 |
|---|---|---|
| 星巴克 300 分未领 | 「enterprise_switch 事件丢弃」→ 记者节对照组全落库 + app 会话 end_turn 成功 → **活动已结束写域 410** | 对照组实验推翻单一假设;410 code 12331 是唯一可靠活性判据 |
| 今天没自动领 | 「脚本问题」→ GH 运行历史延迟 5.5-8h + 一班静默丢弃 → **平台 scheduler 积压**(社区实证) | 先取运行历史再定性;平台行为改配置,脚本缺陷改代码,方向相反 |

### 失败分类(内化模式 #8)

| 事件 | 分类 | 处理 |
|---|---|---|
| 活动 410 code 12331 | ⑥永久 | t_campaigns 探测即跳过整活动(原每轮白跑 4 分钟→秒级),归档不再轮询 |
| 测试 mock 缺新函数 | ③无效输入 | 改请求不重试:load_functions 补列表,测试三连过门 |
| 兜底班回写 push 被拒 | ⑤副作用(并发班次 bot 提交竞态) | 回写前 pull --rebase --autostash,固化进 workflow |

### 事件响应(Learn 条目)

| 事件 | 六步执行 | 回归预防 |
|---|---|---|
| GH scheduler 丢班+延迟 | Detect(运行历史)→ Scope(12 次运行对照 cron 槽位)→ Repair(3→6 班+避拥堵分钟+concurrency)→ Learn(last-success-age 监控 + runbook) | ≥8h warning/≥14h error 数据新鲜度检查(8f36a76) |
| 管道 tail 吞退出码误判成功 | Scope(独立文件捕获退出码) | 重试循环退出码单独判定,禁止管道 tail 后直接 break |
| 用户点名「重试有什么用」 | Pause(停 10 轮循环)→ 多语种搜索 + 通道预检 → API bypass | sleep 循环重试列为一级反模式 |

### premature done 防线(内化模式 #11)

| 事件 | 应用 |
|---|---|
| 「今天领了吗」核对 | 脚本 --query 只读实查逐项核对(签到/活跃/桌面任务/活动/猫/盲盒),不凭记忆声称"领全了" |
| 模型切换 hy3 | 实测 TotalDosage 前后不变(1106→1106)+ 202 测试全绿,双证据才交付 |

### 成功声明可回放(内化模式 #9)

| 事件 | 应用 |
|---|---|
| 推送声明完成 | 远端 SHA/tree 比对(2765b78/8f36a76 均 tree 一致校验)后才声明 |
| 探测跳过逻辑 | mock 环境容错处理(返回 None = 进行中),202 项测试防回归 |

## 项目常量(实战速查)

- 主脚本:scripts/workbuddy_daily.py(202 项测试,scripts/tests/)
- 凭据:/tmp/l0ne_cred.txt(手机号:AT:RT);STATE_DIR=/tmp/wb_state
- 推送降级链:/workspace/tools/git_data_api_push.py
- 事件 Runbook:/workspace/tools/wb_incident_runbook.md(六步+错误预算+事件记录)
- 镜像清单:/workspace/GitHub下载镜像站清单_实测可用.md
- 优化记录:/workspace/签到自动化优化记录.md(34 章)
- 模型:全链路 hy3(hub catalog 唯一 x0.00);埋点字段维持原判据口径
- 排程:UTC 0:37/4:37/8:37/12:37/16:23/20:37(6 班,避开拥堵分钟)
- 活动结束判据:portal 写接口 410 code 12331(唯一可靠)

## 反模式档案(完整版在 ~/.pua/evolution.md)

1. sleep 循环重试同一通道 10 轮(用户点名)→ 首败换通道
2. load_functions 未列新函数 → 提取函数同步更新测试加载列表
3. 单一假设定性被对照组推翻 → 定性前做对照实验
4. 管道 tail 掩盖退出码 → 独立文件捕获再判定
5. 升级只固化自身经验(用户点名「还没搜索完全」)→ 方法论必须追平社区头部实践并标注来源
