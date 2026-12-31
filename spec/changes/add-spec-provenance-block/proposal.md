## Why

每条 SPEC 的记录目前不自描述：STATE.md 不知道这条 SPEC 由哪个 harness 提交、哪一版 `agents/*.md`、哪份配置、哪个模型/路由产出并验证；`report.json` 与告警条目也不携带。用户回溯「这次 verified 是谁、在什么条件下给的」无据可查；质量波动无法归因到 harness / prompt 变更而非模型（「别怪模型」）；可复现性说明缺失。文献侧 47 家交付平台无一默认输出行为元组的内容寻址身份（arXiv 2608.23610），146 篇论文 325 实验仅 15 个报告 harness 精确版本（arXiv 2610.35348）。本 SPEC 是产品能力（审计 / 可证成性 / 回归归因 / 可复现），评测侧只是受益者。

设计稿：`/mnt/docker-nvme/root/fenix-sdlc-evolution/docs/research/2026-12-31-auto-research-loop-eval-set-design.md`（本 SPEC 对应其 §13.2 清单）。

## What Changes

- 新增 `core/spec_provenance.py`：计算并快照行为元组 `provenance = {harness_commit, agents_sha, config_sha256, model, provider_routing}`（`agents_sha` 为 `agents/*.md` 内容按稳定排序聚合哈希）。
- `core/state_machine.py`：STATE.md 条目新增 `provenance:` 子块，SPEC 注册时写入，实现 / 验证 run 收尾时用该 run 实际使用的模型与路由刷新。
- `core/verify_report.py`：`report.json` summary 增 `provenance`（与 STATE 同源快照）；`core/admin_store.py` / `core/alert_lifecycle.py`：告警条目携带触发时的 `provenance` 快照。
- `core/dashboard/routes/spec_routes.py` + `projects/detail.tsx`：`/api/specs/<spec>` 响应含 `provenance`；详情页描述列表只读展示，缺失字段显「—」。
- 文档（中英同批，经 `/fenix-docs`）与知识页同步。

## Capabilities

### New Capabilities
- `spec-provenance: SPEC 记录行为元组溯源块

### Modified Capabilities

（无既有能力的 spec 级需求变更。）

## Impact

- core/state_machine.py
- core/verify_report.py
- core/admin_store.py
- core/alert_lifecycle.py
- core/dashboard/routes/spec_routes.py
- core/dashboard/static/src/pages/projects/detail.tsx
- tests/

## Docs Impact

```yaml
impacted_docs:
  - docs/help/reference/10-artifacts.md
  - docs/help/reference/18-api-reference.md
  - docs/help/en/reference/10-artifacts.md
  - docs/help/en/reference/18-api-reference.md
knowledge_pages: []
```
