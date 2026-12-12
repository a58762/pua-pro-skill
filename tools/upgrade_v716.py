#!/usr/bin/env python3.11
"""R17: PUA v7.15 → v7.16-contract 精确编辑脚本（每处断言唯一命中，失败即中止不半写）。
91 模式标题必须逐字不变：只在 #41/#58/#65/#81 行尾追加句子，不改 "**标题**:" 之前的部分。"""
import re, sys, hashlib

P = '/root/.codebuddy/skills/pua-pro-plus/SKILL.md'
s = open(P, encoding='utf-8').read()
orig = s

def sub1(old, new):
    global s
    assert s.count(old) == 1, ('not-unique/missing', old[:60], s.count(old))
    s = s.replace(old, new)

def append_line(prefix, extra):
    """给以 prefix 开头的那一行追加 extra（行尾）。"""
    global s
    lines = s.split('\n')
    idx = [i for i, l in enumerate(lines) if l.startswith(prefix)]
    assert len(idx) == 1, ('line-prefix', prefix[:40], len(idx))
    lines[idx[0]] = lines[idx[0]].rstrip() + extra
    s = '\n'.join(lines)

def insert_after(prefix, newlines):
    global s
    lines = s.split('\n')
    idx = [i for i, l in enumerate(lines) if l.startswith(prefix)]
    assert len(idx) == 1, ('insert-after', prefix[:40], len(idx))
    lines[idx[0] + 1:idx[0] + 1] = newlines
    s = '\n'.join(lines)

# 1) 版本
sub1('version: "v7.15-contract"', 'version: "v7.16-contract"')
sub1('# PUA Pro Plus v7.15-contract — Agent', '# PUA Pro Plus v7.16-contract — Agent')

# 2) 增量行（最新在上）
INC = ('>    v7.16 增量=第10轮 harness 专题(find-skills 19 查询词 83 技能+GitHub 六语区 30 查询 187 新候选排除前9轮666已知;'
       'GLM-5.3 主判 top76)+一手源逐行读落地五块:①技能拆分决策(samber@skill-progressive-disclosure-design 5.2K:'
       '触发≠披露不触发改description非拆文件/默认不拆/三轴变体-查表-深度/罕见但关键不下沉/指针=加载契约且条件编进文件名/'
       '加载率<20%内联 20-80%甜点 >80%提升/架构eval≠输出eval)落skill-engineering§2h;'
       '②上下文金丝雀(context-canary:名字·轮次·自评三字段各探不同失效,连续2次缺失或计数跳变=确认触发,trip五步,'
       '单侧检验缺失=强证据在场=弱证据)+压缩时机表(strategic-compact:阶段边界压实现中不压,压缩前把计划写进文件因为任务工具可能不存在)'
       '+headroom有损/无损两模式(源码compress.py:273-279:mode="agent"强制round-trip证明不了回退;实测日志默认7169→70锚点0/3'
       ' vs 无损7169→7169锚点3/3="又省99%又不丢"不存在)+读保护默认关且只释放DATA+路由矩阵补全(CSV不压修正v7.15说法)'
       '+常驻预算(MCP每工具schema~500 token常驻/agent description不调用也常驻)落context-heatmap§14;'
       '③会话诊断证据纪律(diagnosing-superpowers 59.6K:无path:line无发现/抱怨不是问题陈述/子agent的user是父agent/hook输出不是用户的话/'
       '诊断者不开处方)落causal-debugging§6;④仓内harness六件套(github@harness-engineering:失败记忆docs/failures必带Prevention/'
       'drift checks/采用报告列每条命令)+新奖励黑客形态"改写清单掩盖未完成"→完成清单开工落盘记hash落self-evolution§9;'
       '⑤实测修两个真bug:抓取urllib读>600KB tree抛IncompleteRead被当瞬态重试致单仓卡死数分钟→改curl --compressed;'
       'headroom-pua v1.0判据"CSV会压/C2锚点靠BACK_HEAVY"被实测证伪→v2.0路由矩阵+tools/predict.py自测40/40。'
       '"harness"同名异义:installs最高的trailofbits@harness-writing是模糊测试harness非agent harness。§四91模式标题逐字不变。\n')
lines = s.split('\n')
i = [k for k, l in enumerate(lines) if l.startswith('>    v7.15 增量=')]
assert len(i) == 1
lines.insert(i[0], INC.rstrip('\n'))
s = '\n'.join(lines)

# 3) §二路由表
insert_after('| Skill 工程/评测设计 |', ['| 技能拆分/架构评测 | 触发≠披露;默认不拆;加载率<20%内联/20-80%拆/>80%提升;架构eval问"为对的缘故载对文件" | #41 / skill-engineering.md §2h |'])
insert_after('| 上下文工程/六原则 |', ['| 常驻上下文预算 | MCP每工具schema~500token常驻,agent description不调用也常驻;扩展前先算常驻占比 | context-heatmap.md §14d |'])
insert_after('| 多语种搜索 |', ['| 会话诊断证据纪律 | 无path:line无发现;抱怨不是问题陈述;子agent的user是父agent;诊断者不开处方 | #81 / causal-debugging.md §6 |',
                                  '| 上下文金丝雀 | 名字·轮次·自评逐轮自查;连续2次缺失或计数跳变=触发→落盘重锚重装 | #65 / context-heatmap.md §14a |'])
insert_after('| 验收证据包/隐式反馈 |', ['| 压缩时机 | 阶段边界压(调研→计划/计划落盘后/失败路线后),实现中不压;压缩前计划写进文件 | context-heatmap.md §14b |'])
insert_after('| 压缩决策/差异归因 |', ['| 仓内harness治理 | 失败记忆必带Prevention检查;drift checks查文档命令/CI引用失效;清单原始hash比对防改写掩盖 | #58 / self-evolution.md §9 |'])

# 4) §四 行尾追加（标题不动）
append_line('41. **Skill 渐进披露三层**:', '**拆分决策与架构评测(v7.16)**:触发只由 description 定,拆文件治不了不触发;默认不拆,拆分只在>~400行且有自然分支/eval实证浪费/大内容窄条件;罕见但关键的内容**不下沉** references(可选加载=可能被跳过);指针=整个加载契约,加载条件编进文件名;**加载率<20%内联或删、20-80%是拆分甜点、>80%提升回正文**;确定性的事用 scripts/ 不用 refs 散文;**架构 eval**(是否为对的缘故加载了对的文件)与输出 eval 分开跑。→ skill-engineering.md §2h')
append_line('58. **奖励黑客=攻击面**:', '**"改写清单掩盖未完成"(v7.16)**:比谎报完成更隐蔽——任务/功能清单本身被改,逐项核对也会通过;对策=完成清单开工即落盘并记 hash,收尾比对原始版本,清单 hash 变了先解释再谈完成;Scope 一次一个功能。→ self-evolution.md §9')
append_line('65. **静默失败与漂移基线**:', '**对话内廉价探针=上下文金丝雀(v7.16)**:每条回复首行 `<名字>·t<轮次>·ctx ok/aging/thin`,三字段各探一种失效(常驻指令掉出/连续性断裂/在重构而非记得);**连续两次缺失或计数跳变=确认触发**→停止信任漂移状态→状态落盘→复述任务重锚→建议重开会话→重装并标 gen;单侧检验:缺失=强证据,在场=弱证据。→ context-heatmap.md §14a')
append_line('81. **四层诊断阶梯**:', '**诊断声明也要证据(v7.16)**:每条发现引到 `path:line`,数字只来自 transcript 或本次跑的命令;"太慢/太贵"是抱怨不是问题陈述,成形前不分析;hook 输出/system reminder/工具结果不是用户的话,子 agent transcript 里的 user 是父 agent;诊断者不开处方(防确认偏差)。→ causal-debugging.md §6')

# 5) §六 上下文纪律
insert_after('- **断点恢复双模式**:', ['- **压缩时机与压缩前落盘(v7.16)**:在阶段边界压(调研→计划、计划写进文件后、调试结束、失败路线放弃后),**实现进行中不压**;压缩留下指令文件/磁盘文件/git 状态,丢中间推理/读过的文件内容/工具历史/口头偏好;**任务列表工具可能不存在**,"todo 还在"不是不落盘的理由。headroom 类压缩先选模式:要零丢失用 `densify()`/`mode="agent"`(证明不了 round-trip 就回退,基本不省),要省 token 就分层——Exact 标识符单独成消息、绝不与日志/检索结果同条。→ context-heatmap.md §14'])

# 6) §九 新条
insert_after('- **压缩决策以"内容类型+工具名+锚点策略"定,不以长度定(v7.15,R14 源码级)**:', ['- **技能拆分默认否,拆分要有可观察的加载条件(v7.16,R17 一手源+本仓结构对照)**:单文件胜过拆分;触发问题改 description 不拆文件;只有三种轴有效(变体分支/流程 vs 查表数据/80% 常路径 vs 边缘),且加载条件必须能从用户输入观察到;**罕见但关键的内容留在常驻正文**(references 可被跳过);加载率 <20% 内联或删、>80% 提升回正文;发布前除输出 eval 外跑**架构 eval**(死引用/误路由/这次拆分到底省没省)。本仓对照:91 模式=常驻,行号与实验数据下沉 refs,判据用脚本。→ skill-engineering.md §2h'])

# 7) §十 完成标准
sub1('- 排障类:≥2 语区搜索 + 根因定性书面化;改动类:测试三连全绿 + 一致性校验',
     '- 排障类:≥2 语区搜索 + 根因定性书面化 + 每条归因带 `path:line` 或命令输出;改动类:测试三连全绿 + 一致性校验 + 完成清单 hash 未变(变了先解释)\n- 压缩/长会话类:压缩发生在阶段边界而非实现中;压前 Exact 标识符已单独成消息;压后报 token 绝对值与锚点存活数;金丝雀未触发或已按 trip 协议处理')

open(P, 'w', encoding='utf-8').write(s)
print('OK bytes %d -> %d, lines %d -> %d' % (len(orig.encode()), len(s.encode()), orig.count('\n') + 1, s.count('\n') + 1))
