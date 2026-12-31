"""core/spec_provenance.py — SPEC 记录行为元组溯源块（add-spec-provenance-block）。

每条 SPEC 的 STATE 条目携带 ``provenance`` 子块，回答「谁、在什么条件下产出
并验证」：五键行为元组

    {harness_commit, agents_sha, config_sha256, model, provider}

- ``harness_commit``：框架根（本模块所在仓库）``git rev-parse HEAD``；
- ``agents_sha``：``agents/*.md`` 按文件名排序后逐个 ``git hash-object``
  再聚合 sha256（design D1：不含 ``.fenix/agents/`` 项目附加段，附加段预留
  ``project_agents_sha`` 缺省 null，本版不计算）；
- ``config_sha256``：项目 ``.fenix/config.yaml`` 落盘内容 sha256；
- ``model`` / ``provider``：该 run 实际使用的模型与 provider 名（run 收尾
  结构化记录 ``{"provider", "model"}``，与 cost 观测同源；注册时为 null）。

任一输入不可得（git 缺失、文件缺失等）该键写 null 并 WARNING，不抛出、
不阻断注册 / run 收尾（design Risks）。展示与 API 一律 null → 「—」
（design D4，禁止 0 伪装）。
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

# 五键行为元组的规范键序（契约单源：add_spec 写入 / 读侧容错 / API / UI 均按
# 此序消费，禁止单侧私加键）。
PROVENANCE_FIELDS = (
    "harness_commit",
    "agents_sha",
    "config_sha256",
    "model",
    "provider",
)


def harness_root() -> Path:
    """框架根目录（core/ 包的父目录，即本仓库检出根）。"""
    return Path(__file__).resolve().parent.parent


def empty_provenance() -> dict:
    """全 null 五键字典（注册前 / 读侧容错的规范空形态，键序同 PROVENANCE_FIELDS）。"""
    return {key: None for key in PROVENANCE_FIELDS}


def normalize_provenance(value) -> dict:
    """provenance 读侧容错单源（tasks 2.2）。

    合法 dict → 只取五键、非空字符串保留（其余形态归 null，剥离
    ``_provenance_history`` 等内部键，API / UI 消费面不见内部键）；
    紧凑 JSON 串形态 → 单源解析（dashboard 侧 ``_parse_state_text`` 与
    归档清单副本等读路径不归一嵌套 dict，串形态穿透到消费点在此收口）；
    缺失 / None / 损坏串 / 非 dict（存量条目）→ 全 null 五键。
    """
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (json.JSONDecodeError, ValueError, RecursionError):
            value = None
    prov = empty_provenance()
    if isinstance(value, dict):
        for key in PROVENANCE_FIELDS:
            val = value.get(key)
            if isinstance(val, str) and val.strip():
                prov[key] = val
    return prov


def _run_git(args, cwd, timeout: float = 15.0):
    """框架根内的只读 git 子进程（惯例对齐 verify_report：显式 UTF-8 + replace）。"""
    return subprocess.run(
        ["git"] + list(args),
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )


def compute_provenance(project_root, run_record=None, *, logger=None) -> dict:
    """计算行为元组五键字典（tasks 1.1）。

    Args:
        project_root: 被管项目根（``.fenix/config.yaml`` 所在目录）。
        run_record: 该 run 的收尾结构化记录。dict 形态按
            ``{"provider", "model"}`` 读取（与 ``core/agent_runner/runner.py``
            收尾分支 context 同源）；缺省 None → model / provider 为 null
            （注册时形态）。
        logger: 可选日志器（``warning(component, message)`` 口径）；None 时
            静默容错。

    Returns:
        五键字典。任一输入不可得该键写 null 并 WARNING；本函数不抛出——
        调用方（注册 / 收尾路径）不因溯源观测失败被阻断。
    """

    def _warn(msg: str) -> None:
        if logger is not None:
            logger.warning("spec_provenance", msg)

    prov = empty_provenance()

    # model / provider：run 收尾结构化记录（非 dict 的 AgentRunResult 形态按
    # provider_used / model_used 兜底读取，与 finalize context 同一事实）。
    record = run_record
    if record is not None and not isinstance(record, dict):
        record = {
            "provider": getattr(record, "provider_used", None),
            "model": getattr(record, "model_used", None),
        }
    if isinstance(record, dict):
        provider = record.get("provider")
        model = record.get("model")
        if provider:
            prov["provider"] = str(provider)
        if model:
            prov["model"] = str(model)

    root = harness_root()

    # harness_commit：框架根 HEAD（daemon 启动早期拿不到 git → null + WARNING）
    try:
        head = _run_git(["rev-parse", "HEAD"], root)
    except (OSError, subprocess.TimeoutExpired) as e:
        head = None
        _warn(f"harness_commit 获取失败（git rev-parse 异常：{e}），写 null")
    if head is not None:
        commit = head.stdout.strip()
        if head.returncode == 0 and commit:
            prov["harness_commit"] = commit
        else:
            _warn(
                "harness_commit 获取失败（git rev-parse 非零退出或输出为空："
                f"{(head.stderr or '').strip()[:120]}），写 null"
            )

    # agents_sha：agents/*.md 按文件名排序 → 逐个 git hash-object → 聚合
    # sha256（拼接序 = 文件名排序序，聚合输入不含文件名，仅内容 blob 哈希）。
    agents_dir = root / "agents"
    try:
        md_files = sorted(p for p in agents_dir.glob("*.md") if p.is_file())
    except OSError as e:
        md_files = []
        _warn(f"agents 目录枚举失败（{agents_dir}）：{e}，agents_sha 写 null")
    if not md_files:
        _warn(f"agents/*.md 为空或目录不可枚举（{agents_dir}），agents_sha 写 null")
    else:
        try:
            hashed = _run_git(
                # 单次调用逐文件哈希（输出行序 = 实参序 = 文件名排序序），
                # 等价逐个 hash-object 而省 N-1 次进程拉起（注册路径热点）。
                ["hash-object", "--"] + [str(p) for p in md_files],
                root,
            )
        except (OSError, subprocess.TimeoutExpired) as e:
            hashed = None
            _warn(f"agents_sha 计算失败（git hash-object 异常：{e}），写 null")
        if hashed is not None:
            blob_shas = hashed.stdout.split()
            if (
                hashed.returncode == 0
                and len(blob_shas) == len(md_files)
                and all(len(s) == 40 for s in blob_shas)
            ):
                prov["agents_sha"] = hashlib.sha256(
                    "\n".join(blob_shas).encode("utf-8")
                ).hexdigest()
            else:
                _warn(
                    f"agents_sha 计算失败（git hash-object 非零退出或输出行数 "
                    f"{len(blob_shas)} != 文件数 {len(md_files)}），写 null"
                )

    # config_sha256：项目 .fenix/config.yaml 落盘内容哈希。文件缺失（从未写过
    # 配置的新项目 / 测试 fixture）是合法稳态而非异常 → 静默 null（逐次 WARNING
    # 会对每次注册刷噪，破坏「警告必有信号」的观测纪律）；其余 I/O 异常
    # （权限抖动等真读不动）才 WARNING。
    config_path = Path(project_root) / ".fenix" / "config.yaml"
    try:
        prov["config_sha256"] = hashlib.sha256(config_path.read_bytes()).hexdigest()
    except FileNotFoundError:
        pass
    except OSError as e:
        _warn(f"config_sha256 计算失败（{config_path} 不可读：{e}），写 null")

    return prov


# model / provider 刷新历史的载体键：随 provenance 子块内嵌持久化（STATE.md
# 往返经 _normalize_state_field_value JSON 化单源承载），下划线前缀标记内部
# 键——normalize_provenance 消费面（API / UI）按 PROVENANCE_FIELDS 白名单取
# 键，历史不外露。
PROVENANCE_HISTORY_FIELD = "_provenance_history"
# 刷新历史保留条数（design D3：最近 5 条，最后一次为准）。
PROVENANCE_HISTORY_LIMIT = 5


def refresh_from_run(provenance, run_record) -> dict:
    """run 收尾刷新 provenance 的 model / provider（tasks 1.2，design D3）。

    只更新 ``model`` / ``provider`` 两键（哈希键不随 run 变化，收尾不重算）；
    并维护 ``_provenance_history``：追加一条 ``{"provider", "model", "at"}``
    快照、裁剪到最近 ``PROVENANCE_HISTORY_LIMIT`` 条（最后一次为准）。

    ``provenance`` 就地更新并原样返回（便于链式调用）；``_provenance_history``
    缺失 / 非 list / STATE 往返后的 JSON 串形态均容错重建，不抛出。

    Args:
        provenance: 五键字典（注册时写入的形态；缺键按全 null 补齐）。
        run_record: 该 run 的收尾结构化记录（dict ``{"provider", "model"}``；
            AgentRunResult 形态按 provider_used / model_used 兜底读取）。
    """
    if not isinstance(provenance, dict):
        raise TypeError("provenance 必须为 dict（五键字典）")
    for key in PROVENANCE_FIELDS:
        provenance.setdefault(key, None)

    record = run_record
    if record is not None and not isinstance(record, dict):
        record = {
            "provider": getattr(record, "provider_used", None),
            "model": getattr(record, "model_used", None),
        }
    provider = None
    model = None
    if isinstance(record, dict):
        if record.get("provider"):
            provider = str(record["provider"])
        if record.get("model"):
            model = str(record["model"])
    provenance["provider"] = provider
    provenance["model"] = model

    history = provenance.get(PROVENANCE_HISTORY_FIELD)
    if isinstance(history, str):
        # STATE.md 往返后的 JSON 串形态（读侧对 _provenance_history 不做
        # 类型归一，此处消费点单源容错）
        try:
            history = json.loads(history)
        except (json.JSONDecodeError, ValueError, RecursionError):
            history = None
    if not isinstance(history, list):
        history = []
    history = list(history)
    history.append(
        {
            "provider": provider,
            "model": model,
            "at": datetime.now(timezone.utc).isoformat(),
        }
    )
    provenance[PROVENANCE_HISTORY_FIELD] = history[-PROVENANCE_HISTORY_LIMIT:]
    return provenance


# run 收尾刷新的车道集合（tasks 2.1「实现 / 验证 run 收尾路径调用
# refresh_from_run」）：实现车道（implementer / fast-track）+ 验证车道
# （tester 场景执行 / verifier 报告 / planner-judge 裁决）。planner-plan
# （测试场景规划）不在验收口径内，不刷新。
RUN_REFRESH_AGENT_TYPES = frozenset(
    {"implementer", "fast-track", "tester", "verifier", "planner-judge"}
)


def refresh_spec_entry(state_machine, spec_name: str, run_record, *, logger=None) -> bool:
    """把该 run 实际使用的 provider / model 刷回 STATE 条目 provenance（tasks 2.1）。

    读条目 → ``refresh_from_run`` → ``update_spec``（provenance 已入
    ``SERIALIZED_FIELDS`` 白名单，普通键写回不再触发 dropped 告警）。
    条目缺失 / 写失败 / 任何异常一律 fail-open 返回 False 并 WARNING——
    溯源观测不得打断 run 终态收割（与 cost 观测同款 fail-open 口径）。
    """
    try:
        entry = state_machine.read_all().get(spec_name)
        if not isinstance(entry, dict):
            return False
        current = entry.get("provenance")
        prov = normalize_provenance(current)
        if isinstance(current, dict):
            # 既有刷新历史沿用（normalize_provenance 产物不含内部键）
            prov[PROVENANCE_HISTORY_FIELD] = current.get(PROVENANCE_HISTORY_FIELD)
        refresh_from_run(prov, run_record)
        return bool(state_machine.update_spec(spec_name, {"provenance": prov}))
    except Exception as e:  # noqa: BLE001 — fail-open，不阻断 run 收尾
        if logger is not None:
            logger.warning(
                "spec_provenance",
                f"provenance run 收尾刷新失败 '{spec_name}'（fail-open）: "
                f"{type(e).__name__}: {e}",
            )
        return False
