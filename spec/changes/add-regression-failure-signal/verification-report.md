# 验证报告：add-regression-failure-signal

> ⚠️ 本报告由框架于 2026-12-31T04:38:49Z 自动合成（裁决 Agent 未写报告，已由框架合成），内容为结构化验证产物（report.json / .fenix-run-result.json）的忠实渲染。
> 报告时效标记（判定本报告是否属上一轮）：合成源轮次指纹：report.json@2026-12-31T04:38:42.587040+00:00+run-result@mtime1798691927791877076

## 结论：✅ 通过（verified）

**状态：verified — 17/17 场景通过，0 失败，0 错误（全部场景通过）**

全绿快道: 17/17 场景通过、0 失败 0 警告——无分类对象，跳过 judge 机械 verified

| 指标 | 数量 |
| --- | --- |
| 通过 | 17 |
| 失败 | 0 |
| 错误 | 0 |
| 产品 Bug | 0 |
| 本链增量 Token（输入） | 11.59M |
| 本链增量 Token（输出） | 0.15M |


## 场景结果

| 场景 | 描述 | 状态 | 失败断言 | 分类 |
| --- | --- | --- | --- | --- |
| cli-signal-failed-fullfields | 周期回归 failed → 经检查点落一条 regression_scheduled_failed 信号，全字段断言：severity=critical、spec=None（SPEC_LESS 形态）、description 含「周期全量回归失败：N/M 例失败（run <run_id>）」、evidence 以「项目名=<name>; 」前缀开头（spec-less 摄取还原唯一入口，形态对齐 code_review_coverage_gap 落账 evidence，core/agent_runner/maintenance_runs.py:3622）且含 run_id / last-run.json 路径 / 前 5 例 nodeid 与摘要（每例 200 字截断、超出给「…共 K 例」计数）/ repo_fingerprint，status_hash 按「项目+signal_type+run_id」（同 run 至多一条，AdminStore.merge_signal core/admin_store.py:1181）。驱动方式：进程内构造 AdminMonitor（executor=None 同步路径）+ fake agent_runner 返回失败 RegressionResult（tasks 1.1/1.2、specs「周期回归失败当夜落 critical 信号」） | pass | 0/19 | - |
| cli-signal-dedup-paths | 落信号三条去重路径：同 run 重复进入分支不新增（status_hash 同 run 至多一条）；同项目同类型未处置信号已存在（不同 run_id）不新增；连续失败保持单条且 evidence 不改写（沿首夜 run，specs「连续失败保持单条」） | pass | 0/6 | - |
| cli-codefix-channel-partition | 修复链回归失败不走本信号（specs「修复链回归失败不走本信号」）：进程内调用既有 code-fix 通道 write_regression_failed_alert（core/code_fix.py:4574）落 code_fix_regression_failed，断言账本无 regression_scheduled_failed；随后驱动周期检查点落信号，两类并存且互不串型 | pass | 0/5 | - |
| cli-wordbooks-registration | 词表登记断言（tasks 1.2）：「regression_scheduled_failed」登记进 STORED_SIGNAL_TYPES（core/admin_monitor.py:797）与 SPEC_LESS_STORED_SIGNAL_TYPES（:888，spec=None 形态不登记即被摄取循环静默丢弃）、SIGNAL_SEVERITY 登记 critical、SIGNAL_RECOMMENDATION（:681）推荐动作文案含「测试回归」分面与「一键自动修复」入口指引、SPEC_LESS 表是 STORED 表子集 | pass | 0/9 | - |
| cli-autoclose-on-passed | 转绿自动关闭（tasks 2.1）：在册未处置 regression_scheduled_failed 在周期回归 passed 收尾时被 mark_signal_handled 置 handled=true 并留「周期回归转绿自动关闭（run <run_id>）」留痕；已处置记录不再重复动作；mark_signal_handled 抛异常时只留痕不外溢（specs「次日转绿关闭前夜信号」「关闭失败只留痕」） | pass | 0/9 | - |
| cli-store-refuse-no-regression-impact | AdminStore 拒写不影响回归（specs「告警拒写不影响回归」）：store.append 注入抛异常，夹具项目真跑 run_and_write_regression（迷你 pytest 套件 1 过 1 败）→ last-run.json 照常落 failed 快照、检查点无异常外溢且留一条 WARNING、单飞标志复位 | pass | 0/7 | - |
| cli-trigger-mapping-reason | trigger 透传映射（tasks 3.2）：maintenance_runs.run_regression 的 reason 形参映射——manual/scheduled 原样、code-fix → code_fix、缺省 manual（stub core.regression.run_and_write_regression 捕获实参）；周期检查点 worker 调 run_regression 传 reason="scheduled"（fake runner 捕获，core/admin_monitor.py:6450） | pass | 0/6 | - |
| cli-delivered-tests-green | 实现者交付测试全绿（tasks 4.1/4.2）：python3 -m pytest tests/test_regression_failure_signal.py tests/test_regression_execution.py -v --tb=short（只 -v 不并列 -q，输出含用例行与 N passed 汇总） | pass | 0/4 | - |
| cli-live-fixture-provision | 验证实例夹具供给：/tmp/rfs-fixtures/ 下建 4 个夹具项目并经 Registry.add_project(..., fixture=True) 注册（core/dashboard/registry.py:479）——rfs-live（verify.yaml regression 段指向迷你 pytest 套件 1 过 1 败）、rfs-manual / rfs-fix / rfs-legacy（仅 staged last-run.json：trigger=manual / code_fix / 缺字段）（/projects 路由与 ？tab=regression 分面出处 core/dashboard/static/src/app.tsx:461、core/dashboard/static/src/pages/projects/list.tsx:2757（分面 key）+ :2179（tab 写 URL query）；web/api 场景据此前置）。注册前先 remove_project 幂等清理上一轮可能残留的同路径条目（收尾场景被级联阻断未清理时，add_project 对已存在同路径条目按跳过语义返回 False，registry.py:483/:546） | pass | 0/3 | - |
| cli-trigger-snapshot-three-states | 快照 trigger 三态写盘（tasks 3.1）：run_and_write_regression(trigger='scheduled'/'code_fix') 落快照顶层 trigger、trigger=None 不写该键（存量形状不变）；读侧 core.regression.read_result 与 dashboard_data.read_regression_result（core/dashboard/data/regression.py:23）透传 trigger 字段。夹具项目真跑迷你回归 | pass | 0/9 | - |
| web-live-facet-manual-label | 来源标签·手动触发（tasks 3.3「分面显示来源」）：夹具项目 rfs-manual staged 快照 trigger=manual → 项目页「测试回归」分面头部显示「手动触发」来源标签且状态 Tag「全部通过」正常；navigate 路径 /#/projects/rfs-manual?tab=regression，/projects 路由与 ？tab=regression 分面出处 core/dashboard/static/src/app.tsx:461、core/dashboard/static/src/pages/projects/list.tsx:2757（分面 key）+ :2179（tab 写 URL query） | pass | 0/3 | - |
| web-live-facet-fix-label | 来源标签·修复链（tasks 3.3）：夹具项目 rfs-fix staged 快照 trigger=code_fix → 分面头部显示「修复链回归」来源标签、状态 Tag「存在失败」、结果明细表含失败用例、「自动修复回归问题」按钮可用；navigate 路径 /#/projects/rfs-fix?tab=regression，/projects 路由与 ？tab=regression 分面出处 core/dashboard/static/src/app.tsx:461、core/dashboard/static/src/pages/projects/list.tsx:2757（分面 key）+ :2179（tab 写 URL query） | pass | 0/4 | - |
| web-live-facet-legacy-default-no-label | 来源标签缺省不显示（tasks 3.3「缺字段不显示」+ 存量快照读侧按 manual 解读零迁移）：夹具项目 rfs-legacy staged 快照无 trigger 键 → 分面正常渲染（状态 Tag「全部通过」）且不显示任何来源标签；navigate 路径 /#/projects/rfs-legacy?tab=regression，/projects 路由与 ？tab=regression 分面出处 core/dashboard/static/src/app.tsx:461、core/dashboard/static/src/pages/projects/list.tsx:2757（分面 key）+ :2179（tab 写 URL query） | pass | 0/5 | - |
| cli-live-scheduled-failure-endtoend | live 端到端：rfs-live 真跑 run_and_write_regression(trigger='scheduled')（经 load_verify_contract 取 regression 段）→ failed 快照落盘带 trigger=scheduled；随后进程内驱动 AdminMonitor 周期检查点（fake agent_runner 绑真 maintenance_runs.run_regression）→ 夹具项目账本真落一条 critical 信号 | pass | 0/8 | - |
| api-live-result-and-alert | live 读侧双端点：GET /api/regression/result?project=rfs-live 透传 trigger=scheduled 与 status=failed（读侧 core/dashboard/routes/regression_routes.py:381）；GET /api/alerts?project=rfs-live 显式查询分支（夹具项目缺省聚合被过滤、显式查询保留，fixture-project-governance，core/dashboard/routes/alert_routes.py:136-158）——alerts 全量列表（get_alerts=read_all 全 kind）含 regression_scheduled_failed 信号记录、description 关键词可见；summary 按 _unhandled_records（admin_alerts.py:178-190）仅计 kind=escalation，未处理 SIGNAL 不进摘要（test_stale_code_selfheal.test_alert_views_ignore_info_records 钉死的既有契约），unhandled_count=0 | pass | 0/7 | - |
| web-live-facet-scheduled-label | 项目页「测试回归」分面按 trigger=scheduled 显示「周期回归」来源标签（tasks 3.3；标签渲染在 statusTagRow core/dashboard/static/src/pages/projects/components/RegressionTab.tsx:191）：seed fenix.locale 强制中文界面后断言来源标签、状态 Tag、失败明细行（迷你套件失败用例名）与「自动修复回归问题」按钮可用；navigate 路径 /#/projects/rfs-live?tab=regression，/projects 路由与 ？tab=regression 分面出处 core/dashboard/static/src/app.tsx:461、core/dashboard/static/src/pages/projects/list.tsx:2757（分面 key）+ :2179（tab 写 URL query） | pass | 0/5 | - |
| cli-live-final-cleanup | 夹具收尾：Registry.remove_project 移除 4 个显式注册条目并 rmtree /tmp/rfs-fixtures，无残留 | pass | 0/4 | - |

## 本轮场景集变更

场景集与持久化集一致，无变更。

