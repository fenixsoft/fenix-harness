# 验证报告：add-spec-provenance-block

> ⚠️ 本报告由框架于 2026-12-31T09:41:11Z 自动合成（裁决 Agent 未写报告，已由框架合成），内容为结构化验证产物（report.json / .fenix-run-result.json）的忠实渲染。
> 报告时效标记（判定本报告是否属上一轮）：合成源轮次指纹：report.json@2026-12-31T09:41:04.309669+00:00+run-result@mtime1798710069479983374

## 结论：✅ 通过（verified）

**状态：verified — 10/10 场景通过，0 失败，0 错误（全部场景通过）**

全绿快道: 10/10 场景通过、0 失败 0 警告——无分类对象，跳过 judge 机械 verified

| 指标 | 数量 |
| --- | --- |
| 通过 | 10 |
| 失败 | 0 |
| 错误 | 0 |
| 产品 Bug | 0 |
| 本链增量 Token（输入） | 7.00M |
| 本链增量 Token（输出） | 0.07M |


## 场景结果

| 场景 | 描述 | 状态 | 失败断言 | 分类 |
| --- | --- | --- | --- | --- |
| prov-unit-tests | 溯源单元测试套件全过：注册写入、run 收尾刷新、无关编辑哈希不变、prompt 变更哈希变、报告与告警快照一致、API 契约（tasks 6.1 交付物 tests/test_spec_provenance.py） | pass | 0/2 | - |
| prov-hash-stability | compute_provenance 哈希稳定性：五键齐全、注册口径 model/provider 为 null、无关编辑（core/ 临时文件）不改 agents_sha/config_sha256、agents/*.md 新增必改 agents_sha、夹具 config.yaml 变更必改 config_sha256（出处 spec/changes/add-spec-provenance-block/tasks.md 1.1 与 specs/spec.md 哈希稳定性 Requirement） | pass | 0/2 | - |
| prov-state-register | 注册即写入：对夹具项目 scheduling-showcase 注册新 SPEC c-prov-probe 后，STATE.md 条目含 provenance 子块且五键齐全（哈希键非 null、model/provider 为 null）（出处 spec/changes/add-spec-provenance-block/specs/spec.md 注册即写入 Scenario、tasks.md 2.1） | pass | 0/2 | - |
| prov-state-legacy-null | 读侧容错：夹具基线的存量条目（无 provenance 块，如 c-sched-set）解析后 provenance 视为全 null，不报错不断链（出处 tasks.md 2.2、design.md D2 注册时为 null 口径） | pass | 0/2 | - |
| prov-docs-synced | 文档与知识页同步：docs/help 中英 10-artifacts/18-api-reference 四份与三份知识页（spec-lifecycle-state-model、verification-report、alert-lifecycle）均含 provenance 登记（tasks 5.1-5.3） | pass | 0/2 | - |
| prov-api-spec-field | 接口字段：GET /api/specs/c-sched-set?project=scheduling-showcase 返回 200 且含 provenance 对象五键，存量条目读侧容错 model/provider 为 null（出处 core/dashboard/routes/spec_routes.py:221） | pass | 0/2 | - |
| prov-web-detail-legacy-null | 页面口径：存量 SPEC（全 null）详情页溯源五键行全部显示「—」（D4 禁止 0 伪装）。实现契约（2026-12-31 judge 按实测 DOM 与源码修正，原 data-testid=spec-provenance-block/provenance-<key> 系臆测、实现与 SPEC 均无此约定）：溯源五键渲染在项目信息卡 Descriptions（className=spec-detail-desc）的 Descriptions.Item 中，label 为 i18n 文案（zh：Harness 提交/Agents 哈希/配置哈希/Provider/模型；en：Harness commit/Agents hash/Config hash/Provider/Model），值在相邻 span.ant-descriptions-item-content，null 渲染为 —。路由出处 core/dashboard/static/config/routes.ts:48（/projects/:name/:spec）、渲染出处 core/dashboard/static/src/pages/projects/detail.tsx:2211（Descriptions 挂类）、2247-2266（五键 Item）、2152（renderProvHash null→—） | pass | 0/12 | - |
| prov-state-refresh | run 收尾刷新：refresh_from_run 用 run 实际值刷新 model/provider、把刷新前的值压入 _provenance_history（长度 +1），哈希键保持不变（出处 spec/changes/add-spec-provenance-block/specs/spec.md run 收尾刷新 Scenario、tasks.md 1.2、design.md D3） | pass | 0/2 | - |
| prov-api-registered-spec | 注册与刷新链路 API 透出：GET /api/specs/c-prov-probe?project=scheduling-showcase 返回 provenance 五键齐全，harness_commit 为 40 位十六进制、agents_sha/config_sha256 为字符串，且刷新值（model=m1、provider=p1，见 prov-state-refresh）经 API 透出（出处 core/dashboard/routes/spec_routes.py:221） | pass | 0/4 | - |
| prov-web-detail-registered | 注册 SPEC 详情页溯源五键行可见且刷新值透出：新注册 SPEC（经 prov-state-refresh 刷新 model=m1）详情页渲染溯源五键行，model 行显示「m1」。断言契约同 prov-web-detail-legacy-null（spec-detail-desc 内 i18n label + 相邻 content span，无 data-testid；2026-12-31 judge 按实测 DOM 修正原臆测 testid）。路由出处 core/dashboard/static/config/routes.ts:48、渲染出处 core/dashboard/static/src/pages/projects/detail.tsx:2211/2247-2266 | pass | 0/5 | - |

## 本轮场景集变更

当前稳定场景集共 10 个（第 1 轮）。

- 首轮写入 10 个场景

