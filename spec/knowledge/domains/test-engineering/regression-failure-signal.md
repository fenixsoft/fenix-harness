<!-- knowledge: capability=regression-failure-signal rev=1 sources=spec/changes/add-regression-failure-signal -->

# 周期回归失败信号

周期全量回归失败（`result.status == "failed"`）的告警信号落账、去重、转绿自动关闭与快照来源标注规则；信号只告警不自动修复，修复入口沿用项目页「测试回归」分面既有「一键自动修复」。

## 现行规则

- 落信号条件与形态：`_run_regression_checkpoint` 的 worker 在 `result.status == "failed"` 时经 `AdminStore.append({kind: SIGNAL})` 落 `regression_scheduled_failed` 信号——`severity="critical"`、`spec=None`（SPEC_LESS 形态）、`description` 含「周期全量回归失败：N/M 例失败（run <run_id>）」（N = failed + errors，与 status 判定面对齐）；`evidence` 以「`项目名=<name>; `」前缀开头（spec-less 信号摄取解析还原项目的唯一入口，形态对齐 `code_review_coverage_gap` 落账 evidence），随后含 run_id、`last-run.json` 路径、failed/total 计数、前 5 例失败条目（`classname::name: 摘要`，摘要每例 200 字截断；超出给「…共 K 例」，K = N，不随快照 failures 明细自身截断失真）与 `repo_fingerprint`（内存快照无则读 `last-run.json` 落盘快照，读取失败留空）。
- status_hash：取 sha1(「项目 + signal_type + run_id」)，与 `api_round_stall_escalated` 的 run_id 进 hash 位形态同款；同 run 收尾路径重复进入落信号分支不产生第二条。
- 去重口径：同项目同类型**未处置**信号已存在时不写（对齐 `code_review_coverage_gap` 落账分支 `_review_signal_inflight`：kind=SIGNAL、同 signal_type、非 handled 非 escalated、`evidence_project` 全等匹配项目）；去重只拦未处置信号，已处置（人工闭环）后新失败落新条。连续多夜失败保持单条，evidence 沿首夜 run 不改写（分面始终显示最新快照补足时效）。
- 转绿自动关闭：worker 在 `result.status == "passed"` 时读在册信号（`signal_type == regression_scheduled_failed` 且 handled 非 True 且项目按 evidence_project 匹配），逐条 `store.mark_signal_handled(id, action_taken="周期回归转绿自动关闭（run <run_id>）")`，并留一条 info 级处置留痕；关闭失败只 WARNING 留痕。设计取向：回归转绿是确定性「问题已消失」证据，比 24h/72h aging 更准（D2）；`mark_signal_handled` 幂等，把人工正在处置的信号关掉无副作用。无在册信号时不产留痕（每夜全绿零噪声）。
- 词表登记四处（缺一即落空）：`STORED_SIGNAL_TYPES`（摄取循环按通用面升级并自动唤起 Administrator，属既有升级面行为，与「不自动修复」非目标不冲突）、`SPEC_LESS_STORED_SIGNAL_TYPES`（不登记则 spec 保持 None 被摄取循环静默丢弃、Administrator 不唤起——历史 8 例同款落空模式，含 `verify_uniform_failure` 事故）、`SIGNAL_SEVERITY`（critical）、`SIGNAL_RECOMMENDATION`（查看项目页「测试回归」分面失败明细；可用「一键自动修复」入口转修复链；连续失败需人工核对主树最近直接提交）。AdminStore 拒写（下限保护返回 None / 异常）只 WARNING 留痕，不影响周期回归终态与 `last-run.json` 落盘。
- 快照 trigger 标注：`run_and_write_regression` 增可选参 `trigger`（`scheduled` | `manual` | `code_fix`），与 `run_scope` 同款在 `write_result` 前单点 stamp 进快照顶层，覆盖全部状态路径；`None` 不写键（存量形状不变，读侧按 `manual` 解读）。runner 门面 `run_regression` 把调用方 `reason` 映射后传入：`manual` / `scheduled` 原样、`code-fix` → `code_fix`（定向子集重试轮 reason 同为 `code-fix`，同归 `code_fix`）、未知回落 `manual`。分面头部按 trigger 显示来源标签（周期回归 / 手动触发 / 修复链回归），缺字段不显示。
- 与 `code_fix_regression_failed` 的分工（D1）：修复链批收尾回归失败沿既有 `code_fix_regression_failed` 通道（携带分支 / tip / 条目清单并触发定向重试），MUST NOT 落本信号；两者处置路径不同，复用会让告警文案与推荐动作失真。

## 代码锚点

- `core/admin_monitor.py`：`REGRESSION_SCHEDULED_FAILED_SIGNAL` 常量与四表登记；`_emit_regression_failed_signal`（落账 + 去重 + fail-open）；`_close_regression_green_signals`（转绿关闭）；`_run_regression_checkpoint._worker` 失败/passed 分支接线。
- `core/regression.py`：`run_and_write_regression(trigger=...)` 单点 stamp。
- `core/agent_runner/maintenance_runs.py`：`_REGRESSION_TRIGGER_BY_REASON` 映射单源，`run_regression` 调用点透传。
- `core/dashboard/static/src/services/dashboard.ts`：`RegressionResult.trigger` 类型；`RegressionTab.tsx` `triggerSourceLabel` 单源 + `statusTagRow` 来源标签渲染。

## 溯源

- 2026-12-31 add-regression-failure-signal（spec/changes/add-regression-failure-signal） — 新增周期回归失败 critical 信号（落账 / 去重 / 转绿自动关闭 / 词表登记）与快照 trigger 来源标注；背景为 12-22 / 12-23 两次「主树红了没人知道」事故（周期回归失败只写 last-run.json 与一行 INFO 日志，无告警面）
