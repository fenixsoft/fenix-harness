## Context

周期全量回归（`_run_regression_checkpoint`，00:00 起）是当前唯一能发现「主树直接提交后红测试」的机制——12-22 / 12-23 两次都由它首先发现。但失败只写 `last-run.json`（`status: failed`）与一行 INFO 日志；告警面与自动修复入口只给了修复链（`code_fix_regression_failed` + 定向重试）。用户裁定本次只补齐周期回归的告警面，主树直接提交后的 full-suite 门不立项。

## Goals / Non-Goals

**Goals:** 周期回归失败当夜落 critical 信号；同 run / 同类型去重；转绿自动关闭；快照带来源，分面可辨。

**Non-Goals:** 不新增自动修复通道（沿用项目页「一键自动修复」）；不改调度 / 同日防重 / 回归契约；不做主树直接提交门。

## Decisions

### D1 新 signal_type 而非复用 `code_fix_regression_failed`

两者处置路径不同：修复链那条带分支 / tip / 条目清单并触发定向重试；周期回归没有这些上下文，也不触发重试。复用会让告警文案与推荐动作失真。去重口径（同类型未处置不重复）与覆盖缺口信号同款。

### D2 转绿自动关闭放在 passed 收尾，而不是告警 aging

回归转绿是确定性的「问题已消失」证据，比 24h/72h aging 更准；关闭动作沿 `mark_signal_handled` + info 留痕（对齐 `_close_signal_preprobed` 的留痕形态）。

### D3 `trigger` 写进快照而不是另立状态文件

快照已是分面唯一数据源，加一个字段零迁移；存量缺字段按 `manual` 解读。定向子集重试归 `code_fix`。

### D4 severity=critical

主树红意味着后续所有合回都建立在红基线上，12-23 那次红了 9 小时；critical 进 escalation 链，能在运维页徽标与升级面同时出现。

## Risks / Trade-offs

- [连续多夜失败只保留首夜信号，evidence 不更新] → 首夜 run_id 可追溯；分面始终显示最新快照；若需要按夜区分可后续改为每晚一条。
- [偶发抖动（次序依赖 / 超时）触发 critical] → 信号是告警不是自动动作，误报代价是一眼看一眼；定向重试机制只在修复链，不在此处。
- [转绿关闭把人工正在处置的信号关掉] → `mark_signal_handled` 幂等；已处置记录再标记无副作用。

## Migration Plan

合入即生效于下一次周期回归；无配置、无迁移。回滚：回退提交；`trigger` 为可选字段。

## Open Questions

- 是否把 `regression_scheduled_failed` 纳入 admin 自动处置（如自动触发 regression-fix）——本次不做。
