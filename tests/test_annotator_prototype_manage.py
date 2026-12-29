# -*- coding: utf-8 -*-
"""annotator.js 原型模式批注管理回归（真浏览器端到端，dashboard 路由直连）。

背景（2026-12-28 why 页原型批注会话）：fenix-prototype 原型模式下
1) 「已提交意见」是本会话内存态列表，条目没有「编辑」「删除」；
2) 只能点选带 data-proto-id 的区块，未打锚的 DOM 一律报「该区域没有
   data-proto-id 锚」。fenix-ui-debug 两者都支持，而两种模式共用同一个
   annotator.js，只是原型模式分支把能力削掉了。统一后本文件钉死：

  selector  —— 未打锚元素可点选，按 CSS selector 寻址落盘
               （anchor_kind=css-selector，selector 另记），提交后列表来自
               服务器 GET、条目带「编辑」「删除」；编辑按 id 只重写 text，
               删除按 id 删单条，feedback.json 同步
  anchored  —— 带锚块内点选仍解析到最近带锚祖先（anchor_kind=proto-id），
               selector 记到块内具体元素

Playwright / Chromium 缺失时整文件 skip；浏览器与夹具服务器在模块内各复用
一个实例（仓级单用例 10s 硬门，逐用例启动浏览器会撞线）。
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from conftest import Registry, _TestServer, make_project

REPO_ROOT = Path(__file__).resolve().parents[1]
ANNOTATOR_JS = REPO_ROOT / "skills" / "fenix-prototype" / "assets" / "annotator.js"

PAGE = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>proto-manage</title>
<style>body{margin:0;font:16px sans-serif}
#anchored{padding:40px;margin:20px;border:1px solid #333}
#free{padding:40px;margin:20px}</style></head>
<body><main>
<section id="anchored" data-proto-id="demo-hero"><h1>带锚区块</h1></section>
<p id="free">没有锚的段落</p>
</main>
<script src="annotator.js" defer></script>
</body></html>"""


def _make_server(tmp_path: Path) -> tuple[Path, _TestServer]:
    proot = make_project(tmp_path)
    proto = proot / ".fenix" / "prototypes" / "spec-x"
    proto.mkdir(parents=True)
    (proto / "index.html").write_text(PAGE, encoding="utf-8")
    shutil.copyfile(ANNOTATOR_JS, proto / "annotator.js")
    (proto / "feedback.json").write_text("[]", encoding="utf-8")
    cfg = tmp_path / "dashboard.yaml"
    reg = Registry(config_path=cfg)
    reg.save({"port": 8787, "projects": [{"name": "proj-a", "path": str(proot)}],
              "scan_dirs": []})
    return proot, _TestServer(reg, tmp_path)


@pytest.fixture(scope="module")
def manage_srv(tmp_path_factory):
    pytest.importorskip("playwright.sync_api", reason="Playwright 未安装，跳过浏览器回归")
    if not ANNOTATOR_JS.is_file():
        pytest.skip("annotator.js 资产缺失")
    proot, srv = _make_server(tmp_path_factory.mktemp("proto-manage"))
    yield proot, srv
    srv.stop()


@pytest.fixture(scope="module")
def chromium():
    from playwright import sync_api
    manager = sync_api.sync_playwright().start()
    browser = manager.chromium.launch()
    yield browser
    browser.close()
    manager.stop()


def _fb_file(proot: Path) -> Path:
    return proot / ".fenix" / "prototypes" / "spec-x" / "feedback.json"


def _entries(proot: Path) -> list:
    return json.loads(_fb_file(proot).read_text(encoding="utf-8"))


def _open_annotate_mode(page, srv, round_: int = 1):
    page.on("dialog", lambda d: d.accept())  # 删除确认框自动接受
    page.goto(f"http://127.0.0.1:{srv.port}/proto/proj-a/spec-x/?proto_round={round_}",
              wait_until="networkidle")
    # 面板默认浏览模式；按钮文案 = 点一下可切到的模式
    page.locator(".fpa-mode", has_text="批注模式").click()
    page.locator(".fpa-mode", has_text="浏览模式").wait_for()


@pytest.mark.skipif(not ANNOTATOR_JS.is_file(), reason="annotator.js 资产缺失")
def test_unanchored_element_submitted_by_selector_then_edited_and_deleted(
        manage_srv, chromium):
    proot, srv = manage_srv
    page = chromium.new_page()
    _open_annotate_mode(page, srv)
    # 未打锚元素可点选：目标行显示 CSS selector，而不是「该区域没有锚」
    page.locator("#free").click()
    page.locator(".fpa-target", has_text="当前选择：#free").wait_for()
    assert "没有 data-proto-id 锚" not in page.locator(".fpa-status").inner_text()
    # 提交 → 列表来自服务器，条目带编辑/删除
    page.locator(".fpa-panel textarea").fill("这段没锚也能批")
    page.locator(".fpa-submit").click()
    page.locator(".fpa-item", has_text="这段没锚也能批").wait_for()
    page.locator(".fpa-item .fpa-item-btn", has_text="编辑").wait_for()
    page.locator(".fpa-item .fpa-item-btn", has_text="删除").wait_for()
    entry = _entries(proot)[0]
    assert entry["anchor"] == "#free" and entry["anchor_kind"] == "css-selector"
    assert entry["selector"] == "#free" and entry["round"] == 1
    assert entry["page"].endswith("?proto_round=1")
    assert isinstance(entry["id"], str) and entry["id"]
    # 编辑：按 id 只重写 text，锚点不动
    page.locator(".fpa-item-btn", has_text="编辑").click()
    assert page.locator(".fpa-panel textarea").input_value() == "这段没锚也能批"
    page.locator(".fpa-panel textarea").fill("改过了")
    page.locator(".fpa-submit", has_text="更新批注").click()
    page.locator(".fpa-item", has_text="改过了").wait_for()
    page.locator(".fpa-item", has_text="已编辑").wait_for()
    entry = _entries(proot)[0]
    assert entry["text"] == "改过了" and entry["anchor"] == "#free" and entry.get("edited")
    # 删除：确认后列表清空，落盘同步
    page.locator(".fpa-item-btn", has_text="删除").click()
    page.locator(".fpa-empty").wait_for()
    assert _entries(proot) == []
    page.close()


@pytest.mark.skipif(not ANNOTATOR_JS.is_file(), reason="annotator.js 资产缺失")
def test_click_inside_anchored_block_resolves_to_anchor(manage_srv, chromium):
    proot, srv = manage_srv
    page = chromium.new_page()
    _open_annotate_mode(page, srv)
    # 点的是块内未打锚的 h1，解析到最近的带锚祖先 demo-hero
    page.locator("#anchored h1").click()
    page.locator(".fpa-target", has_text="当前选择锚：demo-hero").wait_for()
    page.locator(".fpa-panel textarea").fill("整个区块的意见")
    page.locator(".fpa-submit").click()
    page.locator(".fpa-item", has_text="整个区块的意见").wait_for()
    entry = _entries(proot)[0]
    assert entry["anchor"] == "demo-hero" and entry["anchor_kind"] == "proto-id"
    # selector 仍记到块内具体元素，供 agent 精确定位
    assert entry["selector"].startswith("#anchored")
    # 每轮从干净开始：同轮刷新后列表由服务器加载（含该轮条目）；
    # 换到下一轮后列表为空，历史条目仍在 feedback.json（由 proto_serve 归档）
    page.reload(wait_until="networkidle")
    page.locator(".fpa-item", has_text="整个区块的意见").wait_for()
    page.goto(f"http://127.0.0.1:{srv.port}/proto/proj-a/spec-x/?proto_round=2",
              wait_until="networkidle")
    page.locator(".fpa-empty").wait_for()
    assert _entries(proot)[0]["text"] == "整个区块的意见"
    page.close()
