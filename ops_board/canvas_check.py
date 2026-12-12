"""Validate and normalize a JSON Canvas file per the obsidian json-canvas skill.
normalize(): gives every node/edge a unique 16-char hex id (keeps edges pointing at the same nodes).
validate(): raises AssertionError with a fix-it message on the first problem."""
import json
import re
import secrets
from pathlib import Path

HEX16 = re.compile(r"^[0-9a-f]{16}$")
SIDES, ENDS, TYPES = {"top", "right", "bottom", "left"}, {"none", "arrow"}, {"text", "file", "link", "group"}
NEED = {"text": "text", "file": "file", "link": "url"}


def validate(c: dict) -> None:
    ids = [n["id"] for n in c.get("nodes", [])] + [e["id"] for e in c.get("edges", [])]
    assert len(ids) == len(set(ids)), "duplicate canvas ids: give each node and edge its own id"
    for i in ids:
        assert HEX16.match(i), f"canvas id {i!r} is not 16-char hex: run normalize()"
    nodes = {n["id"] for n in c.get("nodes", [])}
    for n in c.get("nodes", []):
        assert n.get("type") in TYPES, f"node {n['id']}: type must be one of {TYPES}"
        assert all(isinstance(n.get(k), int) for k in ("x", "y", "width", "height")), f"node {n['id']}: x/y/width/height must be integers"
        k = NEED.get(n["type"])
        assert not k or n.get(k), f"node {n['id']}: {n['type']} node needs '{k}'"
        col = n.get("color")
        assert col is None or col in "123456" and len(col) == 1 or re.match(r"^#[0-9a-fA-F]{6}$", col), f"node {n['id']}: color must be '1'-'6' or #RRGGBB"
    for e in c.get("edges", []):
        assert e["fromNode"] in nodes and e["toNode"] in nodes, f"edge {e['id']} points at a node that doesn't exist"
        assert e.get("fromSide", "top") in SIDES and e.get("toSide", "top") in SIDES, f"edge {e['id']}: side must be top/right/bottom/left"
        assert e.get("fromEnd", "none") in ENDS and e.get("toEnd", "arrow") in ENDS, f"edge {e['id']}: end must be none/arrow"


def normalize(c: dict) -> dict:
    remap = {n["id"]: (n["id"] if HEX16.match(n["id"]) else secrets.token_hex(8)) for n in c.get("nodes", [])}
    for n in c.get("nodes", []):
        n["id"] = remap[n["id"]]
    for e in c.get("edges", []):
        e["fromNode"], e["toNode"] = remap[e["fromNode"]], remap[e["toNode"]]
        if not HEX16.match(e["id"]):
            e["id"] = secrets.token_hex(8)
    return c


if __name__ == "__main__":
    import sys
    p = Path(sys.argv[1])
    c = normalize(json.loads(p.read_text(encoding="utf-8")))
    validate(c)
    p.write_text(json.dumps(c, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"canvas ok: {len(c['nodes'])} nodes, {len(c['edges'])} edges")
