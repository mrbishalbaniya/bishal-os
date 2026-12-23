#!/usr/bin/env python3
"""Sagarmatha AI Plus tests: RAG, web parser, vision, runner,
artifacts, prompts, profile, plugins. No network, no fake claims."""
import os, struct, sys, tempfile, zlib
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..",
                "build/config/includes.chroot/usr/lib/bishal-os"))
tmp = tempfile.mkdtemp()
os.environ["SAGARMATHA_AI_HOME"] = os.path.join(tmp, "data")
os.environ["HOME"] = tmp
import sagarmatha_ai as core
core.DATA_HOME = os.environ["SAGARMATHA_AI_HOME"]
import sagarmatha_ai_plus as plus


def test_rag_citations():
    d = os.path.join(tmp, "docs"); os.makedirs(d)
    open(os.path.join(d, "a.md"), "w").write(
        "# Sagarmatha\nMount Everest is 8848 metres.\n" * 3)
    open(os.path.join(d, "b.md"), "w").write(
        "# Food\nDal bhat is a Nepali meal.\n" * 3)
    out = plus.rag_index(d)
    assert out["files_indexed"] == 2 and out["chunks"] >= 2, out
    hits = plus.rag_search("Everest metres")
    assert hits and hits[0]["cite"] == 1
    assert hits[0]["source"].endswith("a.md") and "-" in hits[0]["lines"]
    ctx, h = plus.rag_context("dal bhat")
    assert "[1]" in ctx and "b.md" in ctx
    assert plus.rag_stats()["sources"] == 2


def test_web_off_by_default_and_parser():
    try:
        plus.web_search("nepal")
        assert False, "must refuse offline"
    except core.ToolError as e:
        assert "off by default" in str(e)
    page = ('<a class="result__a" href="//duckduckgo.com/l/?uddg='
            'https%3A%2F%2Fexample.com%2Fx">Example &amp; Title</a>'
            '<a class="result__snippet">A <b>snippet</b> here</a>')
    hits = plus.parse_ddg_html(page)
    assert hits == [{"cite": 1, "title": "Example & Title",
                     "url": "https://example.com/x",
                     "snippet": "A snippet here"}], hits


def _png(path, w, h):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    raw = b"".join(b"\x00" + b"\x00\x00\x00" * w for _ in range(h))
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
                           + chunk(b"IDAT", zlib.compress(raw))
                           + chunk(b"IEND", b""))


def test_vision_honest():
    p = os.path.join(tmp, "img.png"); _png(p, 7, 5)
    v = plus.vision(p)
    assert v["format"] == "png" and v["width"] == 7 and v["height"] == 5
    assert v["description"] is None and ("not downloaded" in v["note"]
            or "not installed" in v["note"])


def test_code_runner():
    try:
        plus.run_code("print(1)")
        assert False
    except core.ToolError:
        pass
    out = plus.run_code("print(6*7)", confirmed=True)
    assert out["rc"] == 0 and out["output"].strip() == "42"
    out = plus.run_code("import time; time.sleep(30)",
                        confirmed=True, timeout=2)
    assert out["rc"] is None and "timed out" in out["output"]


def test_artifacts_prompts_profile_plugins():
    a = plus.artifact_save("note", "# Hello", "md")
    assert os.path.isfile(a["path"]) and plus.artifact_list()
    assert "Devanagari" in plus.prompt_use("translate-ne", "hello")
    plus.prompt_add("mine", "Do X: {input}")
    assert plus.prompt_use("mine", "y") == "Do X: y"
    try:
        plus.prompt_add("bad", "no placeholder"); assert False
    except core.ToolError:
        pass
    plus.profile_set("language", "nepali")
    assert "language=nepali" in plus.profile_context()
    names = {p["name"] for p in plus.plugin_list()}
    assert "system-doctor" in names
    assert plus.plugin_set("system-doctor", False)["enabled"] is False
    try:
        plus._validate_plugin({"name": "evil", "tools": ["shell.run"]})
        assert False
    except core.ToolError:
        pass
    st = plus.plus_status()
    assert st["rag"]["sources"] >= 0 and "off by default" in st["web_search"]


if __name__ == "__main__":
    for name, fn in sorted(dict(globals()).items()):
        if name.startswith("test_"):
            fn(); print("PASS", name)
    print("ALL PASS")
