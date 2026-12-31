"""周期全量回归失败信号测试（add-regression-failure-signal 4.1）。

覆盖（tasks.md 4.1 口径）：
- 周期回归 failed → 落一条 critical 信号（字段齐全、前 5 例摘要、200 字截断、
  截断计数、repo_fingerprint、status_hash、推荐动作）；
- 同 run 重复进入分支不重复写；连续两夜失败保持单条（同类型未处置去重，
  evidence 沿首夜 run）；已处置信号放行新写；
- 修复链回归失败不落本信号（code-fix 门面负向控制；既有
  code_fix_regression_failed 通道断言不变——本信号不经修复链）；
- AdminStore 拒写只 WARNING 留痕，不影响周期回归终态；
- passed → 关闭在册信号并留痕（他项目信号不误关）；
- SIGNAL_SEVERITY 与推荐动作词表登记。

夹具形态对齐 tests/test_regression_execution.py（真实回归执行）与
TestCheckpointDisabledZeroAction（AdminMonitor 最小装配）先例。
"""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.admin_monitor import (
    REGRESSION_SCHEDULED_FAILED_SIGNAL,
    SIGNAL_RECOMMENDATION,
    SIGNAL_SEVERITY,
    SPEC_LESS_STORED_SIGNAL_TYPES,
    STORED_SIGNAL_TYPES,
    AdminMonitor,
)
from core.admin_store import SIGNAL, AdminStore
from core.verify_contract import RegressionSpec


class _FakeLogger:
    """Fenix 双参 logger 替身（(component, message) 签名；stdlib Logger 会把
    component 当格式串、message 当参数 → % 格式化 TypeError，替身直录）。"""

    def __init__(self):
        self.records = []

    def _rec(self, level, component, message, context=None):
        self.records.append((level, str(message)))

    def debug(self, component, message, context=None):
        self._rec("DEBUG", component, message, context)

    def info(self, component, message, context=None):
        self._rec("INFO", component, message, context)

    def warning(self, component, message, context=None):
        self._rec("WARNING", component, message, context)

    def error(self, component, message, context=None):
        self._rec("ERROR", component, message, context)


def _default_failures(n=6):
    """n 条失败明细（前 5 例入 evidence、第 6 例只进截断计数）。"""
    return [
        {
            "name": f"test_case_{i}",
            "file": f"tests/test_mod{i}.py",
            "line": 1,
            "time": 0.1,
            "kind": "failure",
            "message": f"assert {i} == {i + 1}",
            "classname": f"tests.test_mod{i}",
        }
        for i in range(n)
    ]


def _failed_result(run_id="regression-100", total=13016, failed=10, errors=3,
                   failures=None):
    """failed RegressionResult 信封替身（形状对齐
    core/agent_runner/result_gate.RegressionResult + core.regression 快照）。"""
    failures = _default_failures() if failures is None else failures
    snapshot = {
        "status": "failed",
        "cmd": "pytest tests/",
        "output": "",
        "started_at": "2026-12-31T00:15:00+00:00",
        "finished_at": "2026-12-31T00:31:00+00:00",
        "duration_seconds": 960.0,
        "total": total,
        "passed": total - failed - errors,
        "failed": failed,
        "errors": errors,
        "skipped": 0,
        "failures": failures,
        "failures_truncated": False,
        "cases_truncated": False,
        "long_tests": [],
        "long_test_threshold_seconds": 10,
        "reason": "",
    }
    return SimpleNamespace(run_id=run_id, success=False, status="failed",
                           error="", snapshot=snapshot)


def _passed_result(run_id="regression-200"):
    """passed RegressionResult 信封替身。"""
    return SimpleNamespace(run_id=run_id, success=True, status="passed",
                           error="",
                           snapshot={"status": "passed", "total": 10,
                                     "passed": 10, "failed": 0, "errors": 0,
                                     "skipped": 0, "failures": [],
                                     "failures_truncated": False,
                                     "cases_truncated": False,
                                     "long_tests": [], "reason": ""})


class _FakeRunner:
    """run_regression 门面替身：记录 reason、返回预置信封。"""

    _running_agents = {}

    def __init__(self, result):
        self.result = result
        self.reasons = []

    def run_regression(self, spec, reason="manual", **kwargs):
        self.reasons.append(reason)
        return self.result


class _RejectingStore:
    """AdminStore 拒写替身：read_all 正常、append 抛异常（磁盘满等）。"""

    def __init__(self):
        self.append_calls = 0

    def read_all(self):
        return []

    def append(self, entry):
        self.append_calls += 1
        raise OSError("disk full (test stub)")


class _SignalTestBase(unittest.TestCase):
    """公共夹具：临时仓库 + 最小 AdminMonitor 装配（同步 worker）。"""

    def _make_repo(self):
        repo = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, repo, ignore_errors=True)
        (repo / ".fenix").mkdir(parents=True)
        (repo / ".fenix" / "verify.yaml").write_text(
            "prepare:\n  - run: 'true'\n"
            "serve:\n  kind: static\n  root: site\n"
            "ready:\n  url: /\n  expect: 200\n"
            "regression:\n"
            '  cmd: "python3 -m pytest tests/ '
            '--junit-xml=.fenix/regression/junit.xml"\n'
            '  output: ".fenix/regression/junit.xml"\n',
            encoding="utf-8",
        )
        return repo

    def _make_monitor(self, repo, runner, store=None):
        logger = _FakeLogger()
        mon = AdminMonitor(
            {"admin": {"regression": {"enabled": True},
                       "self_review": {"run_at": "00:00"}}},
            None,
            str(repo),
            logger,
            store=store,
            agent_runner=runner,
            code_review_executor=None,
        )
        return mon, logger

    def _signal_records(self, store):
        return [
            r for r in store.read_all()
            if r.get("signal_type") == REGRESSION_SCHEDULED_FAILED_SIGNAL
        ]

    def _seed_signal(self, store, repo_name, run_id="regression-99"):
        """预置一条在册失败信号（模拟前夜落账）。"""
        return store.append(
            {
                "kind": SIGNAL,
                "signal_type": REGRESSION_SCHEDULED_FAILED_SIGNAL,
                "spec": None,
                "severity": "critical",
                "description": (
                    f"周期全量回归失败：2/10 例失败（run {run_id}）"
                ),
                "evidence": (
                    f"项目名={repo_name}; run_id={run_id}; "
                    ".fenix/regression/last-run.json; failed=2; total=10; "
                    "failures=none"
                ),
                "source": "admin-monitor",
            }
        )


class TestFailedEmitsCriticalSignal(_SignalTestBase):
    """failed → 落一条 critical 信号（字段齐全、前 5 例摘要、截断计数）。"""

    def test_failed_emits_critical_signal(self):
        repo = self._make_repo()
        # 预置 last-run.json（write_result 落盘形态）：repo_fingerprint 供
        # evidence 携带（「快照有则带」）
        reg_dir = repo / ".fenix" / "regression"
        reg_dir.mkdir(parents=True)
        (reg_dir / "last-run.json").write_text(
            json.dumps({
                "status": "failed",
                "repo_fingerprint": {
                    "branch": "main",
                    "merge_base": "abc123",
                    "head_commit": "def456",
                },
            }),
            encoding="utf-8",
        )
        # 首例消息超 200 字：验证截断（200 字保留、尾部标记不外泄）
        failures = _default_failures(6)
        failures[0]["message"] = "A" * 200 + "TAIL_MARKER"
        result = _failed_result(run_id="regression-100", failures=failures)
        runner = _FakeRunner(result)
        mon, logger = self._make_monitor(repo, runner)

        ret = mon._run_regression_checkpoint()

        self.assertTrue(ret["triggered"])
        # 周期检查点固定传 scheduled（trigger 链源头）
        self.assertEqual(runner.reasons, ["scheduled"])
        recs = self._signal_records(mon.store)
        self.assertEqual(len(recs), 1, "failed 恰落一条信号")
        rec = recs[0]
        self.assertEqual(rec["kind"], SIGNAL)
        self.assertEqual(rec["severity"], "critical")
        self.assertIsNone(rec["spec"], "spec-less 形态（SPEC_LESS 供摄取解析）")
        # description：失败数/总数 + run_id
        self.assertIn("13/13016 例失败（run regression-100）", rec["description"])
        # evidence：项目名= 前缀开头（spec-less 摄取解析唯一入口）
        self.assertTrue(rec["evidence"].startswith(f"项目名={repo.name}; "))
        self.assertIn("run_id=regression-100", rec["evidence"])
        self.assertIn(".fenix/regression/last-run.json", rec["evidence"])
        self.assertIn("failed=13; total=13016", rec["evidence"])
        # 前 5 例 nodeid + 摘要（首例为 200 字截断样本，2-5 例为常规消息）
        for i in range(1, 5):
            self.assertIn(
                f"tests.test_mod{i}::test_case_{i}: assert {i} == {i + 1}",
                rec["evidence"],
            )
        # 第 6 例不外泄全文，给截断计数（K=失败总数 13）
        self.assertNotIn("tests.test_mod5::test_case_5", rec["evidence"])
        self.assertIn("…共 13 例", rec["evidence"])
        # 200 字截断：首例尾部标记不出现在 evidence
        self.assertIn("A" * 200, rec["evidence"])
        self.assertNotIn("TAIL_MARKER", rec["evidence"])
        # repo_fingerprint（快照有则带）
        self.assertIn("repo_fingerprint=", rec["evidence"])
        self.assertIn('"head_commit": "def456"', rec["evidence"])
        # status_hash（项目 + signal_type + run_id 构成，落值即可判形态存在）
        self.assertTrue(rec.get("status_hash"))
        # 推荐动作取词表单源
        self.assertEqual(
            rec.get("recommended_action"),
            SIGNAL_RECOMMENDATION[REGRESSION_SCHEDULED_FAILED_SIGNAL],
        )
        # 落账留痕 INFO
        self.assertTrue(any(
            lvl == "INFO" and REGRESSION_SCHEDULED_FAILED_SIGNAL in msg
            for lvl, msg in logger.records
        ))


class TestSignalDedup(_SignalTestBase):
    """同 run 重复进入分支不重复写；连续两夜失败保持单条。"""

    def test_same_run_reentry_no_duplicate(self):
        repo = self._make_repo()
        mon, _logger = self._make_monitor(repo, _FakeRunner(_failed_result()))
        result = _failed_result(run_id="regression-100", failures=[])
        # 同一 run 收尾路径重复进入落信号分支（如未来收尾重构双触发）
        mon._emit_regression_failed_signal(result)
        mon._emit_regression_failed_signal(result)
        recs = self._signal_records(mon.store)
        self.assertEqual(len(recs), 1, "同 run 重复进入不重复落账")
        self.assertIn("run_id=regression-100", recs[0]["evidence"])

    def test_two_consecutive_night_failures_keep_single_record(self):
        repo = self._make_repo()
        mon, _logger = self._make_monitor(repo, _FakeRunner(_failed_result()))
        mon._emit_regression_failed_signal(
            _failed_result(run_id="regression-1", failures=[])
        )
        mon._emit_regression_failed_signal(
            _failed_result(run_id="regression-2", failures=[])
        )
        recs = self._signal_records(mon.store)
        self.assertEqual(len(recs), 1, "连续两夜失败保持单条（同类型未处置去重）")
        # evidence 不改写：沿首夜 run
        self.assertIn("run_id=regression-1", recs[0]["evidence"])
        self.assertNotIn("run_id=regression-2", recs[0]["evidence"])

    def test_handled_signal_allows_new_record(self):
        """去重只拦未处置信号：已处置（人工闭环）后新失败落新条。"""
        repo = self._make_repo()
        mon, _logger = self._make_monitor(repo, _FakeRunner(_failed_result()))
        mon._emit_regression_failed_signal(
            _failed_result(run_id="regression-1", failures=[])
        )
        rec = self._signal_records(mon.store)[0]
        self.assertTrue(mon.store.mark_signal_handled(rec["id"]))
        mon._emit_regression_failed_signal(
            _failed_result(run_id="regression-2", failures=[])
        )
        recs = self._signal_records(mon.store)
        self.assertEqual(len(recs), 2, "已处置信号放行新写（去重仅限未处置）")


class TestCodeFixRegressionNotThisSignal(_SignalTestBase):
    """修复链回归失败不落本信号（既有 code_fix_regression_failed 通道不变）。"""

    def test_codefix_failed_regression_leaves_no_scheduled_signal(self):
        repo = self._make_repo()
        # 真实门面回归（1 失败 1 通过 → status failed），reason=code-fix
        # （修复链批收尾/定向子集重试同参）
        pycode = (
            "import xml.etree.ElementTree as ET;"
            'root=ET.Element("testsuites");'
            'suite=ET.SubElement(root,"testsuite",attrib={"name":"t","tests":"2"});'
            'ET.SubElement(suite,"testcase",attrib={"classname":"c","name":"ok","time":"0.1"});'
            'tc=ET.SubElement(suite,"testcase",attrib={"classname":"c","name":"bad","time":"0.1"});'
            'f=ET.SubElement(tc,"failure",attrib={"message":"boom"}); f.text="boom";'
            "ET.ElementTree(root).write('junit.xml')"
        )
        spec = RegressionSpec(
            cmd=["python3", "-c", pycode],
            output="junit.xml",
            timeout_seconds=30,
            long_test_threshold_seconds=10,
        )
        from core.agent_runner.maintenance_runs import run_regression

        stub_runner = SimpleNamespace(
            project_root=repo, logger=None, _running_agents={}
        )
        reg = run_regression(stub_runner, spec, reason="code-fix")
        self.assertEqual(reg.status, "failed")
        # 修复链回归快照 trigger=code_fix（来源标注正确，3.2 映射）
        self.assertEqual(reg.snapshot.get("trigger"), "code_fix")
        # 告警台账零本信号：修复链失败沿 code_fix_regression_failed 既有通道，
        # 不经周期回归失败信号（regression_scheduled_failed）
        store = AdminStore(repo, None)
        self.assertEqual(self._signal_records(store), [])
        # 快照含失败明细（供修复链既有消费面，不受本 SPEC 影响）
        self.assertTrue(reg.snapshot.get("failures"))


class TestStoreRejectionWarningOnly(_SignalTestBase):
    """AdminStore 拒写只 WARNING 留痕，不影响周期回归终态。"""

    def test_append_exception_does_not_propagate(self):
        repo = self._make_repo()
        runner = _FakeRunner(_failed_result(run_id="regression-100",
                                            failures=[]))
        store = _RejectingStore()
        mon, logger = self._make_monitor(repo, runner, store=store)
        # 不抛：检查点正常返回（触发态不受告警拒写影响）
        ret = mon._run_regression_checkpoint()
        self.assertTrue(ret["triggered"])
        self.assertEqual(store.append_calls, 1, "落信号分支确实尝试写账")
        # WARNING 留痕
        self.assertTrue(any(
            lvl == "WARNING" and "写入失败" in msg
            for lvl, msg in logger.records
        ), f"拒写应有 WARNING 留痕，实际 records={logger.records}")


class TestGreenCloseSignal(_SignalTestBase):
    """passed → 关闭在册信号并留痕（他项目信号不误关）。"""

    def test_passed_closes_signal_and_leaves_trail(self):
        repo = self._make_repo()
        runner = _FakeRunner(_passed_result(run_id="regression-200"))
        mon, logger = self._make_monitor(repo, runner)
        seed = self._seed_signal(mon.store, repo.name, run_id="regression-99")
        # 他项目在册信号：不误关
        seed_other = self._seed_signal(mon.store, "other-project",
                                       run_id="regression-98")

        ret = mon._run_regression_checkpoint()

        self.assertTrue(ret["triggered"])
        recs = {r["id"]: r for r in mon.store.read_all()}
        self.assertTrue(recs[seed["id"]]["handled"], "本项目在册信号被关闭")
        # 处置留痕写入告警记录（action_taken）
        self.assertIn(
            "周期回归转绿自动关闭（run regression-200）",
            recs[seed["id"]].get("action_taken") or "",
        )
        # info 级处置留痕（含 run_id）
        self.assertTrue(any(
            lvl == "INFO"
            and "周期回归转绿自动关闭（run regression-200）" in msg
            for lvl, msg in logger.records
        ))
        self.assertFalse(
            recs[seed_other["id"]]["handled"],
            "他项目在册信号不误关（项目按 evidence_project 全等匹配）",
        )

    def test_passed_without_registered_signal_no_close_log(self):
        """无在册信号时不产「转绿关闭」留痕（每夜全绿零噪声）。"""
        repo = self._make_repo()
        runner = _FakeRunner(_passed_result(run_id="regression-201"))
        mon, logger = self._make_monitor(repo, runner)
        ret = mon._run_regression_checkpoint()
        self.assertTrue(ret["triggered"])
        self.assertFalse(any(
            "周期回归转绿自动关闭" in msg for _lvl, msg in logger.records
        ))


class TestSignalRegistrations(unittest.TestCase):
    """词表登记（STORED/SPEC_LESS/SIGNAL_SEVERITY/推荐动作）。"""

    def test_severity_critical(self):
        self.assertEqual(
            SIGNAL_SEVERITY[REGRESSION_SCHEDULED_FAILED_SIGNAL], "critical"
        )

    def test_stored_and_spec_less_registration(self):
        self.assertIn(REGRESSION_SCHEDULED_FAILED_SIGNAL, STORED_SIGNAL_TYPES)
        self.assertIn(
            REGRESSION_SCHEDULED_FAILED_SIGNAL, SPEC_LESS_STORED_SIGNAL_TYPES
        )
        # SPEC_LESS 必须是真源子集（伴生单源静态一致性）
        self.assertLessEqual(
            set(SPEC_LESS_STORED_SIGNAL_TYPES), set(STORED_SIGNAL_TYPES)
        )

    def test_recommendation_registered(self):
        text = SIGNAL_RECOMMENDATION[REGRESSION_SCHEDULED_FAILED_SIGNAL]
        self.assertIn("测试回归", text, "推荐动作指向项目页「测试回归」分面")
        self.assertIn("一键自动修复", text, "推荐动作指出一键自动修复入口")
        self.assertIn("直接提交", text, "连续失败提示人工核对主树最近直接提交")


if __name__ == "__main__":
    unittest.main()
