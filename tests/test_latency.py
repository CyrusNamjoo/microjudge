import pytest

from microjudge.eval.latency import peak_rss_mb, summarize_latencies


def test_summarize_latencies():
    s = summarize_latencies([1.0, 2.0, 3.0, 4.0, 10.0])
    assert s["n"] == 5 and s["p50_s"] == 3.0 and s["max_s"] == 10.0
    assert 4.0 < s["p95_s"] <= 10.0
    with pytest.raises(ValueError):
        summarize_latencies([])


def test_peak_rss_positive():
    assert peak_rss_mb() > 0
