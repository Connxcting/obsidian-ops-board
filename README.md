# obsidian-ops-board

A Python script that turns your Obsidian notes into a dark dashboard note: tiles for the numbers you check every morning, and card boards for job applications, deadlines and store products.

![Ops Board built from the demo data](docs/screenshot.png)

Every number comes from a file or URL you name in the config. If a source can't be read, the tile says "not checked" instead of showing a zero that looks real.

## What it shows

| Tile | Source |
|---|---|
| Store, last 7 days | JSON file or URL with `revenue_7d`, `orders`, `products` |
| Job applications | a table in a note: Job, Employer, Pay, Status, Follow up |
| Trading journal | rows in a markdown table |
| Study | daily notes (`YYYY-MM-DD.md`) that contain a keyword, counted from a start date |
| Next deadline | a table in a note: Date, Item. Dates like `Jan 17` or `2026-01-17` both work |

The focus box shows the first numbered callout from a note you pick.

## Try it with the demo data

Needs Python 3.11 or newer. No packages to install.

```bash
git clone https://github.com/Connxcting/obsidian-ops-board
cd obsidian-ops-board
python3 ops_board/build_board.py config.example.toml   # writes demo/vault/Ops Board.md
python3 tests/test_build_board.py
```

## Use it on your vault

1. Copy `config.example.toml` to `config.toml` and set `vault` and the note paths. `config.toml` is git-ignored.
2. Copy `snippets/ops-board.css` into your vault's `.obsidian/snippets/` folder and turn it on under Settings, Appearance, CSS snippets.
3. Run `python3 ops_board/build_board.py`.
4. Optional: run it every morning with cron, for example `35 6 * * * cd /path/to/obsidian-ops-board && python3 ops_board/build_board.py`.
5. Optional: set the Homepage community plugin to open `Ops Board.md` on startup.

The output note is overwritten on every run, so edit your source notes, not the board.

## How it's built

- `ops_board/build_board.py` reads the sources and writes the note. The tiles and cards are nested Obsidian callouts (`[!tile-blue]`, `[!card-red]`), and the CSS snippet lays them out as a grid.
- Red cards always carry a ⚠️ and the words "Due soon", so urgency isn't shown by color alone.
- `ops_board/canvas_check.py` validates JSON Canvas files (ids, edges, sides, colors) if you list any under `canvases`.
- The colors are Catppuccin Mocha.

## License

MIT
