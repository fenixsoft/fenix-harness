# Tasks: add-spec-provenance-block — SPEC 记录行为元组溯源块

## Deliverables

```yaml
- path: core/spec_provenance.py
  kind: new
- path: core/state_machine.py
  kind: modify
- path: core/verify_report.py
  kind: modify
- path: core/admin_store.py
  kind: modify
- path: core/alert_lifecycle.py
  kind: modify
- path: core/dashboard/routes/spec_routes.py
  kind: modify
- path: core/dashboard/static/src/pages/projects/detail.tsx
  kind: modify
- path: tests/test_spec_provenance.py
  kind: new
- path: docs/help/reference/10-artifacts.md
  kind: modify
  note: 经 /fenix-docs：STATE 字段表增 provenance
- path: docs/help/reference/18-api-reference.md
  kind: modify
  note: 经 /fenix-docs：/api/specs 响应字段
- path: docs/help/en/reference/10-artifacts.md
  kind: modify
  note: 英文稿同批
- path: docs/help/en/reference/18-api-reference.md
  kind: modify
  note: 英文稿同批
- path: spec/knowledge/domains/spec-lifecycle/spec-lifecycle-state-model.md
  kind: modify
  note: 登记 provenance 子块规则
- path: spec/knowledge/domains/verify-pipeline/verification-report.md
  kind: modify
  note: 登记 report.json provenance 字段
- path: spec/knowledge/domains/admin-ops/alert-lifecycle.md
  kind: modify
  note: 登记告警条目 provenance 快照
```

## 1. 溯源计算模块

- [ ] 1.1 新建 `core/spec_provenance.py`：`compute_provenance(project_root, run_record=None)` 返回五键字典；`agents_sha` 按文件名排序逐个 `git hash-object` 再聚合 sha256；`harness_commit` 取框架根 HEAD；`config_sha256` 取 `.fenix/config.yaml` 内容哈希；失败写 null 并 WARNING
- [ ] 1.2 提供 `refresh_from_run(provenance, run_record)` 只更新 model / provider 并维护 `_provenance_history`（最近 5 条）

## 2. STATE 接入

- [ ] 2.1 `core/state_machine.py`：扩展 `StateParser.SERIALIZED_FIELDS` 白名单（`provenance` 为普通键，白名单外会被 serialize 静默丢弃）并使固定字段循环复用 `_normalize_state_field_value` 承载嵌套 dict；`add_spec` 写入 `provenance` 子块；实现 / 验证 run 收尾路径调用 `refresh_from_run`
- [ ] 2.2 读侧容错：存量条目无 provenance 视为全 null

## 3. 报告与告警

- [ ] 3.1 `core/verify_report.py`：report.json summary 增 `provenance`（与 STATE 同源）
- [ ] 3.2 `core/admin_store.py` / `core/alert_lifecycle.py`：告警条目写入时携带 `provenance` 快照

## 4. API 与页面

- [ ] 4.1 `core/dashboard/routes/spec_routes.py`：`/api/specs/<spec>` 响应增 `provenance`
- [ ] 4.2 `core/dashboard/static/src/pages/projects/detail.tsx`：描述列表只读展示五键，null 显「—」

## 5. 文档与知识页

- [ ] 5.1 按 `/fenix-docs` 修订 `docs/help/reference/10-artifacts.md` 与 `docs/help/reference/18-api-reference.md`（中文稿）
- [ ] 5.2 按 `/fenix-docs` 同批修订 `docs/help/en/reference/10-artifacts.md` 与 `docs/help/en/reference/18-api-reference.md`（英文稿）
- [ ] 5.3 同步知识页 `spec/knowledge/domains/spec-lifecycle/spec-lifecycle-state-model.md`、`spec/knowledge/domains/verify-pipeline/verification-report.md`、`spec/knowledge/domains/admin-ops/alert-lifecycle.md`（只改规则段，不动溯源段）

## 6. 测试

- [ ] 6.1 `tests/test_spec_provenance.py`：注册写入 / run 收尾刷新 / 无关编辑哈希不变 / prompt 变更哈希变 / 报告与告警快照一致；API 契约测试
