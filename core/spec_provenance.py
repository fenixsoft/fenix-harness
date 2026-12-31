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
import subprocess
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
    缺失 / None / 非 dict（存量条目、STATE 往返损坏）→ 全 null 五键。
    """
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

    # config_sha256：项目 .fenix/config.yaml 落盘内容哈希（文件缺失/不可读 → null）
    config_path = Path(project_root) / ".fenix" / "config.yaml"
    try:
        prov["config_sha256"] = hashlib.sha256(config_path.read_bytes()).hexdigest()
    except OSError as e:
        _warn(f"config_sha256 计算失败（{config_path} 不可读：{e}），写 null")

    return prov
