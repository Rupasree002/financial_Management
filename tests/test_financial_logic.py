import json
import pytest

import backend.main as api


def test_number_value_positive():
    assert api.number_value("₹ 15,000") == 15000.0


def test_number_value_parentheses_negative():
    assert api.number_value("(1,250.50)") == -1250.50


def test_number_value_invalid():
    assert api.number_value("N/A") is None


def test_number_value_explicit_magnitude_suffix():
    assert api.number_value("$1.5M") == 1_500_000
    assert api.number_value("(2.25 billion)") == -2_250_000_000


def test_debt_to_equity_requires_total_or_both_borrowing_components():
    result = api.calculate_ratios(
        {"short_term_borrowings": 50, "total_equity": 100}
    )

    assert result["ratios"]["debt_to_equity"] is None


def test_extract_facts_uses_table_periods_and_skips_margin_percentages():
    facts = api.extract_facts(
        "document-1",
        [{"page_no": 1, "text": "Revenue by Geography\n2026"}],
        "",
        "USD",
        [
            {
                "page_no": 1,
                "table_no": 1,
                "headers": ["Label", "Q3 2026", "Q2 2026"],
                "rows": [
                    ["Revenue", "$1,000", "$900"],
                    ["GAAP gross profit", "$400", "$350"],
                    ["GAAP gross margin", "40", "39"],
                ],
            }
        ],
    )

    assert [(fact["metric_code"], fact["normalized_value"], fact["period"]) for fact in facts] == [
        ("revenue", 1000, "Q3 2026"),
        ("revenue", 900, "Q2 2026"),
        ("gross_profit", 400, "Q3 2026"),
        ("gross_profit", 350, "Q2 2026"),
    ]


@pytest.fixture
def financial_database(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "DB", tmp_path / "financial-test.db")
    api.init_db()
    with api.db() as connection:
        connection.execute(
            "INSERT INTO documents(id,filename,status,entity,period,currency) VALUES(?,?,?,?,?,?)",
            ("document-1", "report.pdf", "processed", "Example Co", "FY 2026", "USD"),
        )
    return api


def _insert_fact(database, fact_id, metric, value, review_status="needs_review", period="FY 2026"):
    with database.db() as connection:
        connection.execute(
            """INSERT INTO facts(
                id,document_id,metric_code,raw_label,raw_value,normalized_value,currency,
                scale,period,unit,source_locator,confidence,review_status
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                fact_id,
                "document-1",
                metric,
                metric.replace("_", " ").title(),
                str(value),
                value,
                "USD",
                "As reported",
                period,
                "USD",
                "{}",
                1.0,
                review_status,
            ),
        )


def test_dashboard_distinguishes_pending_from_missing_facts(financial_database):
    _insert_fact(financial_database, "revenue-1", "revenue", 100)

    result = financial_database.dashboard("document-1")

    assert result["status"] == "awaiting_review"
    assert result["kpis"]["revenue"] is None
    assert result["kpi_status"]["revenue"] == "awaiting_review"
    assert result["kpi_status"]["net_profit"] == "not_extracted"
    assert result["pending_review_count"] == 1


def test_facts_endpoint_backfills_saved_tables_once(financial_database):
    with financial_database.db() as connection:
        connection.execute(
            "INSERT INTO tables_extracted(document_id,page_no,table_no,title,headers_json,rows_json) VALUES(?,?,?,?,?,?)",
            (
                "document-1",
                1,
                1,
                "",
                json.dumps(["Label", "Q3 2026", "Q2 2026"]),
                json.dumps([["Revenue", "$1,000", "$900"]]),
            ),
        )

    extracted = financial_database.facts("document-1")
    repeated = financial_database.facts("document-1")

    assert [(fact["raw_value"], fact["period"]) for fact in extracted] == [
        ("$1,000", "Q3 2026"),
        ("$900", "Q2 2026"),
    ]
    assert [fact["id"] for fact in repeated] == [fact["id"] for fact in extracted]

    current_period_fact = next(fact for fact in extracted if fact["period"] == "Q3 2026")
    financial_database.review_fact(current_period_fact["id"], {})
    assert financial_database.dashboard("document-1")["kpis"]["revenue"] == 1000


def test_reviewed_facts_feed_dashboard_kpis_and_ratios(financial_database):
    facts = [
        ("revenue-old", "revenue", 100),
        ("revenue-current", "revenue", 120),
        ("gross-profit", "gross_profit", 48),
        ("current-assets", "current_assets", 200),
        ("current-liabilities", "current_liabilities", 100),
        ("short-borrowings", "short_term_borrowings", 30),
        ("long-borrowings", "long_term_borrowings", 20),
        ("equity", "total_equity", 100),
    ]
    for fact_id, metric, value in facts:
        _insert_fact(financial_database, fact_id, metric, value)

    financial_database.review_fact("revenue-old", {})
    financial_database.review_fact("revenue-current", {})
    for fact_id, _, _ in facts[2:]:
        financial_database.review_fact(fact_id, {})

    result = financial_database.dashboard("document-1")

    assert result["status"] == "ready"
    assert result["kpis"]["revenue"] == 120
    assert result["kpis"]["total_borrowings"] == 50
    assert result["kpi_status"]["total_assets"] == "not_extracted"
    assert result["ratios"]["current_ratio"] == 2
    assert result["ratios"]["debt_to_equity"] == 0.5
    assert result["ratios"]["gross_margin_percent"] == 40
    assert len([fact for fact in result["reviewed_facts"] if fact["metric_code"] == "revenue"]) == 1


def test_dashboard_does_not_mix_periods_in_ratios(financial_database):
    _insert_fact(financial_database, "revenue-q3", "revenue", 100, period="Q3 2026")
    _insert_fact(financial_database, "gross-profit-q2", "gross_profit", 50, period="Q2 2026")
    financial_database.review_fact("revenue-q3", {})
    financial_database.review_fact("gross-profit-q2", {})

    result = financial_database.dashboard("document-1")

    assert result["ratios"]["gross_margin_percent"] is None
    assert result["ratio_status"]["gross_margin_percent"] == "incompatible_periods"
