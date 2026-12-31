"""tests/test_spec_provenance.py — SPEC 记录行为元组溯源块（add-spec-provenance-block）。

覆盖 tasks 6.1 验收：注册写入 / run 收尾刷新 / 无关编辑哈希不变 / prompt 变更
哈希变 / 报告与告警快照一致；API 契约（/api/specs/<spec> 响应含 provenance）。
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import spec_provenance  # noqa: E402
from core.admin_store import AdminStore  # noqa: E402
from core.alert_lifecycle import attach_trigger  # noqa: E402
from core.spec_provenance import (  # noqa: E402
    PROVENANCE_FIELDS,
    PROVENANCE_HISTORY_FIELD,
    PROVENANCE_HISTORY_LIMIT,
    compute_provenance,
    empty_provenance,
    normalize_provenance,
    refresh_from_run,
    refresh_spec_entry,
)
from core.state_machine import StateMachine  # noqa: E402
from core.verify_report import _persist_summary_provenance  # noqa: E402


ALL_NULL = {key: None for key in PROVENANCE_FIELDS}


def _init_agents_repo(root: Path) -> Path:
    """构造 harness_root 替身：含 agents/*.md 的最小 git 仓库（带一次提交）。"""
    repo = root / "harness"
    (repo / "agents").mkdir(parents=True)
    (repo / "agents" / "a.md").write_text("prompt a\n", encoding="utf-8")
    (repo / "agents" / "b.md").write_text("prompt b\n", encoding="utf-8")
    for args in (
        ["git", "init", "-q"],
        ["git", "config", "user.email", "t@t"],
        ["git", "config", "user.name", "t"],
        ["git", "add", "-A"],
        ["git", "commit", "-qm", "init"],
    ):
        subprocess.run(args, cwd=repo, check=True, capture_output=True)
    return repo


def _make_project(tmp_path: Path) -> Path:
    """带 .fenix/config.yaml 的最小被管项目。"""
    proot = tmp_path / "proj"
    (proot / ".fenix" / "logs").mkdir(parents=True)
    (proot / ".fenix" / "config.yaml").write_text(
        "project:\n  name: fake\n", encoding="utf-8"
    )
    return proot


@pytest.fixture
def agents_repo(tmp_path, monkeypatch):
    """把 harness_root 指向临时 git 仓库（哈希稳定性用例不触碰真实仓库）。"""
    repo = _init_agents_repo(tmp_path)
    monkeypatch.setattr(spec_provenance, "harness_root", lambda: repo)
    return repo


# ── tasks 1.1：compute_provenance 五键与哈希稳定性 ──────────────────────

class TestComputeProvenance:
    def test_five_keys_and_sources(self, agents_repo, tmp_path):
        proot = _make_project(tmp_path)
        prov = compute_provenance(proot)
        assert set(prov) == set(PROVENANCE_FIELDS)
        # harness_commit 取替身仓库 HEAD（非空 40 位十六进制）
        head = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=agents_repo,
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        assert prov["harness_commit"] == head
        assert len(prov["agents_sha"]) == 64  # sha256 聚合
        assert len(prov["config_sha256"]) == 64
        # 注册形态：run 收尾结构化记录缺席 → model / provider 为 null
        assert prov["model"] is None and prov["provider"] is None

    def test_run_record_populates_model_provider(self, agents_repo, tmp_path):
        prov = compute_provenance(
            _make_project(tmp_path), {"provider": "p1", "model": "m1"}
        )
        assert prov["provider"] == "p1" and prov["model"] == "m1"

    def test_agents_sha_stable_on_unrelated_edit(self, agents_repo, tmp_path):
        """无关编辑：修改 core/xxx.py 后 agents_sha 与 config_sha256 均不变。"""
        proot = _make_project(tmp_path)
        p1 = compute_provenance(proot)
        (agents_repo / "core").mkdir(exist_ok=True)
        (agents_repo / "core" / "xxx.py").write_text("x = 1\n", encoding="utf-8")
        p2 = compute_provenance(proot)
        assert p2["agents_sha"] == p1["agents_sha"]
        assert p2["config_sha256"] == p1["config_sha256"]

    def test_agents_sha_changes_on_prompt_edit(self, agents_repo, tmp_path):
        """prompt 变更必变：修改任一 agents/*.md 后 agents_sha 改变。"""
        proot = _make_project(tmp_path)
        p1 = compute_provenance(proot)
        (agents_repo / "agents" / "a.md").write_text("changed\n", encoding="utf-8")
        p2 = compute_provenance(proot)
        assert p2["agents_sha"] != p1["agents_sha"]

    def test_config_missing_is_silent_null(self, agents_repo, tmp_path):
        """config.yaml 缺失是合法稳态：静默 null、不抛出不刷 WARNING。"""
        proot = tmp_path / "bare"
        proot.mkdir()
        prov = compute_provenance(proot, logger=_StrictLogger())
        assert prov["config_sha256"] is None
        assert prov["harness_commit"]  # 替身仓库 HEAD 仍可得

    def test_empty_provenance_shape(self):
        assert empty_provenance() == ALL_NULL
        assert normalize_provenance(None) == ALL_NULL
        assert normalize_provenance("null") == ALL_NULL
        # 半残 dict：合法键保留、内部键剥离
        part = normalize_provenance(
            {"harness_commit": "abc", "model": "m1", PROVENANCE_HISTORY_FIELD: [1]}
        )
        assert part["harness_commit"] == "abc" and part["model"] == "m1"
        assert part["agents_sha"] is None
        assert PROVENANCE_HISTORY_FIELD not in part


class _StrictLogger:
    """任何 WARNING 即失败的严格日志器（缺文件静默 null 的哨兵）。"""

    def __init__(self):
        self.warnings = []

    def warning(self, component, message, context=None):
        self.warnings.append(message)


# ── tasks 1.2：refresh_from_run 只更新 model/provider + 历史最近 5 条 ────

class TestRefreshFromRun:
    def test_updates_model_provider_and_history(self):
        prov = empty_provenance()
        refresh_from_run(prov, {"provider": "p1", "model": "m1"})
        assert prov["model"] == "m1" and prov["provider"] == "p1"
        history = prov[PROVENANCE_HISTORY_FIELD]
        assert len(history) == 1
        assert history[0]["model"] == "m1" and history[0]["provider"] == "p1"

    def test_history_trimmed_to_limit(self):
        prov = empty_provenance()
        for i in range(PROVENANCE_HISTORY_LIMIT + 3):
            refresh_from_run(prov, {"provider": "p", "model": f"m{i}"})
        history = prov[PROVENANCE_HISTORY_FIELD]
        assert len(history) == PROVENANCE_HISTORY_LIMIT
        assert history[-1]["model"] == f"m{PROVENANCE_HISTORY_LIMIT + 2}"

    def test_history_json_string_roundtrip(self):
        """STATE.md 往返后的 JSON 串形态容错重建。"""
        prov = empty_provenance()
        prov[PROVENANCE_HISTORY_FIELD] = json.dumps(
            [{"provider": "a", "model": "b", "at": "t"}]
        )
        refresh_from_run(prov, {"provider": "c", "model": "d"})
        assert len(prov[PROVENANCE_HISTORY_FIELD]) == 2

    def test_hash_keys_untouched(self):
        prov = empty_provenance()
        prov["harness_commit"] = "keep"
        refresh_from_run(prov, {"provider": "p", "model": "m"})
        assert prov["harness_commit"] == "keep"


# ── tasks 2.1/2.2：STATE 接入与读侧容错 ─────────────────────────────────

class TestStateProvenance:
    def _sm(self, tmp_path):
        return StateMachine(tmp_path / ".fenix" / "STATE.md")

    def test_add_spec_writes_block(self, tmp_path):
        """注册即写入：STATE 条目含 provenance 且五键齐全（缺值键 null）。"""
        proot = _make_project(tmp_path)
        sm = self._sm(proot)
        assert sm.add_spec("s1", {"priority": 2})
        prov = sm.read_all()["s1"]["provenance"]
        assert set(prov) >= set(PROVENANCE_FIELDS)
        assert prov["harness_commit"]  # 注册路径用真实框架根，HEAD 可得
        assert prov["config_sha256"] is None or len(prov["config_sha256"]) == 64
        assert prov["model"] is None and prov["provider"] is None

    def test_run_finalize_refresh(self, tmp_path):
        """run 收尾刷新：派发记录 model=m1 → 条目 model=m1 且历史长度 +1。"""
        proot = _make_project(tmp_path)
        sm = self._sm(proot)
        sm.add_spec("s1", {})
        assert refresh_spec_entry(
            sm, "s1", {"provider": "p1", "model": "m1"}, logger=None
        )
        prov = sm.read_all()["s1"]["provenance"]
        assert prov["model"] == "m1" and prov["provider"] == "p1"
        assert len(prov[PROVENANCE_HISTORY_FIELD]) == 1

    def test_serialize_roundtrip(self, tmp_path):
        """全量回写往返：嵌套 dict 经紧凑 JSON 承载后无损读回。"""
        proot = _make_project(tmp_path)
        sm = self._sm(proot)
        sm.add_spec("s1", {})
        refresh_spec_entry(sm, "s1", {"provider": "p1", "model": "m1"})
        sm2 = self._sm(proot)
        prov = sm2.read_all()["s1"]["provenance"]
        assert prov["model"] == "m1"
        assert len(prov[PROVENANCE_HISTORY_FIELD]) == 1

    def test_legacy_entry_without_provenance(self, tmp_path):
        """读侧容错：存量条目无 provenance 视为全 null，刷新后补齐五键。"""
        proot = tmp_path / "legacy"
        (proot / ".fenix").mkdir(parents=True)
        (proot / ".fenix" / "STATE.md").write_text(
            "# Fenix Project State\n\n## Specs\n\n"
            "### old-spec\n- status: drafted\n- priority: 5\n"
            "- created: 2026-01-01T00:00:00+00:00\n- error: null\n- depends_on: null\n",
            encoding="utf-8",
        )
        sm = self._sm(proot)
        entry = sm.read_all()["old-spec"]
        assert entry.get("provenance") is None
        assert normalize_provenance(entry.get("provenance")) == ALL_NULL
        # 存量条目同样可被 run 收尾刷新补齐
        assert refresh_spec_entry(sm, "old-spec", {"provider": "p", "model": "m"})
        prov = sm.read_all()["old-spec"]["provenance"]
        assert prov["model"] == "m" and prov["provider"] == "p"

    def test_corrupt_provenance_tolerated(self, tmp_path):
        """读侧容错：provenance 行损坏（非 JSON）归 None，条目不丢。"""
        proot = tmp_path / "broken"
        (proot / ".fenix").mkdir(parents=True)
        (proot / ".fenix" / "STATE.md").write_text(
            "# Fenix Project State\n\n## Specs\n\n"
            "### bad-spec\n- status: drafted\n- priority: 5\n"
            "- created: 2026-01-01T00:00:00+00:00\n- error: null\n- depends_on: null\n"
            "- provenance: not-json{\n",
            encoding="utf-8",
        )
        sm = self._sm(proot)
        entry = sm.read_all()["bad-spec"]
        assert entry.get("provenance") is None
        assert normalize_provenance(entry.get("provenance")) == ALL_NULL


# ── 报告与告警快照一致（specs：快照一致场景） ────────────────────────────

class TestSnapshotConsistency:
    def test_report_and_alert_match_state(self, tmp_path):
        """对同一条 SPEC 生成报告与告警：两处 harness_commit 与 STATE 相同。"""
        proot = _make_project(tmp_path)
        sm = StateMachine(proot / ".fenix" / "STATE.md")
        sm.add_spec("s1", {})
        state_prov = sm.read_all()["s1"]["provenance"]

        report_path = (
            proot / ".fenix" / "verify-progress" / "s1" / "report.json"
        )
        report_path.parent.mkdir(parents=True)
        report_path.write_text(
            json.dumps({"summary": {"total": 1, "passed": 1}, "scenarios": []}),
            encoding="utf-8",
        )
        _persist_summary_provenance(proot, "s1")
        report_prov = json.loads(report_path.read_text(encoding="utf-8"))[
            "summary"
        ]["provenance"]
        assert report_prov["harness_commit"] == state_prov["harness_commit"]
        assert report_prov["agents_sha"] == state_prov["agents_sha"]

        store = AdminStore(proot, None)
        record = store.append(
            {"kind": "escalation", "signal_type": "t", "spec": "s1",
             "description": "d"}
        )
        assert record["provenance"]["harness_commit"] == state_prov["harness_commit"]
        assert record["provenance"]["agents_sha"] == state_prov["agents_sha"]

    def test_report_absent_creates_no_shell(self, tmp_path):
        """report.json 不在盘：不造底稿（引擎是唯一产权写手）。"""
        proot = _make_project(tmp_path)
        StateMachine(proot / ".fenix" / "STATE.md").add_spec("s1", {})
        _persist_summary_provenance(proot, "s1")
        assert not (
            proot / ".fenix" / "verify-progress" / "s1" / "report.json"
        ).exists()

    def test_report_without_summary_left_untouched(self, tmp_path):
        """无 summary 键的空壳/损坏形态不造键（防伪造引擎 schema 形态）。"""
        proot = _make_project(tmp_path)
        StateMachine(proot / ".fenix" / "STATE.md").add_spec("s1", {})
        report_path = (
            proot / ".fenix" / "verify-progress" / "s1" / "report.json"
        )
        report_path.parent.mkdir(parents=True)
        report_path.write_text(json.dumps({"degrade_annotation": "x"}), encoding="utf-8")
        _persist_summary_provenance(proot, "s1")
        assert "summary" not in json.loads(report_path.read_text(encoding="utf-8"))

    def test_attach_trigger_stamps_from_specs_table(self, tmp_path):
        """attach_trigger specs 形参：纯函数从当轮状态表补全快照。"""
        proot = _make_project(tmp_path)
        sm = StateMachine(proot / ".fenix" / "STATE.md")
        sm.add_spec("s1", {})
        specs = sm.read_all()
        entry = attach_trigger(
            {"kind": "signal", "signal_type": "verify_fail_escalation",
             "spec": "s1"},
            specs=specs,
        )
        assert "trigger" in entry
        assert (
            entry["provenance"]["harness_commit"]
            == specs["s1"]["provenance"]["harness_commit"]
        )

    def test_store_respects_caller_provenance(self, tmp_path):
        """条目已携带 provenance（attach_trigger 埋点）：落库侧零重复计算。"""
        proot = _make_project(tmp_path)
        store = AdminStore(proot, None)
        record = store.append(
            {"kind": "escalation", "signal_type": "t", "spec": "s1",
             "provenance": {"harness_commit": "custom"}}
        )
        assert record["provenance"] == {"harness_commit": "custom"}

    def test_store_specless_alert_gets_project_snapshot(self, tmp_path):
        """非 spec 附着条目：落项目级快照（同一 harness 事实）。"""
        proot = _make_project(tmp_path)
        store = AdminStore(proot, None)
        record = store.append({"kind": "escalation", "signal_type": "t2"})
        assert record["provenance"]["harness_commit"]
        assert record["provenance"]["model"] is None


# ── API 契约（specs：接口字段场景） ─────────────────────────────────────

class TestApiProvenanceContract:
    def test_api_spec_detail_carries_provenance(self, server_fx):
        """存量条目（夹具 STATE 无 provenance）响应含全 null 五键对象。"""
        _, srv = server_fx
        status, data = srv.get("/api/specs/myspec?project=proj-a")
        assert status == 200
        prov = data["provenance"]
        assert prov == ALL_NULL

    def test_api_spec_detail_roundtrip(self, server_fx):
        """STATE 带 provenance 的条目：API 逐键透传、内部键不外露。"""
        proot, srv = server_fx
        state = proot / ".fenix" / "STATE.md"
        body = state.read_text(encoding="utf-8")
        provenance_json = json.dumps(
            {
                "harness_commit": "abc123",
                "agents_sha": "deadbeef",
                "config_sha256": "cafe",
                "model": "m1",
                "provider": "p1",
                PROVENANCE_HISTORY_FIELD: [{"provider": "p1", "model": "m1"}],
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
        body = body.replace(
            "### myspec\n", f"### myspec\n- provenance: {provenance_json}\n", 1
        )
        state.write_text(body, encoding="utf-8")
        status, data = srv.get("/api/specs/myspec?project=proj-a")
        assert status == 200
        prov = data["provenance"]
        assert prov["harness_commit"] == "abc123"
        assert prov["agents_sha"] == "deadbeef"
        assert prov["model"] == "m1" and prov["provider"] == "p1"
        assert PROVENANCE_HISTORY_FIELD not in prov
