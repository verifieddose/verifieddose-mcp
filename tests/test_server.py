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


PROVIDERS = {
    "meta": META,
    "data": [
        {"slug": "mondae", "drugs_priced": ["Semaglutide", "Tirzepatide"]},
        {"slug": "ro", "drugs_priced": ["Wegovy", "Oral semaglutide"]},
    ],
}


def test_cheapest_reports_rows_found_and_caps_the_limit():
    rows = [_row(f"p{i}", "100.00", f"{100 + i}.00") for i in range(30)]

    def handler(request):
        return httpx.Response(200, json={"meta": META, "data": rows})

    out = server.cheapest("semaglutide", limit=99, client=_client(handler))
    assert out["rows_found"] == 30
    assert out["rows_shown"] == 25
    assert "5 more" in out["more"]
    assert out["medication_only"]["rows_found"] == 0


def test_fee_date_and_source_page_are_kept():
    row = _row("a", "99.00", "99.00")
    row["membership_fee_verified_on"] = "2026-12-14"
    row["source_page"] = "https://a.example/price"

    def handler(request):
        return httpx.Response(200, json={"meta": META, "data": [row]})

    (out,) = server.cheapest("semaglutide", client=_client(handler))["results"]
    assert out["membership_fee_verified_on"] == "2026-12-14"
    assert out["source_page"] == "https://a.example/price"


def test_rows_drop_empty_fields():
    def handler(request):
        return httpx.Response(200, json={"meta": META, "data": [_row("a", "99.00", "99.00")]})

    (row,) = server.cheapest("semaglutide", client=_client(handler))["results"]
    assert "price_conditions" not in row
    assert all(v not in (None, "") for v in row.values())


def _drug_row(slug):
    row = _row("x", "99.00", "99.00")
    row["drug"] = {"slug": slug, "name": slug.title()}
    return row


def test_unknown_drug_lists_the_priced_drugs():
    def handler(request):
        if request.url.params.get("drug"):
            return httpx.Response(200, json={"meta": META, "data": []})
        rows = [_drug_row(s) for s in ("wegovy", "oral-semaglutide", "semaglutide", "tirzepatide")]
        return httpx.Response(200, json={"meta": META, "data": rows})

    out = server.cheapest("ozempik", client=_client(handler))
    assert out["accepted_drugs"] == ["oral-semaglutide", "semaglutide", "tirzepatide", "wegovy"]


def test_known_drug_without_a_match_says_so():
    def handler2(request):
        if request.url.params.get("drug"):
            return httpx.Response(200, json={"meta": META, "data": []})
        return httpx.Response(200, json={"meta": META, "data": [_drug_row("wegovy")]})

    out = server.cheapest("wegovy", term="12", client=_client(handler2))
    assert out["rows_found"] == 0
    assert "accepted_drugs" not in out


def test_unknown_provider_lists_the_slugs():
    def handler(request):
        if request.url.path.endswith("/providers/"):
            return httpx.Response(200, json=PROVIDERS)
        return httpx.Response(200, json={"meta": META, "data": []})

    out = server.provider_prices("nobody", client=_client(handler))
    assert out["found"] is False
    assert out["accepted_providers"] == ["mondae", "ro"]


def test_every_tool_is_read_only_and_not_destructive():
    import asyncio

    tools = asyncio.run(server.server.list_tools())
    assert {t.name for t in tools} == {"get_cheapest", "get_provider_prices", "list_offers_ending"}
    for tool in tools:
        assert tool.annotations.read_only_hint is True
        assert tool.annotations.destructive_hint is False


def _provider(**extra):
    return {
        "name": "Example",
        "slug": "example",
        "url": "https://verifieddose.com/providers/example/",
        "status": "active",
        "membership_fee": None,
        "membership_fee_status": "not established",
        "regulatory_flags": [],
        **extra,
    }


def _provider_client(record):
    def handler(request):
        data = [record] if request.url.path.endswith("/providers/") else []
        return httpx.Response(200, json={"meta": META, "data": data})

    return _client(handler)


def test_related_letter_is_passed_through_unchanged():
    letter = {
        "statement": "An FDA warning letter is addressed to Other LLC. It does not name Example.",
        "source_url": "https://www.fda.gov/letter",
        "evidence_url": "https://example.test/terms",
        "checked_on": "2026-12-25",
    }
    out = server.provider_prices("example", client=_provider_client(_provider(related_letter=letter)))
    assert out["related_letter"] == letter
    assert out["regulatory_flags"] == []


def test_related_letter_is_null_when_there_is_none():
    for record in (_provider(related_letter=None), _provider()):
        out = server.provider_prices("example", client=_provider_client(record))
        assert out["related_letter"] is None
