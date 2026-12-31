# docs/help 散件复发 playbook 二次实证与显式跟踪项（2026-12-27 处置）

## 结论

maintree-stray-wip-sweep 页「退场遗留处置正解」（复发型源码/文档清单：commit_stray_wip +
显式跟踪项、untrack 字面执行禁用）在 12-27 复发实例（指纹 ba6c90c1d3f8c40c，第 2 度，
9 文件 docs/help「闭环四步→五步」修正批，提交 656063e33）二次实证适用，处置全绿。
本文件同时是本次处置的**显式跟踪项**（复发铁律要求，替代被禁用的 untrack 根治）。

## 复发链形态确认（同族工作流跨日推进）

- 第 1 轮：2026-12-18 告警 71fca7443909（fp=0eaa9dd4b04d4770，两 README），处置提交 66e1205ae。
- 第 2 轮（本次）：2026-12-27 告警 870377c62856（fp=ba6c90c1d3f8c40c，9 文件），求交非空计数复发。
- 两轮均为同一形态：人工/dsh 盲区会话直改主树 docs/help（中英同批修正波），会话退场未提交，
  归因探测结构性零命中 → 按无主走宽限升级。复发计数对该工作流属机械累积，非「提交后必然复发」
  的生成物形态——每次提交后告警即消失，直到下一波人工修正再入主树。

## 跟踪项（复查时机与方式）

- **复查触发**：docs/help 同族文件下次 maintree_stray_wip_stale 告警（第 3 度复发）时，处置方
  按 maintree-stray-wip-sweep 页「退场遗留判别三件齐 + 前置实测三件」继续 commit_stray_wip
  + 跟踪项正解，无需升级人工；若改动不再自洽（半成品、索引与正文失配、docs_lint 红）则
  转升级人工，不允许带病提交。
- **第 3 波处置留痕（2026-12-28，按本跟踪项执行）**：告警指纹 6ad4fd15ddf4f731（10 文件，
  原型批注管理通道扩展：proto feedback GET/DELETE 三件套 + annotator.js 两模式统一 +
  中英档同步，含 docs/help CHANGELOG/guide/api-reference 4 件），evidence 无复发注记
  （盘点台账按文件集首发计数），处置按本跟踪项正解继续：退场遗留判别成立（归因恒零命中
  + ps 无活跃会话 + 成品形态），前置实测三件过（138 passed / import 链闭合 / STATE 49/49
  终态），提交 959636c29，处置 run admin-fenix-harness-1798461394（choice_id=
  commit_stray_wip）。同波伴生 untracked 件 tests/test_annotator_prototype_manage.py
  （同特性契约测试，清单外未随提交）——下次 docs/help 同族告警或人工收尾时可一并入库。
  本跟踪项继续生效，复查触发顺延至第 4 波。
- **结构性观察（供回填蒸馏参考）**：docs/help 是人工修正高频区，同族复发预计持续出现。
  若第 3 度后仍高频复发（如月内 ≥2 波），可评估给 admin.maintree_session_attribution_action
  会话归因面补 docs/help 路径的轻量认领登记通道（stray-untracked-escalation 的 claimed_dirs
  思路对 tracked 桶的移植），把「人改完没提交」的窗口从告警噪音收敛为静默认领——属产品
  演进建议，非本次处置范围。

## 溯源

- 2026-12-27 admin run admin-fenix-harness-1798366145：处置记录
  .fenix/admin_disposition-admin-fenix-harness-1798366145.json（choice_id=commit_stray_wip）。
- 前置实测三件留痕：docs_lint 0 violations；tests/test_docs_lint + test_docs_claims +
  test_help_doc_registry + test_dashboard_help_api 83 passed；STATE 49/49 spec 终态。
- 提交：656063e33（清单内 9 文件，131+/113-）。
