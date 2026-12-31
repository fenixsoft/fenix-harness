## Why

一周复盘（12-22 → 12-31）发现两次「主树红了没人知道」：12-22 两个 fast-track SPEC 合入漏同步 3 个测试文件，主树带 39 个红测试 84 分钟；12-23 改名提交 `ac0f9dcfd` 漏同步测试期望，主树带 13 个红测试 **9 小时**（00:15 周期回归红 → 08:33 人工触发 regression-fix）。两次都是周期回归首先发现，但周期回归失败只写 `.fenix/regression/last-run.json` 与一行 INFO 日志：没有告警、没有自动修复入口；修复链的回归失败有 `code_fix_regression_failed` 信号与定向重试，周期回归没有对等面。本 SPEC 补齐这一面（用户裁定：主树直接提交后的 full-suite 门不立项）。

## What Changes

- **周期回归失败落信号**：`_run_regression_checkpoint` 在 `result.status == "failed"` 时经既有 `AdminStore.append({kind: SIGNAL})` 落 `regression_scheduled_failed` 信号（severity=critical；evidence 含 run_id、失败/总用例数、前 5 例 nodeid + 摘要、`last-run.json` 路径；推荐动作指向项目页「测试回归」分面与「一键自动修复」）。同日去重（同项目同类型已存在未处置信号不重复写）；转绿后自动关闭（次日周期回归 passed 时把在册的该类型信号置 handled）。
- **状态可辨**：`last-run.json` 增 `trigger`（`scheduled` | `manual` | `code_fix`），分面与信号据此区分周期回归与修复链回归。
- **不自动修复**：信号只告警；修复入口沿用项目页既有「回归问题一键自动修复」（regression-auto-fix），本 SPEC 不新增自动通道、不触发 code-fix。

## Capabilities

### New Capabilities

- `regression-failure-signal`: 周期全量回归失败的告警信号（落账、去重、转绿自动关闭、`trigger` 标注、推荐动作）。

### Modified Capabilities

（无）

## Impact

- 代码：`core/admin_monitor.py`（`_run_regression_checkpoint` 失败分支落信号、次日 passed 关闭在册信号；`SIGNAL_SEVERITY` / 推荐动作词表登记）、`core/regression.py`（`last-run.json` 增 `trigger`）、`core/agent_runner/maintenance_runs.py`（`run_regression` 透传 trigger）、告警生命周期读侧无需改（通用信号面）。
- 非目标：不改周期回归调度 / 同日防重 / 回归契约；不新增自动修复通道；不处理主树直接提交门（用户裁定不立项）。
- 预期：12-22 / 12-23 两类事件在失败当夜 00:1x 即出 critical 告警，而不是次日人工发现。

## Docs Impact

```yaml
impacted_docs:
  - docs/help/guides/08-dashboard.md
knowledge_pages:
  - spec/knowledge/index.md
  - spec/knowledge/domains/test-engineering/_domain.md
  - spec/knowledge/domains/test-engineering/test-regression-execution.md
  - spec/knowledge/domains/admin-ops/_domain.md
no_impact: ""
```
