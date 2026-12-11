from scripts.evaluate_industry_demo import percentile


def test_percentile_handles_empty_values() -> None:
    assert percentile([], 0.95) == 0.0


def test_percentile_returns_nearest_rank_value() -> None:
    assert percentile([10.0, 20.0, 30.0, 40.0, 50.0], 0.95) == 50.0
