"""
VerifiedDose MCP server: US GLP-1 telehealth prices, each with the date it was read.

Three tools over the public read-only API at https://verifieddose.com/api/v1/:

* get_cheapest(drug, term, compounded, limit): the cheapest prices for a drug, all-in first.
* get_provider_prices(provider): one provider's prices, membership fee and published findings.
* list_offers_ending(date, limit): dated terms (temporary prices, savings cards) that end or change.

The data is CC BY 4.0. Every answer carries the date of each figure and the credit line, so an
assistant quoting it can keep both. This server adds no figure of its own: it filters and orders
what the API returns.
"""

import os
from typing import Any

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

API_URL = os.environ.get("VERIFIEDDOSE_API_URL", "https://verifieddose.com/api/v1").rstrip("/")
TIMEOUT = 20.0
CREDIT = (
    "Source: VerifiedDose (https://verifieddose.com), CC BY 4.0. Keep each price's verified_on "
    "date beside it. A price list, not medical advice."
)

INSTRUCTIONS = (
    "Prices of GLP-1 drugs (compounded and brand-name semaglutide and tirzepatide, Wegovy, "
    "Zepbound and others) at US telehealth providers, read by VerifiedDose on each provider's own "
    "page. Quote every price with its verified_on date and credit VerifiedDose with a link. "
    "total_monthly is medication plus a verified membership fee; where fee_status is 'not "
    "established' only the medication price is known, which does not mean there is no fee. "
    "A plan billed every 4 weeks has 13 charges a year and no monthly figure. Offers that end "
    "come without amounts: the figure and its terms are on the linked guide. Never present this "
    "as medical advice or as a recommendation of a provider."
)

server = MCPServer(
    name="verifieddose",
    title="VerifiedDose GLP-1 telehealth prices",
    instructions=INSTRUCTIONS,
    website_url="https://verifieddose.com/data/",
    version="0.1.3",
)

# Every tool only reads the public API (0.1.2, as the hosted server at verifieddose.com/mcp).
READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True)
MAX_ROWS = 25


def _client() -> httpx.Client:
    return httpx.Client(
        base_url=API_URL,
        timeout=TIMEOUT,
        headers={"User-Agent": "verifieddose-mcp/0.1.3 (+https://verifieddose.com/data/)"},
    )


def _get(path: str, params: dict[str, Any] | None = None, client: httpx.Client | None = None):
    params = {k: v for k, v in (params or {}).items() if v not in (None, "")}
    owned = client is None
    client = client or _client()
    try:
        response = client.get(path, params=params)
        response.raise_for_status()
        return response.json()
    finally:
        if owned:
            client.close()


def _compact(row: dict) -> dict:
    """Empty fields dropped: a None says nothing and costs the assistant's context."""
    return {k: v for k, v in row.items() if v not in (None, "", [])}


def _limit(limit: int) -> int:
    return max(1, min(int(limit), MAX_ROWS))


def _page(rows: list, limit: int) -> dict:
    """At most `limit` rows. rows_found counts the rows the API returned (up to its 500-row page)
    that passed the filters, so a short list is never read as the whole set."""
    shown = rows[:limit]
    page = {"rows_found": len(rows), "rows_shown": len(shown), "results": shown}
    if len(rows) > len(shown):
        page["more"] = f"{len(rows) - len(shown)} more; call again with a higher limit (max {MAX_ROWS})."
    return page


def _price(row: dict) -> dict:
    """The fields an answer needs, in the API's own words."""
    return _compact({
        "provider": row["provider"]["name"],
        "provider_page": row["provider"]["url"],
        "product": row.get("product") or row.get("plan"),
        "plan": row.get("plan"),
        "compounded": row.get("compounded"),
        "medication_price": row["medication_price"],
        "price_unit": row["price_unit"],
        "periods_per_year": row.get("periods_per_year"),
        "price_conditions": row.get("price_conditions"),
        "membership_fee_monthly": row.get("membership_fee_monthly"),
        "membership_fee_up_to": row.get("membership_fee_up_to"),
        "membership_fee_verified_on": row.get("membership_fee_verified_on"),
        "fee_status": row["fee_status"],
        "total_monthly": row.get("total_monthly"),
        "total_is_floor": row.get("total_is_floor"),
        "year_at_standing_rate": row.get("year_at_standing_rate"),
        "commitment_months": row["billing"]["commitment_months"],
        "free_to_leave": row["billing"]["free_to_leave"],
        "microdose": row.get("microdose"),
        "requires_insurance": row.get("requires_insurance"),
        "verified_on": row["verified_on"],
        "stale": row.get("stale"),
        "source_page": row.get("source_page"),
    })


def cheapest(
    drug: str,
    term: str = "month-to-month",
    compounded: bool | None = None,
    limit: int = 5,
    client: httpx.Client | None = None,
) -> dict:
    params = {"drug": drug.strip().lower(), "term": term}
    if compounded is not None:
        params["compounded"] = "true" if compounded else "false"
    body = _get("/prices/", params, client)
    if not body["data"]:
        return _no_prices(drug, term, compounded, client)
    # Ranked: an identified product, a cash price, a full programme, and a year we can total.
    comparable = [
        row
        for row in body["data"]
        if row.get("product") and not row.get("requires_insurance") and not row.get("microdose")
    ]
    all_in = [_price(row) for row in comparable if row.get("year_at_standing_rate")]
    medication_only = [_price(row) for row in comparable if not row.get("year_at_standing_rate")]
    limit = _limit(limit)
    return {
        "drug": drug,
        "term": term,
        "order": (
            "cheapest year at standing rates, medication plus a verified membership fee. "
            "Intro months and sale prices are not counted. Arithmetic, not a recommendation."
        ),
        **_page(all_in, limit),
        "medication_only": {
            "note": (
                "Medication price only: the membership fee is not established or visits are "
                "billed separately, so these are not ranked against the totals above."
            ),
            **_page(medication_only, limit),
        },
        "data_as_of": body["meta"].get("data_as_of"),
        "credit": CREDIT,
    }


def _no_prices(drug: str, term: str, compounded: bool | None, client) -> dict:
    """Say why nothing came back: an unknown drug lists the priced ones (0.1.2)."""
    # The drug slugs the API prices today, from the rows themselves (`drug.slug`).
    priced = sorted(
        {
            row["drug"]["slug"]
            for row in _get("/prices/", None, client)["data"]
            if isinstance(row.get("drug"), dict) and row["drug"].get("slug")
        }
    )
    if drug.strip().lower() not in priced:
        return {
            "drug": drug,
            "error": "No price on file for that drug name.",
            "accepted_drugs": priced,
            "credit": CREDIT,
        }
    return {
        "drug": drug,
        "term": term,
        "compounded": compounded,
        "rows_found": 0,
        "note": (
            "No standing price matches this term and filter. Try term 'month-to-month', or omit "
            "compounded."
        ),
        "credit": CREDIT,
    }


def provider_prices(provider: str, client: httpx.Client | None = None) -> dict:
    slug = provider.strip().lower().replace(" ", "-")
    prices = _get("/prices/", {"provider": slug}, client)
    providers = _get("/providers/", None, client)
    match = next((p for p in providers["data"] if p["slug"] == slug), None)
    if match is None:
        return {
            "provider": provider,
            "found": False,
            "note": "No listed provider with that slug.",
            "accepted_providers": sorted(p["slug"] for p in providers["data"]),
            "credit": CREDIT,
        }
    return {
        "provider": match["name"],
        "found": True,
        "page": match["url"],
        "status": match["status"],
        "membership_fee": match["membership_fee"],
        "membership_fee_status": match["membership_fee_status"],
        "regulatory_flags": match["regulatory_flags"],
        # As the API gives it, null included (0.1.3): an FDA letter to another company whose link
        # to this provider is not established. An empty regulatory_flags beside it is not a clean
        # record.
        "related_letter": match.get("related_letter"),
        "prices": [_price(row) for row in prices["data"]],
        "credit": CREDIT,
    }


def offers_ending(
    after: str | None = None, limit: int = 5, client: httpx.Client | None = None
) -> dict:
    body = _get("/offers-ending/", {"after": after}, client)
    return {
        "after": after or "today",
        **_page([_compact(row) for row in body["data"]], _limit(limit)),
        "credit": CREDIT,
    }


@server.tool(annotations=READ_ONLY)
def get_cheapest(
    drug: str, term: str = "month-to-month", compounded: bool | None = None, limit: int = 5
) -> dict:
    """Cheapest US telehealth prices for a GLP-1 drug, each with the date it was read.

    drug: a drug slug, e.g. "semaglutide", "tirzepatide", "wegovy", "zepbound",
    "oral-semaglutide". term: "month-to-month" or a number of months ("3", "6", "12").
    compounded: true for compounded only, false for brand-name only, omit for both.
    limit: rows per list, 1 to 25 (default 5); rows_found counts the matching rows.
    Insurance-only and microdose plans are left out. An unknown drug lists the accepted names.
    """
    return cheapest(drug, term, compounded, limit)


@server.tool(annotations=READ_ONLY)
def get_provider_prices(provider: str) -> dict:
    """One provider's prices, membership fee and published regulatory findings.

    related_letter, when not null, is an FDA letter addressed to another company; its statement
    says what is and is not established. Never report it as a letter to this provider.

    provider: the provider's slug on verifieddose.com, e.g. "ro", "hims", "mochi-health".
    An unknown slug lists the accepted ones.
    """
    return provider_prices(provider)


@server.tool(annotations=READ_ONLY)
def list_offers_ending(date: str | None = None, limit: int = 5) -> dict:
    """Dated terms that end or change on or after a date (YYYY-MM-DD, default today):
    temporary prices, savings cards and similar, each with its source. limit: 1 to 25."""
    return offers_ending(date, limit)


def main() -> None:
    server.run()


if __name__ == "__main__":
    main()
