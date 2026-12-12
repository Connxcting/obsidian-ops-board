"""Build an Obsidian "Ops Board" dashboard note from your own notes and data.

Run:  python3 ops_board/build_board.py [config.toml]
Every number comes from a file or URL named in the config. Anything that can't be
read shows "not checked" instead of a fake zero.
"""
import json
import re
import sys
import tomllib
import urllib.request
from datetime import date, datetime
from pathlib import Path

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
NC = "not checked"


# ---------- parsers ----------
def md_table(text: str) -> list[dict]:
    """First pipe table in the text, as a list of {header: cell} dicts."""
    lines = text.splitlines()
    for i, line in enumerate(lines[:-1]):
        if line.strip().startswith("|") and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1]):
            head = [c.strip() for c in line.strip().strip("|").split("|")]
            rows = []
            for row in lines[i + 2:]:
                if not row.strip().startswith("|"):
                    break
                cells = [c.strip() for c in row.strip().strip("|").split("|")]
                rows.append(dict(zip(head, cells + [""] * (len(head) - len(cells)))))
            return rows
    return []


def clean(s: str) -> str:
    return s.replace("**", "").replace("~~", "").strip()


def next_date(s: str, today: date):
    """'2026-12-16', '~2026-12-16', 'Dec 15', '**Feb 1**', 'Jan 5, 5 PM' -> date; yearless dates roll to the next upcoming one."""
    s = clean(s)
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return date(*map(int, m.groups()))
    m = re.match(r"([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2})\b", s)
    if not m or m.group(1).lower() not in MONTHS:
        return None
    d = date(today.year, MONTHS[m.group(1).lower()], int(m.group(2)))
    return d if d >= today else d.replace(year=today.year + 1)


def upcoming(text: str, today: date) -> list[tuple]:
    """(date, item) from the first table: column 1 = date, column 2 = item. Sorted, past ones dropped."""
    out = []
    for r in md_table(text):
        cells = list(r.values())
        if len(cells) < 2:
            continue
        raw = clean(cells[0])
        d = next_date(raw, today)
        # a yearless date that rolled a whole year ahead is a past deadline, not a future one
        if d and not re.search(r"\d{4}", raw) and (d - today).days > 300:
            continue
        if d:
            out.append((d, clean(cells[1])))
    return sorted(out)


def apps_summary(rows: list[dict], today: date) -> dict:
    ups = [d for d in (next_date(r.get("Follow up", ""), today) for r in rows) if d and d >= today]
    return {"total": len(rows),
            "applied": sum(1 for r in rows if r.get("Status", "").lower() == "applied"),
            "next_followup": min(ups) if ups else None}


def week_top3(text: str) -> tuple[str, list[str]]:
    """Title and first 3 numbered lines of the first callout in a note."""
    m = re.search(r"^> \[!\w+\]-?\s*(.*)$((?:\n>.*)*)", text, re.M)
    if not m:
        return "", []
    items = [re.sub(r"^>\s*\d+\.\s*", "", l) for l in m.group(2).splitlines() if re.match(r"^>\s*\d+\.", l)]
    return m.group(1).strip(), items[:3]


# ---------- sources ----------
def read(p):
    """File text, or None if it can't be read (so callers show "not checked", not zero)."""
    try:
        return Path(p).read_text(encoding="utf-8")
    except (OSError, TypeError):
        return None


def load_json(src):
    """JSON from an http(s) URL or a local file path; None on any failure."""
    if not src:
        return None
    try:
        if str(src).startswith(("http://", "https://")):
            with urllib.request.urlopen(src, timeout=8) as r:
                return json.load(r)
        return json.loads(Path(src).read_text(encoding="utf-8"))
    except Exception:
        return None


def study_days(daily: Path, keyword: str, start: date, today: date) -> int:
    """Daily notes (named YYYY-MM-DD) from start to today that mention the keyword."""
    n = 0
    for f in daily.glob("*.md"):
        d = next_date(f.stem, today)
        if d and start <= d <= today and keyword in (read(f) or ""):
            n += 1
    return n


# ---------- page ----------
def tile(color: str, label: str, big: str, small: str) -> str:
    return f"> > [!tile-{color}] {label}\n> > {big}\n> >\n> > {small}\n>"


def card(color: str, title: str, lines: list[str]) -> str:
    return "\n".join([f"> > [!card-{color}] {title}"] + [f"> > {l}" for l in lines]) + "\n>"


def board(name: str, cards: list[str], empty: str) -> str:
    return f"## {name}\n> [!cards]\n" + ("\n".join(cards).rstrip(">\n") if cards else f"> {empty}")


def build(cfg: dict, today: date) -> str:
    vault = Path(cfg["vault"])
    note = lambda key: read(vault / cfg["notes"][key]) if cfg.get("notes", {}).get(key) else None
    apps_txt, dl_txt, focus_txt = note("applications"), note("deadlines"), note("focus")
    journal_txt = read(cfg.get("journal"))
    st = load_json(cfg.get("store"))
    study = cfg.get("study", {})

    apps_rows = md_table(apps_txt or "")
    apps = apps_summary(apps_rows, today)
    deadlines = upcoming(dl_txt or "", today)
    trades = [r for r in md_table(journal_txt or "") if any(v for v in r.values())]
    focus_title, focus = week_top3(focus_txt or "")

    store_big, store_small = (f"${st.get('revenue_7d', 0):,.2f}", f"{len(st.get('orders', []))} orders · {len(st.get('products', []))} products live") if st else (NC, "store data can't be read")
    fu = apps["next_followup"]
    apps_big, apps_small = (str(apps["total"]), f"{apps['applied']} waiting" + (f" · next follow-up {fu:%b %d}" if fu else "")) if apps_txt is not None else (NC, "applications note can't be read")
    trades_big, trades_small = (f"{len(trades)} trades", "logged in journal") if journal_txt is not None else (NC, "journal can't be read")
    if study.get("start"):
        start = study["start"]
        ap_big, ap_small = (f"{(start - today).days} days", f"until {study.get('name', 'study')} starts ({start:%b %d})") if today < start else \
            (str(study_days(vault / study.get("daily_folder", "Daily"), study.get("keyword", ""), start, today)), "study days in daily notes")
    else:
        ap_big, ap_small = NC, "no study plan in config"
    dl_big, dl_small = (f"{(deadlines[0][0] - today).days} days", f"{deadlines[0][1]} · {deadlines[0][0]:%b %d}") if deadlines else ((NC, "deadlines note can't be read") if dl_txt is None else ("none", "no upcoming deadlines"))

    tiles = "\n".join([
        "> [!tiles]",
        tile("peach", "🛒 Store · last 7 days", store_big, store_small),
        tile("blue", "💼 Job applications", apps_big, apps_small),
        tile("green", "📈 Trading journal", trades_big, trades_small),
        tile("mauve", f"📚 {study.get('name', 'Study')}", ap_big, ap_small),
        tile("yellow", "⏰ Next deadline", dl_big, dl_small),
    ]).rstrip(">\n")

    job_cards = [card("blue", clean(r.get("Job", "?")),  # color = area; status is text, not color
                      [f"**{clean(r.get('Employer', ''))}** · {r.get('Pay', '') or 'pay n/a'}",
                       f"{clean(r.get('Status', ''))} · follow up {clean(r.get('Follow up', '')) or '-'}"]) for r in apps_rows[:6]]
    dl_cards = [card("red", item, [f"⚠️ **Due soon** · {d:%a %b %d} · {(d - today).days} days"]) if (d - today).days <= 7
                else card("gray", item, [f"**{d:%a %b %d}** · {(d - today).days} days"]) for d, item in deadlines[:6]]  # red = status, always with icon + label
    prod_cards = [card("green", p.get("title", "?"), [f"${p.get('price')} · cost ${p.get('cost')}", p.get("status", "")])
                  for p in (st or {}).get("products", [])[:6]]

    focus_md = "\n".join(f"> {i}. {w}" for i, w in enumerate(focus, 1)) or "> Nothing listed."
    return f"""---
tags: [dashboard]
cssclasses: [ops]
---
# ⚡ Ops Board

updated **{datetime.now():%a %b %d, %I:%M %p}**

{tiles}

> [!week] Focus · {focus_title or "from your focus note"}
{focus_md}

{board("💼 Job pipeline", job_cards, "No applications yet." if apps_txt is not None else "Applications " + NC + ".")}

{board("⏰ Deadlines", dl_cards, "No upcoming deadlines." if dl_txt is not None else "Deadlines " + NC + ".")}

{board("🛒 Store products", prod_cards, "Store data " + NC + ".")}

---
*Generated by obsidian-ops-board. Edits here are overwritten; change your source notes instead.*
"""


def load_config(path: Path) -> dict:
    cfg = tomllib.loads(path.read_text(encoding="utf-8"))
    assert "vault" in cfg and "output" in cfg, f"{path}: set 'vault' and 'output' (see config.example.toml)"
    base = path.resolve().parent  # relative paths are relative to the config file
    for key in ("vault", "journal", "store"):
        v = cfg.get(key)
        if v and not str(v).startswith(("http://", "https://")) and not Path(v).is_absolute():
            cfg[key] = str(base / v)
    return cfg


def main():
    import canvas_check
    cfg = load_config(Path(sys.argv[1] if len(sys.argv) > 1 else "config.toml"))
    for c in cfg.get("canvases", []):  # fail loudly on a malformed canvas instead of leaving it broken
        canvas_check.validate(json.loads((Path(cfg["vault"]) / c).read_text(encoding="utf-8")))
    out = Path(cfg["vault"]) / cfg["output"]
    out.write_text(build(cfg, date.today()), encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent))
    main()
