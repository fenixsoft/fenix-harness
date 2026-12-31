## Context

本 SPEC 是评测集程序（`/mnt/docker-nvme/root/fenix-sdlc-evolution/docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 full；依赖：无。执行时机：立即。

## Goals

- 每条 SPEC 可回答「谁、在什么条件下产出并验证」
- 哈希稳定：无关编辑不改 agents_sha；agents/*.md 或 config 变更必改对应哈希
- 不改状态机转移表、验证引擎、gates、预算

## Decisions

- D1 `agents_sha` = 对 `agents/*.md` 按文件名排序后的内容逐个 `git hash-object` 再聚合 sha256；不含 `.fenix/agents/` 项目附加段（附加段单独记 `project_agents_sha`，缺省 null）
- D2 `harness_commit` 取框架根 `git rev-parse HEAD`；`config_sha256` 取项目 `.fenix/config.yaml` 落盘内容哈希；`model` / `provider_routing` 取该 run 实际派发记录，注册时为 null
- D3 刷新时机：注册写一次；每次实现 / 验证 run 收尾用 run 实际值刷新 model / provider_routing（最后一次为准），并保留 `_provenance_history` 最近 5 条
- D4 展示与 API 一律 null → 「—」，禁止 0 伪装

## Risks

- 哈希计算在 daemon 启动早期拿不到 git → 失败写 null 并 WARNING，不阻断注册
- agents 目录大文件影响启动 → 只哈希 `agents/*.md`
