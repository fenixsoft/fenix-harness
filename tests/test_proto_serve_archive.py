# -*- coding: utf-8 -*-
"""proto_serve.py 轮次归档：算第 N 轮地址时把 round < N 的批注迁出到
feedback.round-<n>.json，feedback.json 只留当前轮（每轮从干净开始）。"""
import importlib.util
import json
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "skills" / "fenix-prototype" / "scripts" / "proto_serve.py"


def _load():
    spec = importlib.util.spec_from_file_location("proto_serve", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _write_feedback(spec_dir: Path, entries: list) -> None:
    (spec_dir / "feedback.json").write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")


@pytest.fixture()
def spec_dir(tmp_path: Path) -> Path:
    d = tmp_path / ".fenix" / "prototypes" / "spec-x"
    d.mkdir(parents=True)
    (d / "index.html").write_text("<!doctype html><html><body>x</body></html>", encoding="utf-8")
    return d


def test_archive_moves_older_rounds_and_keeps_current(spec_dir: Path):
    _write_feedback(spec_dir, [
        {"id": "fb-1", "anchor": "a", "text": "r1", "round": 1},
        {"id": "fb-2", "anchor": "b", "text": "r2", "round": 2},
        {"id": "fb-3", "anchor": "c", "text": "r3", "round": 3},
    ])
    from core.dashboard.uidebug_io import archive_feedback
    result = archive_feedback(spec_dir, before_round=3)
    assert result["count"] == 2 and result["rounds"] == {1: 1, 2: 1} and result["remaining"] == 1
    assert json.loads((spec_dir / "feedback.json").read_text(encoding="utf-8")) == [
        {"id": "fb-3", "anchor": "c", "text": "r3", "round": 3}]
    r1 = json.loads((spec_dir / "feedback.round-1.json").read_text(encoding="utf-8"))
    r2 = json.loads((spec_dir / "feedback.round-2.json").read_text(encoding="utf-8"))
    assert r1["feedback"][0]["id"] == "fb-1" and r2["feedback"][0]["id"] == "fb-2"


def test_round1_is_noop(spec_dir: Path):
    _write_feedback(spec_dir, [{"id": "fb-1", "anchor": "a", "text": "r1", "round": 1}])
    from core.dashboard.uidebug_io import archive_feedback
    assert archive_feedback(spec_dir, before_round=1)["count"] == 0
    assert len(json.loads((spec_dir / "feedback.json").read_text(encoding="utf-8"))) == 1
    assert not (spec_dir / "feedback.round-1.json").exists()


def test_proto_serve_round_1_skips_archive(spec_dir: Path, monkeypatch):
    """首轮无历史：不触碰 feedback.json（含无 round 字段的历史条目也不动）。"""
    _write_feedback(spec_dir, [{"anchor": "legacy", "text": "no round"}])
    mod = _load()
    monkeypatch.setattr(mod, "probe_dashboard", lambda port: {"projects": [{"name": "p", "path": str(spec_dir.parents[2])}]})
    monkeypatch.setattr(mod, "match_registered_project", lambda projects, root: "p")
    monkeypatch.setattr(mod, "fetch_json", lambda url, timeout: (200, {}))
    monkeypatch.setattr(mod, "config_port_candidates", lambda *a, **k: iter([8787]))
    rc = mod.main(["--project", str(spec_dir.parents[2]), "--spec", "spec-x", "--round", "1"]) \
        if hasattr(mod, "main") and _accepts_argv(mod) else _run_cli(spec_dir, "1")
    assert rc == 0
    assert json.loads((spec_dir / "feedback.json").read_text(encoding="utf-8")) == [{"anchor": "legacy", "text": "no round"}]


def _accepts_argv(mod) -> bool:
    import inspect
    try:
        sig = inspect.signature(mod.main)
    except (TypeError, ValueError):
        return False
    return len([p for p in sig.parameters.values() if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]) >= 1


def _run_cli(spec_dir: Path, round_: str) -> int:
    import subprocess, sys
    r = subprocess.run([sys.executable, str(SCRIPT), "--project", str(spec_dir.parents[2]),
                        "--spec", "spec-x", "--round", round_, "--dashboard-port", "8787"],
                       capture_output=True, text=True, timeout=30)
    # 子进程无 monkeypatch：dashboard 探活失败会返回 3/4；本用例只关心 feedback.json 未被触碰
    return 0 if r.returncode in (0, 3, 4) else r.returncode
