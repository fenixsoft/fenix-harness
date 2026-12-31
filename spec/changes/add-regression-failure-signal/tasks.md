## Deliverables

```yaml
- path: core/admin_monitor.py
  kind: modify
- path: core/regression.py
  kind: modify
- path: core/agent_runner/maintenance_runs.py
  kind: modify
- path: core/dashboard/static/src/pages/projects/components/RegressionTab.tsx
  kind: modify
- path: core/dashboard/static/src/services/dashboard.ts
  kind: modify
- path: core/dashboard/static/src/locales/zh-CN.ts
  kind: modify
- path: core/dashboard/static/src/locales/en-US.ts
  kind: modify
- path: tests/test_regression_failure_signal.py
  kind: new
- path: tests/test_regression_execution.py
  kind: modify
- path: docs/help/guides/08-dashboard.md
  kind: modify
- path: docs/help/en/guides/08-dashboard.md
  kind: modify
- path: spec/knowledge/domains/test-engineering/regression-failure-signal.md
  kind: new
- path: spec/knowledge/domains/test-engineering/_domain.md
  kind: modify
- path: spec/knowledge/domains/test-engineering/test-regression-execution.md
  kind: modify
- path: spec/knowledge/domains/admin-ops/_domain.md
  kind: modify
- path: spec/knowledge/index.md
  kind: modify
```

## 1. 周期回归失败落信号

- [ ] 1.1 `core/admin_monitor.py`：新增 `REGRESSION_SCHEDULED_FAILED_SIGNAL = "regression_scheduled_failed"`；`_run_regression_checkpoint` 的 worker 在 `result.status == "failed"` 时组装并经 `self.store.append({kind: SIGNAL, ...})` 落信号——`severity="critical"`、`spec=None`、`description` 含「周期全量回归失败：N/M 例失败（run <run_id>）」、`evidence` 以「`项目名=<name>; `」前缀开头（spec-less 信号摄取解析还原 spec 的唯一入口，形态对齐 `code_review_coverage_gap` 落账 evidence），随后含 run_id / `last-run.json` 路径 / 失败数与总数 / 前 5 例 nodeid + 摘要（每例 200 字截断，超出给「…共 K 例」）/ `repo_fingerprint`（快照有则带）、`status_hash` 取「项目 + signal_type + run_id」；同项目同类型未处置信号已存在时不写（去重口径对齐 `code_review_coverage_gap` 落账分支）；AdminStore 异常 WARNING 留痕不抛
- [ ] 1.2 `core/admin_monitor.py`：`STORED_SIGNAL_TYPES`（真源 `core/admin_monitor.py:797`）与 `SPEC_LESS_STORED_SIGNAL_TYPES`（`:888`，spec=None 形态必须同步登记——不登记则信号被摄取循环静默丢弃、Administrator 不唤起，词表注释列有 8 例落空先例与 `verify_uniform_failure` 事故）登记 `"regression_scheduled_failed"`（登记后信号按通用面被摄取升级并自动唤起 Administrator 处置，属既有升级面行为，与「不自动修复」非目标不冲突）；`SIGNAL_SEVERITY` 登记 `"regression_scheduled_failed": "critical"`，推荐动作词表登记文案（查看项目页「测试回归」分面失败明细；可用「一键自动修复」入口转修复链；连续失败需人工核对主树最近直接提交）；告警生命周期 / 升级链按既有通用信号面接入，无需特判

## 2. 转绿自动关闭

- [ ] 2.1 `core/admin_monitor.py`：worker 在 `result.status == "passed"` 时读在册信号（`store.read_all()` 过滤 `signal_type == regression_scheduled_failed` 且 `handled` 非 True 且项目匹配），逐条 `store.mark_signal_handled(id)` 并留一条 info 级处置留痕「周期回归转绿自动关闭（run <run_id>）」；关闭失败只留痕

## 3. 快照 trigger 标注

- [ ] 3.1 `core/regression.py`：`run_and_write_regression` 增可选参 `trigger: Optional[str] = None`，经结果 frame 单源（`_result_frame` 或等价单源）写入快照顶层 `trigger`；`None` 时不写该键（存量形状不变）
- [ ] 3.2 `core/agent_runner/maintenance_runs.py`：`run_regression` 把既有 `reason` 形参映射为 trigger 传入——`manual` / `scheduled` 原样、`code-fix` → `code_fix`（定向子集重试同归 `code_fix`）；缺省 `manual`
- [ ] 3.3 `core/dashboard/static/src/services/dashboard.ts` + `pages/projects/components/RegressionTab.tsx` + locales：`RegressionResult` 类型增 `trigger?: 'scheduled' | 'manual' | 'code_fix'`；分面头部按 trigger 显示来源标签（周期回归 / 手动触发 / 修复链回归），缺字段不显示；中英双语键

## 4. 测试

- [ ] 4.1 `tests/test_regression_failure_signal.py`：周期回归 failed → 落一条 critical 信号（字段齐全、前 5 例摘要、截断计数）；同 run 重复进入分支不重复写；同类型未处置去重；修复链回归失败不落本信号（既有 `code_fix_regression_failed` 断言不变）；AdminStore 拒写只 WARNING；passed → 关闭在册信号并留痕；连续两夜失败保持单条；`SIGNAL_SEVERITY` 与推荐动作登记
- [ ] 4.2 `tests/test_regression_execution.py`：`run_and_write_regression(trigger=...)` 写入快照 `trigger`；`None` 不写键；`run_regression(reason="code-fix")` 落 `trigger=code_fix`；周期检查点传 `scheduled`；分面读侧 `read_regression_result` 透传

## 5. 文档与知识页（按 /fenix-docs 开工）

- [ ] 5.1 `spec/knowledge/domains/test-engineering/regression-failure-signal.md`（新建，knowledge 头 `capability=regression-failure-signal rev=1 sources=spec/changes/add-regression-failure-signal`）：落信号条件、去重、转绿关闭、trigger 标注、与 `code_fix_regression_failed` 的分工、推荐动作、代码锚点段；`_domain.md`（test-engineering）能力表登记；`spec/knowledge/index.md` 的 test-engineering 能力数 18 → 19 并更新时间；`test-regression-execution.md` 补 trigger 字段一句；`admin-ops/_domain.md` 简介补「周期回归失败信号」一词
- [ ] 5.2 `docs/help/guides/08-dashboard.md` + `docs/help/en/guides/08-dashboard.md`：「测试回归」分面增来源标签说明与「周期回归失败会在运维页出 critical 告警」一句，中英同批；随后按 /fenix-docs 交付清单再生成 llms.txt 与 manifest.json 并跑 docs-lint
