# MagicMock/ 逃逸目录归因（2026-12-23 排查）

## 结论

仓库根 `MagicMock/mock.project_root/<id>/.fenix/admin_alerts.json`（.gitignore 已忽略，历史存量 3564 目录）
是**测试 MagicMock 替身经真实后台线程落盘**的产物，非功能目录，可安全整删，删后随测试再长。

## 逃逸链（audit hook 实证，每轮 test_daemon_lifecycle_races.py 约 12 次事件）

1. **admin_store 写链**：`admin_store.py:627 _lock` → `pathlib mkdir` + 原子临时文件写
   `Path(pm.project_root)` 直接 fspath 成 `MagicMock/mock.project_root/<id>` 相对路径（CWD=仓库根落盘）。
   入口两型：`event_bus.py:848` `getattr(self.pm_engine, "project_root")`（整 mock pm_engine）、
   `spec_integrity.py:371/858` `AdminStore(self._pm.project_root, ...)`。
2. **escalation admin 派发链**：`escalation_chain.py:1128 _worker_loop`（真实线程）→
   `maintenance_runs.py:1963 _claim_run_path` `os.open`，路径为
   `mock.project_root.__truediv__().__truediv__().__truediv__()`（`runner.project_root / ".fenix" / "runs" / ...`
   在 mock 上的 `/` 运算链）。**A 形态（PMEngine(sm, MagicMock(), ...)，agent_runner 替身）同样命中此链**，
   不止整 pm mock。

## 替身形态分布（2026-12-23 grep）

- A 形态 `agent_runner=MagicMock()` 直传 PMEngine：61 个测试文件
  （TestMagicMockFixtureParity 回归锁定的口径，tests/test_freeze_inflight_repair_mutex.py:364）。
- B 形态整 `pm/_pm = MagicMock()` 喂组件：30 个测试文件。
- 逐文件单跑大多不落盘（条件路径：admin 告警/升级派发触发才写），全量套件每轮累积几十至上百目录。

## 复现/排查工具

`.history/audit_mock_escape.py`（audit hook 探针，注册 sys.addaudithook 过滤 `MagicMock/mock` 路径事件
并打印线程栈）。用法：`python3 .history/audit_mock_escape.py -m pytest <file> -q -s`
（**必须 `-s`**：pytest capture 会吞掉通过用例的 stderr，漏报）。

## 若要根治（未立项）

测试侧在 mock 上显式 `pm.project_root = tmp_path`（test_daemon_lifecycle_races.py:317 已有先例）；
或产品侧在 `event_bus.py:848` 一类取值点对非 Path 型 project_root 早退（现仅判 None，MagicMock 属性非 None
可穿过）。
