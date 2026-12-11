from scripts.evaluate_industry_demo import peak_rss_mb, percentile, write_csv


def test_percentile_handles_empty_values() -> None:
    assert percentile([], 0.95) == 0.0


def test_percentile_returns_nearest_rank_value() -> None:
    assert percentile([10.0, 20.0, 30.0, 40.0, 50.0], 0.95) == 50.0


def test_peak_rss_is_a_non_negative_mib_value() -> None:
    assert peak_rss_mb() >= 0.0


def test_csv_report_contains_case_metrics(tmp_path) -> None:
    output = tmp_path / "reports" / "cases.csv"
    write_csv(
        output,
        [
            {
                "id": "finance-policy",
                "industry": "finance",
                "supported": True,
                "retrieval_hit": True,
                "reciprocal_rank": 1.0,
                "cited_expected_source": True,
                "citation_precision": 1.0,
                "answer_term_coverage": 1.0,
                "abstained": False,
                "retrieval_ms": 12.5,
                "answer_ms": 120.0,
            }
        ],
    )
    content = output.read_text(encoding="utf-8")
    assert "finance-policy" in content
    assert "citation_precision" in content
