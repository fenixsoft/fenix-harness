## Context

本 SPEC 是评测集程序（`/mnt/docker-nvme/root/fenix-sdlc-evolution/docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 full；依赖：无。执行时机：立即。

## Goals

- 每条 SPEC 可回答「谁、在什么条件下产出并验证」
- 哈希稳定：无关编辑不改 agents_sha；agents/*.md 或 config 变更必改对应哈希
- 不改状态机转移表、验证引擎、gates、预算

## Decisions

- D1 `agents_sha` = 对 `agents/*.md` 按文件名排序后的内容逐个 `git hash-object` 再聚合 sha256；不含 `.fenix/agents/` 项目附加段（附加段单独记 `project_agents_sha`，缺省 null）
- D2 `harness_commit` 取框架根 `git rev-parse HEAD`；`config_sha256` 取项目 `.fenix/config.yaml` 落盘内容哈希；`model` / `provider` 取该 run 实际使用的模型与 provider 名，来源为 agent_runner run 收尾的结构化记录（`core/agent_runner/runner.py` 收尾分支的 `{"provider", "model"}` context，与 cost 观测同源），注册时为 null
- D3 刷新时机：注册写一次；每次实现 / 验证 run 收尾用 run 实际值刷新 model / provider_routing（最后一次为准），并保留 `_provenance_history` 最近 5 条
- D4 展示与 API 一律 null → 「—」，禁止 0 伪装
- D5 STATE 落盘形态：`provenance` 为普通键，必须扩展 `StateParser.SERIALIZED_FIELDS` 固定字段表方可随 STATE.md 全量回写持久化（白名单外普通键会被 serialize 静默丢弃，见 `add_spec` 白名单显性化先例）；嵌套 dict 值由固定字段循环复用 `_normalize_state_field_value` JSON 化归一承载（与 `_` 前缀键同口径）；读侧容错见 tasks 2.2

## Risks

- 哈希计算在 daemon 启动早期拿不到 git → 失败写 null 并 WARNING，不阻断注册
- agents 目录大文件影响启动 → 只哈希 `agents/*.md`
