"""The MCP tools filter and order what the API returns; they add no figure of their own."""

import httpx
from verifieddose_mcp import server

META = {"licence": "CC BY 4.0", "data_as_of": "2026-12-14"}


def _row(slug, medication, total, insurance=False, microdose=False):
    return {
        "provider": {
            "name": slug.title(),
            "slug": slug,
            "url": f"https://verifieddose.com/providers/{slug}/",
        },
        "product": "Semaglutide, compounded",
        "plan": "Compounded semaglutide",
        "compounded": True,
        "medication_price": medication,
        "price_unit": "month",
        "membership_fee_monthly": None if total is None else "0.00",
        "fee_status": "not established" if total is None else "established",
        "total_monthly": total,
        "year_at_standing_rate": None if total is None else str(float(total) * 12),
        "billing": {"commitment_months": 1, "free_to_leave": True},
        "requires_insurance": insurance,
        "microdose": microdose,
        "verified_on": "2026-12-14",
        "stale": False,
    }


def _client(handler):
    return httpx.Client(base_url="https://api.test/api/v1", transport=httpx.MockTransport(handler))


def test_cheapest_keeps_api_order_and_drops_insurance_and_microdose():
    seen = {}

    def handler(request):
        seen.update(request.url.params)
        rows = [
            _row("a", "99.00", "99.00"),
            _row("ins", "25.00", "25.00", insurance=True),
            _row("micro", "30.00", "30.00", microdose=True),
            _row("b", "79.00", None),
        ]
        return httpx.Response(200, json={"meta": META, "data": rows})

    result = server.cheapest("Semaglutide", compounded=True, client=_client(handler))
    assert seen == {"drug": "semaglutide", "term": "month-to-month", "compounded": "true"}
    assert [r["provider"] for r in result["results"]] == ["A"]
    assert [r["provider"] for r in result["medication_only"]["results"]] == ["B"]
    assert all(r["verified_on"] for r in result["results"])
    assert "CC BY 4.0" in result["credit"]


def test_unknown_provider_is_reported_not_invented():
    def handler(request):
        return httpx.Response(200, json={"meta": META, "data": []})

    result = server.provider_prices("Nobody Health", client=_client(handler))
    assert result["found"] is False


def test_offers_ending_passes_the_date():
    seen = {}

    def handler(request):
        seen.update(request.url.params)
        return httpx.Response(200, json={"meta": META, "data": [{"label": "x"}]})

    result = server.offers_ending("2026-12-31", client=_client(handler))
    assert seen == {"after": "2026-12-31"}
    assert result["results"] == [{"label": "x"}]
