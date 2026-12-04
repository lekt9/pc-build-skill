# PC Build Skill: best-value PC builds in seconds

Research a PC on Reddit, then price a best-value build across Singapore shops. Once each shop has been learned, Dynacore answers in about 0.3 s, Reddit in about 0.6 s, Amazon.sg in about 1 s, and Carousell in 3–5 s. Those calls run side by side, so the fan-out waits on the slowest shop, about 4 seconds in the recorded snapshot, not the sum.

Pick a use case (`general`, Overwatch / esports 1080p 240Hz, or 1440p high-fps) and a budget in SGD. The result is a parts table with the shop, the price, and whether the part is new or used. Case and cooler are left out.

```sh
python3 -m pcbuild demo
python3 -m pcbuild build --profile overwatch --budget 4000
```

## How it works

Unbrowse is the engine. It learns each shop's own request once, then replays that route as a direct call. Dynacore, Amazon.sg, and Carousell are those routes. Reddit is learned from each subreddit's HTML search page (`/r/buildapc/search/?q=…`), not `/search.json`, which opened the node's browser. Infinity and Fuwell at Sim Lim Square publish PDF price lists. Unbrowse refuses those URLs because they are files, not pages or routes; the harness then downloads the published file and reads it with `pdftotext -layout`.

The harness speaks to the local node with `unb mcp --agent first` (stdio JSON-RPC). The first visit to a site is one call at a time. Later visits go out together, up to 100 pages in one batch.

Powered by Unbrowse (unbrowse.ai).

## Install

Python 3.10 or newer. The harness uses the standard library.

Unbrowse (Node 20.3+), then a one-time grant so `unb mcp --agent first` can sign calls. The grant never prints the token.

```sh
npm install -g unbrowse
unbrowse start
unb grant first
```

The desktop app does the same job: open it, leave the node on `http://127.0.0.1:7788`, and approve the agent from the Agents screen. Downloads are on the [Unbrowse releases](https://github.com/unbrowse-ai/unbrowse/releases).

`pdftotext` comes from poppler. The Sim Lim lists are PDFs, not Unbrowse routes. Put `pdftotext` on `PATH`, or install poppler into `.deps` at the repo root (that folder is gitignored; do not commit the binary). The harness also checks `.deps/bin/pdftotext` and the `PDFTOTEXT` environment variable.

```sh
# Debian / Ubuntu
sudo apt install poppler-utils

# macOS, user-local conda-forge prefix (example)
# micromamba create -y -p .deps -c conda-forge poppler
```

## Quickstart

From this repo:

```sh
python3 -m pcbuild learn
python3 -m pcbuild research "7800X3D esports 1080p"
python3 -m pcbuild price "RTX 5070"
python3 -m pcbuild build --profile overwatch --budget 4000
```

`--json` switches the printout to JSON. `--dry-run` prints the `unbrowse_do` calls (goals, URLs, `fields`, `pages`) and does not start the node.

`learn` walks each site once, one call at a time, and records it in `.pcbuild/learned.json`. Later commands send warm URLs together in one `pages` batch (at most 100). A site that is not learned yet is still fetched alone before it joins a batch.

Profiles are `general`, `esports-1080p` (`overwatch`, `esports`, `1080p`), and `1440p-high-fps` (`1440p`). The budget is SGD. For an Overwatch / esports demo with a new RTX 5070, use S$4,000; a live run on 4 Dec 2026 totalled about S$3,751 and would show as over a S$3,000 budget.

## Demo

No node required. This replays the recorded snapshot and prints the warm-route times from the working notes (Dynacore about 0.3 s, Reddit about 0.6 s, Amazon.sg about 1 s, Carousell 3–5 s). Side by side, a batch waits on the slowest page, not the sum.

```sh
python3 -m pcbuild demo
python3 -m pcbuild price "RTX 5070" --fixture fixtures/example-2026-12-03
python3 -m pcbuild learn --dry-run
```

`learn --dry-run` is the sequential plan: one URL per call, no `pages` array. `price --dry-run` reads `.pcbuild/learned.json`. With those shops recorded, the plan is one `pages` batch for Dynacore, Amazon.sg, and Carousell, then Infinity and Fuwell as their own calls. With an empty state file, the three shops are learned one at a time first.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

The tests parse the fixture files and a fake MCP process. They do not open a socket.

## Layout

```
SKILL.md                 agent workflow
pcbuild/                 harness (python3 -m pcbuild)
  mcp.py                 unb mcp stdio client
  engine.py              learn, then pages batches
  adapters.py            dynacore, amazon_sg, carousell, reddit, sim lim lists
  pdftext.py             pdftotext -layout
  select.py              profile and budget
fixtures/example-2026-12-03/
tests/
```

## Honesty

- **Dynacore** prices are the Shopify `suggest.json` number.
- **Amazon.sg** is parsed from search text. The line can be sponsored, a third-party seller, or a used offer. Rows are marked uncertain.
- **Carousell** is a marketplace. A listing can be stale, mislabelled, or a different card. Confirm it with the seller.
- **Infinity and Fuwell** are published PDF price lists, fetched as files after Unbrowse refuses the URL, then read with `pdftotext -layout`. Cells are split on wide gaps. A price glued to the next title from the previous column is ignored. One figure in a cell (or the next cell) is still a guess about the column. Several figures, or the word Ask, are not turned into a price. Read the list date and confirm with the shop.
- **Reddit** often comes back as titles only, from the HTML search page. Those are signals about the discussion, not reviews.
- **Laptops, prebuilts, mini PCs, and SODIMM kits** are not treated as discrete desktop parts.
- Routes are the fast, repeatable calls. The PDF lists are documents. The harness says which is which.
- Prices move daily.

Shops that did not return usable prices in the working notes are not called: Newegg, Lazada, Challenger, Shopee.

## Example from 3 Dec 2026

This is the output of `python3 -m pcbuild demo` against `fixtures/example-2026-12-03`. It is an illustrative snapshot packaged on 3 Dec 2026, using the reference skill's recorded prices. The sample Infinity list is dated 11/28/2026 and the Fuwell line is dated 28/11/2026. The Reddit permalink is a fixture path, not a live thread. Re-run `build` on a live node before buying.

```
# Example from 3 Dec 2026

Illustrative snapshot packaged on 3 Dec 2026. Figures are the reference skill's recorded prices. The sample Infinity list date in the fixture text is 11/28/2026 and the Fuwell line is dated 28/11/2026. Re-run against a live Unbrowse node before buying.

# Overwatch / esports 1080p 240Hz

Budget S$3,000. Prices in SGD. Case and cooler are omitted.

| Part | Pick | Price (S$) | Source | New/used |
| --- | --- | ---: | --- | --- |
| CPU | AMD Ryzen 7 7800X3D | 420 | Dynacore | new |
| Motherboard | ASUS TUF Gaming B650-E WIFI | 289 | Dynacore | new |
| RAM | Corsair Vengeance RGB RS 32GB DDR5-6000 CL36 | 659 | Infinity | new |
| SSD | Kioxia Exceria Basic 1TB | 269 | Dynacore | new |
| PSU | MSI MAG A850GL 850W | 169 | Dynacore | new |
| GPU | RTX 5070 12GB | 1,098 | Carousell | used |

Table total: S$2,904.
Total with the cheapest used GPU (RTX 5070 12GB, Carousell): S$2,904. Within the S$3,000 budget.
Total with the cheapest new GPU (ASUS TUF Gaming GeForce RTX 5070 12GB, Amazon.sg): S$3,087. S$87 over the S$3,000 budget.

## Line notes

- CPU: Shopify suggest.json price.
- Motherboard: Shopify suggest.json price.
- RAM: Infinity price list dated 11/28/2026; one figure in this cell, confirm the column with the shop.
- SSD: Shopify suggest.json price.
- PSU: Shopify suggest.json price.
- GPU: Carousell listing; confirm the seller, condition, and that the price is live.

## Also seen

### ram

- Team T-Create Expert 32GB DDR5-6000 CL30 — S$709 — Infinity — new. Confirm before using this figure.
- KingBank KRRB RGB 32GB DDR5-6000 CL30 — S$759 — Infinity — new. Confirm before using this figure.
- Corsair Vengeance RGB 32GB DDR5-6000 CL30 — S$920 — Dynacore — new.
- G.Skill Flare X5 32GB DDR5-6000 CL30 — S$965 — Infinity — new. Confirm before using this figure.

### gpu

- RTX 5070 — S$1,150 — Amazon.sg — used. Confirm before using this figure.
- ASUS TUF Gaming GeForce RTX 5070 12GB — S$1,281 — Amazon.sg — new. Confirm before using this figure.
- Sapphire Pulse RX 9070 XT — S$1,588 — Dynacore — new.

## Reddit

- 7800X3D still the esports pick vs 9800X3D? (120)
  https://www.reddit.com/r/buildapc/comments/example/7800x3d/

## Caveats

- Infinity and Fuwell figures are read from their published price lists (pdftotext -layout when the shop file is a PDF). Columns interleave. Confirm the cell, the capacity, and the list date with the shop.
- Carousell listings need a check with the seller. The price can be stale, the card can differ, and a title can omit the condition.
- Reddit results are titles only. Treat them as signals about what people are discussing.
- The total leaves out the case and the CPU cooler.
- Dynacore prices come from Shopify suggest.json. Shop prices move daily. Re-run before you pay.

## Timings

Shop and Reddit searches are `unbrowse_do` pages batches (45 URLs this run, at most 100 side by side per call). A cold site is its own call before that site joins a batch. PDF lists are separate calls.

Recorded per-call milliseconds from the example snapshot. They are the working skill's observed warm-route times, shown here so the shape is visible. This process did not measure a live node.
Side by side, the batch waits on the slowest page (about 4,100 ms in this snapshot), not the sum.

| Phase | Site | How | ms |
| --- | --- | --- | ---: |
| research | reddit | fixture | 640 |
| routes | dynacore | fixture | 280 |
| routes | amazon_sg | fixture | 980 |
| routes | carousell | fixture | 4,100 |
| pdf | infinity | fixture |  |
| pdf | fuwell | fixture |  |
| crosscheck | reddit | fixture | 640 |
```

## What this environment did not verify

There is no Unbrowse node and no agent grant here, so the live `unb mcp` path was not executed against a shop. The client was checked against a fake line-delimited MCP process and against `agent-api.json` from unbrowse-ai/unbrowse (`unbrowse_do` args `goal`, `url`, `pages`, `fields`, `wait_ms`, `ask`; `unb mcp` writes one JSON-RPC message per line). `pdftotext -layout` was checked by running a stand-in binary and reading its argv. Shop pages were not fetched.
