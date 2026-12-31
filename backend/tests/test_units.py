from datetime import date
from decimal import Decimal

import pytest

from app.services import csv_import as ci
from app.services.common import add_months, merchant_key, period_bounds
from app.services.http import FetchError, assert_public
from app.services.lifestyle import loan_payment
from app.services.reports import safe_cell
from app.services.salary_fr import SalaryInput, calculate, gross_for_net, income_tax, params
from app.services.taxonomy import classify, nature


@pytest.mark.parametrize(("raw", "want"), [
    ("1 234,56", "1234.56"), ("1.234,56", "1234.56"), ("1,234.56", "1234.56"), ("-12,00 €", "-12.00"), ("(12.00)", "-12.00"), ("12,00-", "-12.00"),
    ("\u22125,5", "-5.50"), ("1\u202f000,00", "1000.00"), ("+3.5", "3.50"), ("1.234.567", "1234567.00"), ("abc", None), ("", None), ("12,3,4x", None)])
def test_amounts(raw: str, want: str | None) -> None:
    assert ci.parse_amount(raw) == (Decimal(want) if want else None)


def test_dates() -> None:
    assert ci.parse_date("03/04/2026", "dmy") == date(2026, 4, 3)
    assert ci.parse_date("03/04/2026", "mdy") == date(2026, 3, 4)
    assert ci.detect_date_order(["03/04/2026", "05/06/2026"]) == ("dmy", True)
    assert ci.detect_date_order(["03/14/2026"]) == ("mdy", False)
    assert ci.detect_date_order(["2026-03-14"]) == ("ymd", False)


def test_periods() -> None:
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert add_months(date(2026, 3, 1), -4) == date(2025, 11, 1)
    assert period_bounds("quarter", date(2026, 5, 9)) == (date(2026, 4, 1), date(2026, 7, 1))
    assert period_bounds("week", date(2027, 1, 1)) == (date(2026, 12, 28), date(2027, 1, 4))


def test_merchant_key_groups_card_lines() -> None:
    assert merchant_key("CARTE 12/03 NETFLIX.COM 4029") == merchant_key("NETFLIX.COM")


# ---------------------------------------------------------------- salary
def test_minimum_wage_matches_service_public() -> None:
    """Service-Public publishes 1,501.94 net for the full-time SMIC of 1 December 2026."""
    p = params()
    r = calculate(SalaryInput(gross_monthly=p["smic_monthly_gross"]))
    assert r["net_before_tax_monthly"] == pytest.approx(1501.94, abs=0.02)
    assert "below_minimum_wage" not in r["warnings"]


def test_statuses_differ() -> None:
    net = {s: calculate(SalaryInput(gross_monthly=3000, status=s))["net_before_tax_monthly"] for s in ("private", "civil_servant", "micro_services_bnc")}
    assert len(set(net.values())) == 3
    assert net["micro_services_bnc"] == pytest.approx(3000 * (1 - 0.256))


def test_income_tax_by_hand() -> None:
    p = params()
    # (29,579 - 11,600) x 11% + (40,000 - 29,579) x 30%
    r = income_tax(40000, 1, False, p)
    assert r["tax"] == pytest.approx(17979 * 0.11 + 10421 * 0.30, abs=0.02)
    assert r["marginal_rate"] == 0.30
    assert income_tax(11600, 1, False, p)["tax"] == 0
    # Low-tax reduction: gross tax 924 -> relief 897 - 45.25% x 924
    low = income_tax(20000, 1, False, p)
    assert low["tax"] == pytest.approx(924 - (897 - 0.4525 * 924), abs=0.02)
    # The benefit of an extra half-share is capped
    assert income_tax(150000, 1, False, p)["tax"] - income_tax(150000, 1.5, False, p)["tax"] == pytest.approx(1807, abs=0.02)


@pytest.mark.parametrize("target", [1501, 1700, 2390, 5000, 9000])
def test_gross_for_net_inverts(target: float) -> None:
    r = gross_for_net(target, SalaryInput(), True)
    assert target <= r["net_after_tax_monthly"] < target + 1


def test_salary_above_ceiling_uses_second_band() -> None:
    keys = {x["key"] for x in calculate(SalaryInput(gross_monthly=6000))["contributions"]}
    assert {"agirc_t2", "ceg_t2", "cet"} <= keys


def test_loan_payment() -> None:
    assert loan_payment(1200, 0, 12) == 100
    assert loan_payment(10000, 0.05, 48) == pytest.approx(230.29, abs=0.01)


# ---------------------------------------------------------------- safety and news
@pytest.mark.parametrize("url", ["http://127.0.0.1/x", "http://localhost/x", "http://169.254.169.254/latest", "http://10.0.0.5/", "http://[::1]/", "file:///etc/passwd",
                                 "http://db.internal/", "http://user@example.com/", "https://example.com:8443/", "http://postgres/"])
def test_private_addresses_are_refused(url: str) -> None:
    with pytest.raises(FetchError):
        assert_public(url)


def test_formula_cells_are_neutralised() -> None:
    assert safe_cell("=HYPERLINK()") == "'=HYPERLINK()"
    assert safe_cell("Market") == "Market"
    assert safe_cell(-3.5) == -3.5


def test_classification() -> None:
    _, topics, scope = classify("La BCE maintient ses taux directeurs", "", [])
    assert topics == ["rates"] and scope == "europe"
    assert classify("Ecuador rains trigger oil spill", "", [])[1] == []
    assert classify("Google pays one billion dollars to settle", "", [])[1] == []
    assert nature("Minister accused of taking bribes", "journalism") == "allegation"
    assert nature("Oil prices could rise again", "journalism") == "speculation"
    assert nature("Decisions of the Governing Council", "official") == "official"
