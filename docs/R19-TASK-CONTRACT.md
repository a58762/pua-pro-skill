# R19 任务合约（搜索技能升级专题）

## Deliverable
1. GitHub 六语区检索：找能升级自制 `deep-search-nexus` 搜索技能的仓库/技能（排除前 11 轮已知）
2. 逆向分析：用 reverse-engineering 方法论对 `nexus.py`(2117 行) 做源码级静态分析，找真 bug / 可升级点
3. 升级 deep-search-nexus（确定性优先，改前备份，测试三连）
4. 维基各国社区解法（延续 R18b，本轮补 GitHub 上的具体社区源）
5. 全程 WB 零算力：GitHub Data API / 网关判定 / 本地源码分析

## 禁止动作
- 不碰内置 WebSearch / 内置子 agent / 内置模型
- 不改用户既有配置除非备份且可回滚
- 不半写：每处编辑断言唯一命中，失败即中止
- 不因工具名相似误判（harness 同名异义教训）

## 预算
- GitHub 检索 ≤30 查询；网关判定 top ≤50；逆向分析聚焦 nexus.py 核心函数
- 单通道重试 ≤2；测试迭代 ≤5 轮

## 完成判据
- [ ] 检索：候选落盘，已知去重可核
- [ ] 逆向：≥1 个源码级发现，附 path:line 证据
- [ ] 升级：备份 + 测试三连绿 + 91 模式不变（若动 PUA）
- [ ] 维基社区：≥1 个可核的一手源/方法
- [ ] persistence：SESSION-STATE / evolution / 交付报告

## 验收测试
- py_compile 全过
- nexus.py self-test / probe 实跑
- 升级前后行为对照（同查询同通道结果不回退）
