## ADDED Requirements

### Requirement: 周期回归失败落信号

`_run_regression_checkpoint` SHALL 在周期全量回归 `result.status == "failed"` 时，经既有 `AdminStore.append({kind: SIGNAL})` 落一条 `regression_scheduled_failed` 信号：`severity=critical`、`spec=None`（SPEC_LESS 形态）、`description` 含失败数 / 总用例数与 run_id、`evidence` 以「`项目名=<name>; `」前缀开头（spec-less 信号摄取解析还原 spec 的唯一入口，形态沿 `code_review_coverage_gap` 落账 evidence），随后含 run_id、`last-run.json` 路径、前 5 例失败 nodeid 与摘要（每例摘要截断 200 字，多余给计数）、`repo_fingerprint`（快照有则带）。`status_hash` MUST 以「项目 + signal_type + run_id」构成，同 run 至多一条；同项目同类型**未处置**信号已存在时 MUST NOT 重复写（去重口径沿 `code_review_coverage_gap` 同款）。推荐动作文案 MUST 指向项目页「测试回归」分面查看失败明细，并指出可用「一键自动修复」入口。信号 MUST 登记进 `STORED_SIGNAL_TYPES` 与 `SPEC_LESS_STORED_SIGNAL_TYPES`（spec=None 形态不登记即被摄取循环静默丢弃）、`SIGNAL_SEVERITY`（critical）与推荐动作词表；AdminStore 拒写只留痕，MUST NOT 影响周期回归终态与 `last-run.json` 落盘。

#### Scenario: 周期回归失败当夜落 critical 信号

- **WHEN** 00:15 周期回归 13,016 例中 13 例失败
- **THEN** 告警台账新增一条 `regression_scheduled_failed`（critical），evidence 含 13/13016、run_id 与前 5 例 nodeid
- **AND** 运维页告警徽标 +1

#### Scenario: 同 run 不重复、同类型未处置去重

- **WHEN** 同一 run 收尾路径重复进入落信号分支，或当日已有同类型未处置信号
- **THEN** 台账不新增第二条

#### Scenario: 修复链回归失败不走本信号

- **WHEN** code-fix 批收尾回归失败
- **THEN** 沿既有 `code_fix_regression_failed` 通道，MUST NOT 落 `regression_scheduled_failed`

#### Scenario: 告警拒写不影响回归

- **WHEN** AdminStore 写入抛异常
- **THEN** 留一条 WARNING，周期回归完成日志与 `last-run.json` 照常

### Requirement: 转绿自动关闭

周期回归 `passed` 收尾时，SHALL 把在册的该项目 `signal_type == regression_scheduled_failed` 且未处置信号置 handled（`mark_signal_handled`），并留一条 info 级处置留痕「周期回归转绿自动关闭」。关闭失败只留痕。

#### Scenario: 次日转绿关闭前夜信号

- **WHEN** 12-23 00:15 落了 `regression_scheduled_failed`，12-24 00:17 周期回归 passed
- **THEN** 该信号 `handled=true`，运维页不再显示为待处置

#### Scenario: 连续失败保持单条

- **WHEN** 连续两夜周期回归均失败
- **THEN** 第一夜信号保持未处置；第二夜因同类型未处置去重不新增，evidence 不改写（沿首夜 run）

### Requirement: 快照 trigger 标注

`.fenix/regression/last-run.json` SHALL 新增 `trigger` 字段，取值 `scheduled` | `manual` | `code_fix`（含定向子集重试）；`run_regression` 透传调用方传入的 trigger，缺省 `manual`（既有手动文件信号路径），周期检查点传 `scheduled`，修复链传 `code_fix`。字段缺失时读侧按 `manual` 解读（存量零迁移）。项目页「测试回归」分面 MUST 在快照头部按 trigger 显示来源标签（周期 / 手动 / 修复链），缺省不显示。

#### Scenario: 三种来源各自落 trigger

- **WHEN** 周期检查点、项目页手动触发、修复链批收尾各跑一次回归
- **THEN** 三份 `last-run.json` 的 `trigger` 分别为 `scheduled` / `manual` / `code_fix`

#### Scenario: 分面显示来源

- **WHEN** 最近一次快照 `trigger=scheduled`
- **THEN** 分面头部显示「周期回归」来源标签
