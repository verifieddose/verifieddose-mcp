# VerifiedDose MCP server

<!-- mcp-name: io.github.verifieddose/verifieddose-mcp -->

[![verifieddose/verifieddose-mcp MCP server](https://glama.ai/mcp/servers/verifieddose/verifieddose-mcp/badges/score.svg)](https://glama.ai/mcp/servers/verifieddose/verifieddose-mcp)

US GLP-1 telehealth prices for AI assistants. Every price comes with the date it was read.

[VerifiedDose](https://verifieddose.com) reads the prices of compounded and brand-name semaglutide and
tirzepatide (Wegovy, Zepbound and others) on each telehealth provider's own page and publishes each figure with the date it read it.
Since 10 December 2026 every new read is saved with a quote and a screenshot. This server lets an
assistant query those prices through the public read-only API at
`https://verifieddose.com/api/v1/`.

## Tools

| Tool | What it returns |
|---|---|
| `get_cheapest(drug, term="month-to-month", compounded=None, limit=5)` | The lowest-priced eligible plans for a drug in the VerifiedDose dataset, in the API's order: a year at standing rates, medication plus a verified membership fee. Rows where only the medication price is known are listed separately, in API order. Insurance-only and microdose plans are left out. `limit` is 1 to 25 per list; `rows_found` counts the matching rows the API returned and `rows_shown` the ones listed. An unknown drug returns the accepted drug slugs. |
| `get_provider_prices(provider)` | One provider's prices, its membership fee and the regulatory findings VerifiedDose publishes, each with its date and primary source. `related_letter` is null or an FDA letter addressed to another company that shares an address or a redirect with the provider: its `statement`, `source_url`, `evidence_url` and `checked_on`, exactly as the API gives them. VerifiedDose has not established a link, so it is not a finding about the provider. An unknown slug returns the accepted slugs. |
| `list_offers_ending(date=None, limit=5)` | Dated terms that end or change on or after a date, such as a temporary price or a savings card, each with its source. Returns the API's offer records and source links; the figure and its terms are on the linked guide. `limit` is 1 to 25. |

All three tools are annotated read-only and non-destructive. Empty fields are left out of each row; each price keeps its `verified_on`, the fee's own date and the provider's `source_page`.

Drug slugs include `semaglutide`, `tirzepatide`, `wegovy`, `zepbound` and `oral-semaglutide`.
Provider slugs are the ones in the provider's URL on verifieddose.com, for example `ro` or
`mochi-health`.

## How to read the numbers

- `verified_on` is the day VerifiedDose read the price. Quote it with the figure.
- `total_monthly` is the medication plus a membership fee VerifiedDose verified. It is empty when
  `fee_status` is `not established`: the fee was not found. That does not mean there is none.
- Plans billed every 4 weeks have `price_unit: "4 weeks"`, 13 charges a year and no monthly
  figure.
- Sale prices, coupon prices, first-month rates and illustrative figures are not in the data.
- This is a price list. It is not medical advice and not a recommendation of any provider.

## Use without installing

VerifiedDose runs the same three tools at `https://verifieddose.com/mcp`: Streamable HTTP,
read-only, no sign-in. It answers from the site's own data with the rules of its price pages, so
sale, introductory, insurance-only and termless figures are never returned as a price.

- Claude (web and desktop): Settings, Connectors, Add custom connector, and paste the URL.
- Claude Code: `claude mcp add --transport http verifieddose https://verifieddose.com/mcp`
- Cursor: `{"mcpServers": {"verifieddose": {"url": "https://verifieddose.com/mcp"}}}`
- ChatGPT: in developer mode, add a connector with the same URL.

The server allows 60 requests a minute per address and keeps request counts only. What it logs is
on https://verifieddose.com/privacy/.

## Install

The package is on PyPI: https://pypi.org/project/verifieddose-mcp/

```bash
pip install verifieddose-mcp
```

This installs the `verifieddose-mcp` command, which runs the server over stdio. With
[uv](https://docs.astral.sh/uv/) you can skip the install and run `uvx verifieddose-mcp`.

### Claude Desktop

Add this to `claude_desktop_config.json` (Settings, Developer, Edit Config), then restart Claude
Desktop:

```json
{
  "mcpServers": {
    "verifieddose": {
      "command": "uvx",
      "args": ["verifieddose-mcp"]
    }
  }
}
```

If you installed with pip, use `"command": "verifieddose-mcp"` and no `args`. If the app cannot find
the command, give its full path (`which uvx` or `which verifieddose-mcp` prints it).

### Cursor

Add the same block to `~/.cursor/mcp.json` for every project, or to `.cursor/mcp.json` in one
project:

```json
{
  "mcpServers": {
    "verifieddose": {
      "command": "uvx",
      "args": ["verifieddose-mcp"]
    }
  }
}
```

### Claude Code

```bash
claude mcp add verifieddose -- uvx verifieddose-mcp
```

### Docker

```bash
docker build -t verifieddose-mcp .
docker run -i --rm verifieddose-mcp
```

The image installs the PyPI release and runs the server over stdio. It needs no environment
variables or secrets.

### From source

Before a release is on PyPI, or to run the latest commit:

```bash
uvx --from git+https://github.com/verifieddose/verifieddose-mcp verifieddose-mcp
```

The server talks to `https://verifieddose.com/api/v1`. Set `VERIFIEDDOSE_API_URL` to point it
elsewhere. The API is described in OpenAPI 3.1: `openapi.json` in this repository, and live at
https://verifieddose.com/api/v1/openapi.json.

## Development

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[test]"
pytest
```

The tests use a mock transport and make no network calls.

## Releasing

Bump the version in four places: `version` in `pyproject.toml`, both `version` fields in
`server.json`, and `version=` in `src/verifieddose_mcp/server.py`. Commit, then push a tag that
matches, for example `v0.1.1`. The `publish` workflow tests, builds and publishes to PyPI through
Trusted Publishing. No token is stored in this repository.

## Licence

The code is MIT. The data is [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): credit
VerifiedDose with a link to https://verifieddose.com, and keep each price's date beside it. The
API, the CSV files and the dataset DOI are documented at https://verifieddose.com/data/.
