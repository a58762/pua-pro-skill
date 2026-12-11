# PUA Pro Plus —— Agent 可靠性工程协议（v7.2-contract）

自研协议体系：把可靠性住在模型外（Harness），用可复核锚点驱动交付。

## 版本
- 当前：**v7.2-contract**（2026-12-11）
- v7.2 增量：Skill 评测三层自动化（Harness Check / 去重 / 真实 A/B）、无 hooks 降级纪律、RED-GREEN 流水线工程化、独立验证者证伪四件套、Caliper 可执行评测钩子、技能晋升清单、SRE→Agent 映射、Judge 校准概率与 agent 轨迹指标。
- 历史：v7.1（完成门 Iron Law）、v7.0（契约保全/压缩敏感度分层）、v6.0-lean（单一事实源重构）。

## 核心
九个性原理：Harness / 复合失败 / 概率执行 / 社会技术 / 控制面与静默失败 / 可逆性 / 服务化 / 因果诊断 / 可证明安全。
91 条内化模式（默认义务）。完整规范见 `SKILL.md`，展开论证按需加载 `references/`。

## 结构
- `SKILL.md` — 路由索引 + 91 条内化模式（单一事实源）
- `references/` — 39 个细则文件（按需加载，不进常驻上下文）
- `examples/` — 触发校准样例

## 纪律
基线只升不降；每条通道有降级；每个交付带证据包（evidence/omissions/residual risks）。
