# 回归 cmd 双通道同灌 → 套件同进程双跑 → 第二遍次序污染误报

## 现象

2026-12-27 code-fix 批收尾回归（regression-1798397960）：19220 用例 7 failed，
全部失败位于会话后半段；逐用例核对 junit.xml 发现每个 nodeid 出现两次
（总条数 = 2×9610），7 例失败全在第二遍、第一遍全绿。本地单跑/翻倍单文件
重放多数无法复现，属次序依赖。

## 根因

`.fenix/verify.yaml` regression.cmd 同时声明两条目标注入通道：

```
python3 -m pytest ${FENIX_TEST_TARGETS:-tests/} -q --junit-xml=… #{test_targets}
```

`core/code_fix.py::_apply_test_targets` 替换内联哨兵（evo-add-regression-
empty-result-failclosed 2.2 起，哨兵 `#` 被吞、目标成为真实 pytest 实参），
`_with_test_targets_env` 同窗导出 env——env 形态缺省展开与内联实参把同一
目标集灌进 argv 两次 → pytest 同进程重复收集整套件。次放大器：第二遍
G0 失败形态两类：

1. 次序污染：进程级 memo/登记在第一遍已消耗（如 code_review._WARN_ONCE_KEYS
   的 stray-shard warn-once 键），第二遍同键被压制 → 断言空。
2. 堆积超时：万级测试后 GC/碎片放大本来就贴 10s 硬门的扫描用例
   （core/ 裸 rglob 扫进 core/dashboard/static/node_modules 3 万+目录）。

## 修复（effc15d50）

- verify.yaml 收单通道：cmd 只保留 `{test_targets}` 内联占位符，周期窗口
  （admin 定时回归等无替换入口）由 pytest.ini `testpaths = tests` 兜底收集。
- tests/helpers 新增 `iter_core_py_files`（os.walk 剪除 node_modules），四个
  静态守卫扫描（cancel_holdstate / freeze_stop / daemon_config_read_paths /
  integration_verify）统一换用，扫描从贴线降到 0.03–1.7s。
- TestShardPathsNearMissWarning.setUp 预清 stray-shard warn-once 键。

## 防回归口径

- 回归 cmd 声明测试集注入 MUST 单通道：引用 `{test_targets}` 内联占位符的
  cmd 不得再引用 FENIX_TEST_TARGETS env（反之亦然）；config.template.yaml
  样例 cmd 同样双通道同引，框架层若要根治可在 `_apply_test_targets` 检测
  env 引用时放弃内联替换（未做，留框架侧裁量）。
- 静态守卫类测试枚举 core/ 一律走 `iter_core_py_files`，禁止裸 rglob。
- 进程级 warn-once memo 类（_WARN_ONCE_KEYS 范式）测试在 setUp 预清本类键。
