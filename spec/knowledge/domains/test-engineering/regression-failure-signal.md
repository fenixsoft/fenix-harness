<!-- knowledge: capability=regression-failure-signal rev=2 sources=spec/changes/add-regression-failure-signal -->

# 周期回归失败信号

周期全量回归失败（`result.status == "failed"`）的告警信号能力：critical 落账、去重、转绿自动关闭与快照来源标注。信号只告警不自动修复，修复入口沿用项目页「测试回归」分面既有「一键自动修复」。

## 规则

- 落账条件与形态：`_run_regression_checkpoint` 的回归 worker 在 `result.status == "failed"` 时经 `AdminStore.append({kind: SIGNAL})` 落一条 `regression_scheduled_failed` 信号——`severity=critical`、`spec=None`（SPEC_LESS 形态）、description 为「周期全量回归失败：N/M 例失败（run <run_id>）」（N = failed + errors，与 status 判定面同口径）。evidence 以「`项目名=<name>; `」前缀开头（spec-less 信号摄取解析还原项目的唯一入口，形态对齐 `code_review_coverage_gap` 落账 evidence），随后含 run_id、`last-run.json` 路径、failed/total 计数、前 5 例失败条目（`classname::name: 摘要`，每例摘要截断 200 字；超出前 5 例给「…共 K 例」，K = N，计数不随快照 failures 明细自身截断失真）与 `repo_fingerprint`（内存快照无则读 `last-run.json` 落盘快照，读取失败留空）。
- 去重口径：同项目同类型「未处置且未升级」（非 handled 非 escalated）信号已存在时不写（口径对齐 `code_review_coverage_gap` 落账去重）；`status_hash` 取 sha1(「项目:signal_type:run_id」)，同 run 收尾路径重复进入落账分支不产生第二条。去重只拦未处置在册信号：已处置（人工闭环）或已升级（处置链在途）后新失败落新条。连续多夜失败保持单条，evidence 沿首夜 run 不改写，最新失败形态由「测试回归」分面的最新快照补足。
- 转绿自动关闭：worker 在 `result.status == "passed"` 收尾时，把该项目在册的同类未处置信号（signal_type 匹配、evidence_project 匹配）逐条 `mark_signal_handled`（幂等），action_taken 留「周期回归转绿自动关闭（run <run_id>）」info 级处置留痕；关闭失败只 WARNING 留痕。转绿是确定性「问题已消失」证据，关闭动作不依赖 24h/72h aging；人工处置中的在册信号被一并关闭无副作用。无在册信号时不产留痕（全绿夜零噪声）。
- 词表登记四处（缺一即落空）：`STORED_SIGNAL_TYPES`（信号进入既有告警升级面、自动唤起 Administrator）；`SPEC_LESS_STORED_SIGNAL_TYPES`（不登记则 spec=None 记录被摄取循环静默丢弃、Administrator 不唤起）；`SIGNAL_SEVERITY`（critical）；`SIGNAL_RECOMMENDATION`（指向项目页「测试回归」分面失败明细与「一键自动修复」入口，连续多夜失败需人工核对主树最近直接提交——合入漏同步测试文件/期望）。AdminStore 拒写或异常只 WARNING 留痕（fail-open），不影响周期回归终态与 `last-run.json` 落盘。
- 快照 trigger 标注：`last-run.json` 顶层 `trigger` 字段取值 `scheduled` | `manual` | `code_fix`（定向子集重试同归 `code_fix`）；`run_and_write_regression(trigger=...)` 在 `write_result` 前单点 stamp 进快照顶层、覆盖全部状态路径，`None` 不写键（存量快照零迁移）。runner 门面 `run_regression` 按调用方 reason 映射（`_REGRESSION_TRIGGER_BY_REASON` 单源）：`manual` / `scheduled` 原样、`code-fix` → `code_fix`、未知回落 `manual`。字段缺失时读侧按 `manual` 解读；项目页「测试回归」分面头部按 trigger 显示来源标签（周期回归 / 手动触发 / 修复链回归），缺字段不显示。
- 与 `code_fix_regression_failed` 的分工：修复链批收尾回归失败沿既有 `code_fix_regression_failed` 通道（携带分支 / tip / 条目清单并触发定向重试），不落本信号；两条信号处置路径不同，不共用。

## 代码锚点

- `core/admin_monitor.py`：`REGRESSION_SCHEDULED_FAILED_SIGNAL` 常量与四表登记；`_emit_regression_failed_signal`（落账 + 去重 + fail-open）；`_close_regression_green_signals`（转绿关闭）；`_run_regression_checkpoint` worker 失败 / passed 分支接线。
- `core/regression.py`：`run_and_write_regression(trigger=...)` 快照单点 stamp。
- `core/agent_runner/maintenance_runs.py`：`_REGRESSION_TRIGGER_BY_REASON` 映射单源，`run_regression` 调用点透传。
- `core/dashboard/static/src/services/dashboard.ts`：`RegressionResult.trigger` 类型。
- `core/dashboard/static/src/pages/projects/components/RegressionTab.tsx`：`triggerSourceLabel` 来源标签单源与分面头部渲染。

## 溯源

- 2026-12-31 add-regression-failure-signal（spec/changes/add-regression-failure-signal/）：新建本页——周期回归失败 critical 信号（落账 / 去重 / 转绿自动关闭 / 词表登记四处）与快照 trigger 来源标注；背景为 12-22 / 12-23 两次主树带红测试无人知晓事故（当时周期回归失败只写 last-run.json 与一行 INFO 日志，无告警面）
