# VerifiedDose MCP server

<!-- mcp-name: io.github.verifieddose/verifieddose-mcp -->

US GLP-1 telehealth prices for AI assistants. Every price comes with the date it was read.

[VerifiedDose](https://verifieddose.com) reads the prices of compounded and brand-name semaglutide and
tirzepatide (Wegovy, Zepbound and others) on each telehealth provider's own page. It saves a
quote and a screenshot, and it publishes each figure with the date it read it. This server lets an
assistant query those prices through the public read-only API at
`https://verifieddose.com/api/v1/`.

## Tools

| Tool | What it returns |
|---|---|
| `get_cheapest(drug, term="month-to-month", compounded=None, limit=5)` | The cheapest prices for a drug, by a year at standing rates, medication plus a verified membership fee. Rows where only the medication price is known come back in a separate, unranked list. Insurance-only and microdose plans are left out. |
| `get_provider_prices(provider)` | One provider's prices, its membership fee and the regulatory findings VerifiedDose publishes, each with its date and primary source. |
| `list_offers_ending(date=None)` | Dated terms that end or change on or after a date, such as a temporary price or a savings card, each with its source. No amounts: the figure and its terms are on the linked guide. |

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

## Install

Claude Desktop (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "verifieddose": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/verifieddose/verifieddose-mcp", "verifieddose-mcp"]
    }
  }
}
```

Claude Code:

```bash
claude mcp add verifieddose -- uvx --from git+https://github.com/verifieddose/verifieddose-mcp verifieddose-mcp
```

The server talks to `https://verifieddose.com/api/v1`. Set `VERIFIEDDOSE_API_URL` to point it
elsewhere.

## Development

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[test]"
pytest
```

The tests use a mock transport and make no network calls.

## Licence

The code is MIT. The data is [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): credit
VerifiedDose with a link to https://verifieddose.com, and keep each price's date beside it. The
API, the CSV files and the dataset DOI are documented at https://verifieddose.com/data/.
