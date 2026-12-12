"""Run: python3 tests/test_build_board.py"""
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "ops_board"))
import build_board as b
import canvas_check as cc

T = date(2026, 1, 15)

# parsers
assert b.next_date("2026-01-20", T) == date(2026, 1, 20)
assert b.next_date("**Feb 1**", T) == date(2026, 2, 1)
assert b.next_date("Jan 10", T) == date(2027, 1, 10)  # yearless past date rolls forward
assert b.next_date("soon", T) is None
rows = b.md_table("intro\n\n| A | B |\n|---|---|\n| 1 | **2** |\n")
assert rows == [{"A": "1", "B": "**2**"}]
up = b.upcoming("| Date | Item |\n|---|---|\n| Jan 10 | past |\n| Jan 17 | soon |\n| 2026-03-01 | later |\n", T)
assert [i for _, i in up] == ["soon", "later"], up

# demo config builds a full board
cfg = b.load_config(ROOT / "config.example.toml")
page = b.build(cfg, T)
assert "$412.50" in page and "6 orders" in page
assert "> > 3\n" in page                        # 3 applications
assert "2 trades" in page
assert "Renew domain" in page and "⚠️ **Due soon**" in page
assert "> > 2\n" in page                        # 2 study days with #study since Jan 5
assert "not checked" not in page

# unreadable sources say "not checked", never a fake zero
bad = dict(cfg, vault="/nonexistent", journal="/nonexistent.md", store="/nonexistent.json")
page = b.build(bad, T)
assert page.count("not checked") >= 4 and "0 trades" not in page and "$0.00" not in page

# red cards always carry an icon + label (status is never color alone)
for block in b.build(cfg, T).split("> > [!card-red]")[1:]:
    assert "⚠️" in block.split("\n>\n")[0]

# canvas validator
try:
    cc.validate({"nodes": [{"id": "x", "type": "text", "x": 0, "y": 0, "width": 1, "height": 1, "text": "a"}]}); raise SystemExit("missed bad id")
except AssertionError:
    pass
print("all tests passed")
