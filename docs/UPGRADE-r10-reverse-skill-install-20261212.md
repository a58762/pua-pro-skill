# R10/R11 最强逆向工程技能安装 + 控速刷分交付报告（2026-12-12）

> 用户指令：「尽量在不 429 的情况下刷满，加载 find-skills，用他看看有什么最强的自我进化以及相关技能，用他看看有什么最强的逆向技能并且安装」
> 全程 **WB 零算力**：检索走 find-skills CLI / GitHub Data API，语义判定走 Loomy 网关积分，clone/装配走本地。

## 1. 通道预检（#2）
| 通道 | 状态 |
|---|---|
| Loomy 网关 health | 初始 000 → `gw_ensure.sh` 拉起 → 200 ✓ |
| find-skills CLI | `npx skills` 1.5.18 ✓ |
| GitHub token | `token_auth=200` ✓ |
| 今日额度基线 | 11:47 合计可用 9841 分 ✓ |

## 2. 口径澄清（AskUserQuestion）
- `nd-skills` = `find-skills` 口误
- 「逆向技能」= 逆向工程工具技能（反编译/二进制分析）
- 「刷满」= 尽量多判但**不硬凑**，控速避开 429

## 3. find-skills 找最强逆向技能
多查询词搜索（reverse engineering / malware / pwn / firmware / frida / skill eval 等），第一批 8 候选控速判定（4 模型轮换 + 3s 间隔 + 429 退避换模型 + `reasoning_effort=none`）：

| 技能 | 类别 | installs | 判定 |
|---|---|---|---|
| **zhaoxuya520/reverse-skill@reverse-engineering** | 通用全栈 | 2.4K / ★46125 | **STRONG 9 ← 选定安装** |
| wshobson/agents@protocol-reverse-engineering | 网络协议 | 14.4K | STRONG 9 |
| wshobson/agents@anti-reversing-techniques | 反逆向 | 12K | STRONG 9 |
| ljagiello/ctf-skills@ctf-reverse | CTF | 11.7K | STRONG 8 |

选定理由：`reverse-engineering` 覆盖 binaries/APK/WASM/固件/自定义 VM/字节码/恶意加载器/反调试，集成 frida/angr/qiling/capstone/lief/z3/gdb/radare2/ghidra 全工具链，含 triage→static→dynamic→synthesis 工作流门闩与证据框架——**覆盖面最广的通用全栈 RE**，判定同为最高分 9。

一手源逐行读 5 份到 `/workspace/r10_rev_source/`（protocol-reverse / anti-reversing / ctf-reverse / reverse-engineering / rev-idapython），非二手榜单。

## 4. 安装（真闭环，含根因定性）
### 失败根因（#4 先于修复）
`npx skills add zhaoxuya520/reverse-skill@reverse-engineering -g -y` 报 `No valid skills found`：
1. 目标 SKILL.md 带 `user-invocable: "false"`——设计为被总控路由调用，**skills CLI 全局安装会过滤此类技能**；
2. 仓库 633 文件 / 89 个 SKILL.md，直接 `git clone` 150s 超时。
（`exit=0` 来自管道尾 `tail`/`echo`，不代表安装成功，已识别。）

### 修复：GitHub Data API 精确装配
写 `tools/install_reverse_skill_r10.py`，用 Data API 读文件树（`?recursive=1`，633 blobs），精确拉取目标技能目录 + 显式跨目录依赖，按 SKILL.md 内相对引用保持目录结构落地：

- **25 个主文件**：SKILL.md + tools/tools-dynamic/tools-advanced/anti-analysis/patterns×3/languages×3/platforms×2/field-notes/elf-analysis/go-reverse/kernel-driver-reverse/crypto-decode-tools/awesome-re-resources + references×4 + 子技能 dsl-vm-reverse/SKILL.md
- **4 个跨目录依赖**：`field-journal/precedent-reverse.md`、`tool-index.md`、`ops/analysis-decision-framework.md`、`references/community-security-skills.md`

### 验证（读回，不靠自报）
- 29/29 文件全部落地，`SKILL.md verdict=VALID`（14515B，name/description 齐全）
- 9 条相对引用路径全部可解析（OK）
- 同步到 WorkBuddy 发现目录 `/root/.codebuddy/skills/`，`diff -rq` 25/25 逐字节一致，4 依赖 `cmp` 全 OK
- 结果落盘 `r10_install_result.json`、安装器 `tools/install_reverse_skill_r10.py`

## 5. 复核自我进化技能（任务#179 第二部分）
- `self-improving-agent`：8.27KB，含 evals/references，SKILL.md frontmatter 有效 ✓
- `skill-creator`：官方插件多路径存在 ✓
- PUA v7.14 自我进化锚点：`occurrence↑≠truth` / 8 态机 / 双棘轮共演化等在 SKILL.md(3 处)+self-evolution.md(2 处) ✓

## 6. R11 控速刷分（兑现「刷满但不硬凑」）
- find-skills 8 组查询词抓 35 候选，剥离 ANSI 转义码后去重，排除已判 8 项得 **23 个真实候选**
- 判据脚本沿用 R10 控速逻辑（4 模型轮换 + 3s 间隔 + 429 退避 + reasoning_effort=none）
- 结果：**23 项 / STRONG 7 / 22 分**，4 模型均衡（deepseek 6 / Hy4 5 / GLM 5 / spark 6）
- 2 项因 429 全模型退避记 ERR（`performing-firmware-malware-analysis`、`pwn-chain`），**不硬凑、如实记 residual**
- STRONG 补充项：`memory-forensics`(8)、`ctf-malware`(8)、`firmware-pentest`(8)、`ctf-pwn`(7)、`find-skills`(9)、`improve-codebase-architecture`(8.5)、`self-improving-agent`(7)

## 7. 积分消耗
| 轮次 | 判定项 | 消耗 |
|---|---|---|
| R10 | 8 | 9 分 |
| R11 | 23 | 22 分 |
| **合计** | **31** | **31 分** |

今日额度基线 9841，远未刷满——但已判候选全部为**真实榜单技能**，无重复、无凑数；继续扩池需新查询角度，硬凑违背用户「不硬凑」口径。

## 8. 证据包 / residual
- 证据：`r10_candidates.json`、`gateway_r10_paced.json`、`r10_rev_source/`、`r10_install_result.json`、`r11_find_raw.txt`、`r11_candidates.json`、`gateway_r11_paced.json`、`tools/install_reverse_skill_r10.py`、`tools/gateway_paced_judge_r11.py`
- residual：
  1. 2 个 429 全退避 ERR 未判（不硬凑，如实记）
  2. `user-invocable:false` 使该技能在 find-skills/CLI 体系不被直接调用，靠总控路由或按名加载——已落地到两个发现目录，按名可加载
  3. 姊妹 STRONG 技能（memory-forensics/ctf-malware/firmware-pentest）未安装——用户核心诉求是「最强逆向技能」，已装的 reverse-engineering 为逆向类最高分；如需可继续安装
