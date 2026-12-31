## ADDED Requirements

### Requirement: STATE 溯源块
STATE.md 每个 SPEC 条目 SHALL 含 `provenance:` 子块，注册时写入、run 收尾时刷新。

#### Scenario: 注册即写入
- **WHEN** 在 fixture 项目注册一条 SPEC
- **THEN** STATE 条目含 `provenance` 且五键齐全（缺值键为 null）

#### Scenario: run 收尾刷新
- **WHEN** 模拟一次实现 run 收尾，其派发记录 model=m1
- **THEN** 条目 `provenance.model = m1` 且 `_provenance_history` 长度 +1

### Requirement: 哈希稳定性
`agents_sha` 与 `config_sha256` SHALL 在对应输入不变时稳定、变更时必变。

#### Scenario: 无关编辑不变
- **WHEN** 修改 `core/xxx.py` 后重算
- **THEN** `agents_sha` 与 `config_sha256` 均不变

#### Scenario: prompt 变更必变
- **WHEN** 修改任一 `agents/*.md` 后重算
- **THEN** `agents_sha` 改变

### Requirement: 报告与告警携带
`report.json` summary 与 `admin_alerts.json` 条目 SHALL 携带触发时的 `provenance` 快照。

#### Scenario: 快照一致
- **WHEN** 对同一条 SPEC 生成报告与告警
- **THEN** 两处 `provenance.harness_commit` 与 STATE 相同

### Requirement: API 与详情页
`/api/specs/<spec>` SHALL 返回 `provenance`；详情页 SHALL 只读展示，缺失字段显「—」。

#### Scenario: 接口字段
- **WHEN** GET `/api/specs/<spec>?project=<p>`
- **THEN** 响应含 `provenance` 对象

#### Scenario: 页面口径
- **WHEN** 打开该 SPEC 详情页
- **THEN** 描述列表展示五键；值为 null 的键显示「—」
