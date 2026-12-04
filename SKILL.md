---
name: pc-build-skill
description: >-
  Use when asked to research PC parts on Reddit and find a best-value build or
  the lowest price per part across Singapore shops (Dynacore, Amazon.sg,
  Carousell, and Sim Lim Square shops Infinity and Fuwell) for a use case and
  a budget, in seconds once the shops are warm. Profiles include general,
  Overwatch or esports 1080p 240Hz, and 1440p high-fps.
---

# PC Build Skill: best-value PC builds in seconds

Research the part, then price it. Reddit is a signal. The shops are the prices. A warm Dynacore call is about 0.3 s, Reddit about 0.6 s, Amazon.sg about 1 s, and Carousell 3–5 s. Run together, the fan-out waits on the slowest shop, not the sum.

The harness is `python3 -m pcbuild`.

Powered by Unbrowse (unbrowse.ai). Unbrowse is the engine: it learns each shop's own request once, then replays it. Talk to the local node with `unb mcp --agent first` (one JSON-RPC message per line) and the tools `unbrowse_do` / `unbrowse_search`. Do not scrape the shops through a browser or a hand-rolled HTTP client.

## Before any shop call

1. The node is running (`unbrowse start` or the app). Agents reach it at `http://127.0.0.1:7788`.
2. This machine has a grant: `unb grant first`. The token stays in the grant file. Do not print it, and do not pass it on a command line.
3. `pdftotext` (from poppler) is on `PATH`, or at `.deps/bin/pdftotext`, for the Sim Lim PDF lists. `.deps/` is gitignored; install poppler locally and do not commit the binary. You can also set `PDFTOTEXT` to the binary.

If `unb` is missing, stop and tell the person to install Unbrowse. Do not scrape the shops some other way.

## Commands

```sh
python3 -m pcbuild learn
python3 -m pcbuild research "7800X3D esports 1080p"
python3 -m pcbuild price "RTX 5070"
python3 -m pcbuild build --profile overwatch --budget 4000
python3 -m pcbuild demo
```

`--json` prints the same result as JSON. `--dry-run` prints the `unbrowse_do` calls and does not start MCP. `--fixture fixtures/example-2026-12-03` replays the recorded snapshot with no node.

Profiles: `general`, `esports-1080p` (aliases `overwatch`, `esports`, `1080p`), `1440p-high-fps` (alias `1440p`). Budget is SGD. The total leaves out the case and the cooler. A live Overwatch-class build with a new RTX 5070 was about S$3,751 on 4 Dec 2026, so a demo prompt should use S$4,000 if you want the table under budget:

```
find me the best value overwatch build in singapore across dynacore, sim lim square, amazon and carousell, budget 4000 sgd, and show how long each lookup took
```

## How the harness calls Unbrowse

`unb mcp` is line-delimited JSON-RPC. `initialize`, then `notifications/initialized`, then `tools/call`. A notification gets no reply.

`unbrowse_do` arguments used here:

| Argument | Role |
| --- | --- |
| `goal` | Same words every time for a site. The goal finds the route. |
| `url` | The page that does the job. The query is in the URL, so a new search is a new call of the same route. |
| `pages` | Up to 100 `{url, goal}` objects, fetched side by side. A page's goal wins. |
| `fields` | Always `["*"]` in this harness. Some routes return null data when `fields` is omitted. |
| `wait_ms` | 120000 while learning, 45000 on a warm batch. The node maximum is 300000. |
| `ask` | Sent only when a reply is `how: working` (or a pages batch still has `pending`). |

`unbrowse_search` takes `query`.

`unb do` is a different surface. It sends `goal`, `--url`, `name=value` inputs, and `--fields`. It does not send `pages`, `wait_ms`, or `ask`. Parallel reads go through MCP, which is what the harness uses. A single URL from zsh still needs quotes, because zsh globs `?` and `[`:

```sh
unb do 'search Dynacore products' --url 'https://dynacoretech.com/search/suggest.json?q=7800X3D&resources[type]=product&resources[limit]=10' --fields '*'
```

There is no `timeout` on macOS. The harness does not pass URLs through a shell.

## Learn one site at a time

The node learns a new site in one shared browser profile. Parallel first-time walks block each other ("waiting for the site's profile") and jam the node.

`learn` sends one `unbrowse_do` per site and waits. Reddit is three sequential calls (`r/buildapc`, `r/buildapcsales`, `r/hardware`) with the same goal. Infinity and Fuwell are sequential too. Nothing in `learn` uses `pages`.

After a site is in `.pcbuild/learned.json` with `how` of `called`, `learned`, or `network`, later commands replay it.

## Then replay warm routes together

`price`, `research`, and `build` put warm URLs in one `pages` array (split at 100). The node runs that batch side by side. A site that is not learned yet is still a single call first, then it joins the batch. PDF lists stay out of the batch: they are documents, not shop JSON routes, and each one is fetched on its own.

The same goal string is reused for a site. Only the URL changes.

| Site | URL the harness learns | What comes back |
| --- | --- | --- |
| Dynacore | `https://dynacoretech.com/search/suggest.json?q=…&resources[type]=product&resources[limit]=10` | Shopify `resources.results.products`. Price is a decimal string in SGD. |
| Reddit | `https://www.reddit.com/r/buildapc/search/?q=…&restrict_sr=1&sort=relevance` | HTML search page (also `r/buildapcsales` and `r/hardware`). The warm route returns page text and comment links. Do not use `/search.json`: that URL opened the node's browser (`how: browse`), and this harness does not drive `unbrowse_browse`. |
| Amazon.sg | `https://www.amazon.sg/s?k=…` | Search text. Parse is uncertain. |
| Carousell | `https://www.carousell.sg/search/<query>/` | Listings. Treat as used unless the payload says new. |
| Infinity | `https://infinitycomputer.com.sg/api/pricelist` | Published PDF price list. Fetched as a file, then `pdftotext -layout`. |
| Fuwell | `http://www.fuwell.com.sg/uploads/pricelist/fuwell.pdf` | Published PDF price list. Same file fetch and parser. |

Warm-route times from the working notes, once the route exists: Dynacore about 0.3 s, Reddit about 0.6 s, Amazon.sg about 1 s, Carousell 3–5 s. A pages batch waits on the slowest page, not the sum. `demo` prints those recorded milliseconds beside the fixture. It does not measure a live node.

Shops that did not yield prices in the working notes, so the harness does not call them: Newegg (no prices in the payload), Lazada (category info only), Challenger (404 on the URL that was tried), Shopee (needs a browser session).

If a reply is `how: browse`, the page needs clicks. The harness does not drive `unbrowse_browse`. Say so, and finish that site in the Unbrowse app before learning it again.

If `data` is null even with `fields: ["*"]`, say so. Judge the route with `unbrowse_judge` (`wrong`, the url, and why) and learn it again. Do not invent the price.

## Workflow

1. `research` the use case on Reddit. Titles with an empty body are titles only.
2. `build` searches the profile's candidate parts and picks the lowest price that meets the profile. CPU and the other non-GPU parts stay new. A GPU may be used when the profile allows it. Preferred chips (7800X3D or 9800X3D for esports and 1440p, 7600 for general) win over a cheaper chip outside that list. The Overwatch profile also searches 9800X3D, because a shop can be out of 7800X3D.
3. The build then searches Reddit again for the picks.
4. Read the table, the two totals (used GPU and new GPU), the line notes, and the caveats out loud. Do not drop the uncertainty.

Selection floors, by profile:

| Profile | CPU family | RAM | PSU | GPU family |
| --- | --- | --- | --- | --- |
| general | 7600, 7500F, 7700 | 32 GB DDR5-6000, CL40 or tighter | 650 W | 5070, 9060, 9070 |
| esports-1080p | 7800X3D, 9800X3D, 7600X3D | 32 GB DDR5-6000, CL36 or tighter | 750 W | 5070, 5060 Ti, 9070 (not 9070 XT) |
| 1440p-high-fps | 7800X3D, 9800X3D, 9700X | 32 GB DDR5-6000, CL30 or tighter | 850 W | 5070, 5070 Ti, 9070 XT |

A 5070 Ti does not satisfy a 5070 query. A 9070 XT does not satisfy a 9070 query. Capacity and wattage have to be written on the row. A missing wattage is not assumed from a model name like A850GL. Laptops, notebooks, mini PCs, prebuilts, and motherboard-and-CPU bundles are not discrete parts; SODIMM or laptop memory is not a desktop RAM kit. Dynacore's "RTX 5070" suggest results are often laptops and are dropped.

## PDF columns

Infinity and Fuwell publish price lists. Those addresses are files, not pages or shop JSON routes. `unbrowse_do` refuses them ("fetch it as a file"). The harness then downloads the published file itself and runs `pdftotext -layout`. Cells are split on two or more spaces. If a previous column's price is glued to the start of a title, it is peeled off. When the title cell has no price, a single figure in the next cell can be used.

One standalone price in the matching cell (or that next-cell figure) is kept and flagged. CL numbers, DDR speeds, capacities, wattage, and the date are not prices. Several numbers in one cell, or the word Ask, become no price: the columns are interleaved, and the harness will not guess which figure is the part. Print the list date and tell the person to confirm the cell with the shop.

`pdftotext` must come from poppler. Put it on `PATH`, install poppler into a gitignored `.deps` prefix at the repo root (`.deps/bin/pdftotext`), or set `PDFTOTEXT`. Do not commit the binary.

## Honesty

- Dynacore suggest.json prices are the structured ones.
- Amazon.sg is text. The figure can be a sponsored line, another seller, or a used offer. The harness marks those rows uncertain.
- Carousell is a marketplace. Confirm the seller, the condition, and that the price is still up.
- Reddit titles are signals about the discussion. An empty `selftext` means the body was not in the payload. Do not turn a title into a review.
- Say which lines were routes and which were price lists.
- Prices move daily. The fixture in this repo is an example, not a quote.

## Example from 3 Dec 2026

`python3 -m pcbuild demo` replays `fixtures/example-2026-12-03`. It is the reference build, labelled as that snapshot:

- Ryzen 7 7800X3D, S$420, Dynacore, new
- ASUS TUF Gaming B650-E WIFI, S$289, Dynacore, new
- Corsair Vengeance RGB RS 32GB DDR5-6000 CL36, S$659, Infinity (confirm the cell; list date 11/28/2026 in the sample)
- Kioxia Exceria Basic 1TB, S$269, Dynacore, new
- MSI MAG A850GL 850W, S$169, Dynacore, new
- RTX 5070 12GB, S$1,098, Carousell, used. Cheapest new 5070 in the snapshot is S$1,281 on Amazon.sg
- Totals S$2,904 with the used GPU, S$3,087 with the new GPU, before case and cooler
- CL30 RAM also in the snapshot: Team T-Create Expert S$709, KingBank KRRB S$759, both Infinity
- Sapphire Pulse RX 9070 XT, S$1,588, Dynacore

The Reddit line in that fixture is a recorded title, and its permalink is a fixture path. Re-run `build` on a live node before quoting anyone.
