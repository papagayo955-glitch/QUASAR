"""OECD, IMF and PubMed answers, in the shapes their documentation gives."""
import json
from datetime import UTC, date, datetime

import pytest
from fastapi.testclient import TestClient

from app.models import Indicator, Observation
from app.services import indicators, news
from app.services.http import FetchError


def test_oecd_refuses_an_ambiguous_series() -> None:
    head = "DATAFLOW,REF_AREA,TIME_PERIOD,OBS_VALUE\n"
    assert indicators.parse_oecd((head + "x,FRA,2026-10,99.5\nx,FRA,2026-11,99.7\nx,FRA,2026-12,\n").encode()) == {date(2026, 10, 1): 99.5, date(2026, 11, 1): 99.7}
    with pytest.raises(FetchError):
        indicators.parse_oecd((head + "x,FRA,2026-10,99.5\nx,FRA,2026-10,101\n").encode())


def test_imf_takes_only_the_country_asked_for() -> None:
    body = json.dumps({"values": {"NGDP_RPCH": {"FRA": {"2025": 0.8, "2027": 1.1}, "DEU": {"2025": 9}}}}).encode()
    assert indicators.parse_imf(body, "NGDP_RPCH", "FRA") == {date(2025, 1, 1): 0.8, date(2027, 1, 1): 1.1}
    with pytest.raises(FetchError):
        indicators.parse_imf(body, "NGDP_RPCH", "ESP")


def test_projections_are_never_shown_as_results(api: TestClient, db, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(indicators, "now", lambda: datetime(2027, 1, 20, tzinfo=UTC))
    db.add(Indicator(key="imf_gdp_fr", status="ok"))
    db.flush()
    db.add_all([Observation(indicator_key="imf_gdp_fr", period=date(y, 1, 1), value=v) for y, v in ((2025, 0.8), (2026, 0.9), (2027, 1.0), (2028, 1.3))])
    db.commit()
    i = next(x for x in api.get("/api/indicators").json() if x["key"] == "imf_gdp_fr")
    assert i["latest"] == {"period": "2027-01-01", "value": 1.0, "projection": True}
    assert (i["previous"]["value"], i["projected_from"], len(i["points"])) == (0.9, 2027, 4)
    blocks = api.post("/api/reports/preview", json={"kind": "economic"}).json()["blocks"]
    assert next(b for b in blocks if b["type"] == "table")["rows"][0][3] == "2027-01-01 (projection)"


def test_pubmed_gives_reference_data_without_abstracts() -> None:
    body = json.dumps({"result": {"uids": ["1", "2", "3"], "1": {
        "uid": "1", "title": "Effect of a Drug on Stroke: A Randomized Trial.", "fulljournalname": "Lancet (London, England)", "source": "Lancet", "pubdate": "2026 Dec 19", "sortpubdate": "2026/12/19 00:00",
        "authors": [{"name": n} for n in ("Martin A", "Petit B", "Roux C", "Blanc D")], "pubtype": ["Journal Article", "Randomized Controlled Trial"],
        "history": [{"pubstatus": "received", "date": "2026/06/01 00:00"}, {"pubstatus": "entrez", "date": "2026/12/20 18:43"}]},
        "2": {"uid": "2", "error": "cannot get document summary"}, "3": {"uid": "3", "title": "Undated", "sortpubdate": ""}}}).encode()
    [a] = news.parse_pubmed(body)
    assert a["url"] == "https://pubmed.ncbi.nlm.nih.gov/1/"
    assert a["title"] == "Effect of a Drug on Stroke: A Randomized Trial"
    assert a["published_at"] == datetime(2026, 12, 20, tzinfo=UTC)
    assert a["summary"] == "Lancet (London, England). Randomized Controlled Trial."
    assert a["author"] == "Martin A, Petit B, Roux C et al."
