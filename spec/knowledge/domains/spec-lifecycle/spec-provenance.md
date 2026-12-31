# SPEC 行为元组溯源

<!-- knowledge: capability=spec-provenance rev=1
     sources=spec/changes/add-spec-provenance-block -->

每条 SPEC 记录自描述「谁、在什么条件下产出并验证」：STATE 条目、验证报告、告警条目携带同一来源的行为元组快照，供质量波动归因（把波动归到 harness / prompt 变更而非模型）与回归复现检索。

## 规则

- 五键行为元组：`provenance = {harness_commit, agents_sha, config_sha256, model, provider}`，键序即契约（`PROVENANCE_FIELDS` 单源），消费侧禁止单侧私加键。
- 取值来源：
  - `harness_commit`：框架根 `git rev-parse HEAD`；
  - `agents_sha`：`agents/*.md` 按文件名排序后逐个 `git hash-object` 再聚合 sha256；不含 `.fenix/agents/` 项目附加段（预留键 `project_agents_sha`，缺省 null）；
  - `config_sha256`：项目 `.fenix/config.yaml` 落盘内容 sha256；
  - `model` / `provider`：该 run 实际使用的模型与 provider 名，来源为 run 收尾结构化记录（与 cost 观测同源）；注册时为 null。
- 哈希稳定性：`agents_sha` 与 `config_sha256` 在对应输入不变时稳定、变更时必变；无关源码编辑不影响两键。
- 写入与刷新时机：SPEC 注册（`add_spec`）时写入全块；实现 / 验证 run 收尾（runner 成功与失败终态路径）用该 run 实际值刷新 `model` / `provider`，最后一次为准。刷新车道集合为 implementer / fast-track / tester / verifier / planner-judge；planner-plan 不在验收口径内、不刷新。
- 刷新历史：`_provenance_history`（`{provider, model, at}` 快照列表）内嵌于 provenance 子块持久化，保留最近 5 条。
- 内部键不外露：`_provenance_history` 等下划线键只存在于 STATE 持久层；消费面 `normalize_provenance` 按五键白名单取键，历史不随 API 响应与界面下发。
- 读侧容错单源 `normalize_provenance`：存量条目无 provenance / 非 dict / 半残 dict / 损坏 JSON 串一律归全 null 五键；紧凑 JSON 串形态（STATE.md 往返、归档清单副本等读路径）在消费点单源解析。
- 展示口径：API 与 SPEC 详情页一律 null → 「—」，禁止 0 伪装；详情页五键只读展示。
- 同源快照：report.json summary 与 admin_alerts.json 条目携带的都是 STATE 条目的同源快照，同一条 SPEC 的报告与告警 `harness_commit` 与 STATE 一致。落库与注入的载体侧细则见 [verification-report](../verify-pipeline/verification-report.md) 与 [alert-lifecycle](../admin-ops/alert-lifecycle.md)，STATE 落盘形态见 [spec-lifecycle-state-model](spec-lifecycle-state-model.md)。
- fail-open 纯观测量：溯源观测绝不阻断注册与 run 收尾。计算任一输入不可得该键写 null（`.fenix/config.yaml` 文件缺失是合法稳态、静默 null，其余真读不动才 WARNING；git 不可得 WARNING 后 null）；注册路径的 git 子进程与文件哈希在状态机锁外执行（锁内禁 I/O 与子进程），整体异常以全 null 子块继续注册。

## 代码锚点

- 主实现（单源）：`core/spec_provenance.py`（`PROVENANCE_FIELDS` / `compute_provenance` / `refresh_from_run` / `refresh_spec_entry` / `normalize_provenance`）
- STATE 落盘与注册写入：`core/state_machine.py`（`SERIALIZED_FIELDS` 白名单、`add_spec` 锁外计算）
- run 收尾刷新调用：`core/agent_runner/runner.py`（成功与失败终态路径）
- report.json summary 注入：`core/verify_report.py`（`_persist_summary_provenance`）
- 告警条目快照：`core/admin_store.py`（`_attach_provenance` 落库兜底）、`core/alert_lifecycle.py`（`attach_trigger` 可选 `specs` 形参）
- API 与界面：`core/dashboard/data/summary.py`（`_spec_provenance_view`）、`core/dashboard/static/src/pages/projects/detail.tsx`
- 守卫测试：`tests/test_spec_provenance.py`

## 溯源

- 2026-12-31 add-spec-provenance-block（spec/changes/add-spec-provenance-block/）：新增本页——五键行为元组契约与取值来源、注册写入与 run 收尾刷新（最后一次为准、历史 5 条）、哈希稳定性、读侧容错单源、fail-open 纯观测与「—」展示口径
