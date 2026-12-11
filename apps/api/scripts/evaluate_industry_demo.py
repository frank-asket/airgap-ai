"""Evaluate retrieval and grounded-answer behavior against the synthetic corpus.

Run from apps/api with AIRGAP_API_URL and AIRGAP_DEMO_READER_TOKEN set.
The reader token must have read access to all four synthetic demo documents.

The report includes API request latency and evaluation-runner process resource
use. Runner RSS/CPU is not a substitute for measuring the API or Ollama
containers; collect those separately on the deployment host.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import resource
import statistics
import sys
import time
from pathlib import Path
from typing import Any

import httpx


def percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round((len(ordered) - 1) * fraction))))
    return round(ordered[index], 2)


def peak_rss_mb() -> float:
    """Return this process' peak resident set size in MiB."""
    value = float(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    # macOS reports bytes; Linux and the supported CI runner report KiB.
    if sys.platform == "darwin":
        value /= 1024 * 1024
    else:
        value /= 1024
    return round(value, 2)


def evaluate_case(
    client: httpx.Client, token: str, case: dict[str, Any]
) -> dict[str, Any]:
    headers = {"Authorization": f"Bearer {token}"}
    question = str(case["question"])
    expected = set(case.get("expected_filenames", []))

    retrieval_started = time.perf_counter()
    search_response = client.get(
        "/v1/documents/search",
        params={"q": question, "limit": 5},
        headers=headers,
    )
    search_response.raise_for_status()
    retrieval_ms = (time.perf_counter() - retrieval_started) * 1000
    search_payload = search_response.json()
    results = search_payload.get("results", [])
    retrieved_files = [
        str(item["filename"])
        for item in results
        if isinstance(item, dict) and isinstance(item.get("filename"), str)
    ]
    reciprocal_rank = 0.0
    for rank, filename in enumerate(retrieved_files, start=1):
        if filename in expected:
            reciprocal_rank = 1.0 / rank
            break
    retrieval_hit = (
        bool(expected.intersection(retrieved_files))
        if expected
        else not retrieved_files
    )

    answer_started = time.perf_counter()
    answer_response = client.post(
        "/v1/documents/answer",
        json={"question": question},
        headers=headers,
    )
    answer_response.raise_for_status()
    answer_ms = (time.perf_counter() - answer_started) * 1000
    answer_payload = answer_response.json()
    answer_text = str(answer_payload.get("answer", ""))
    sources = answer_payload.get("sources", [])
    cited_files = [
        str(source["filename"])
        for source in sources
        if isinstance(source, dict) and isinstance(source.get("filename"), str)
    ]
    cited_expected = (
        bool(expected.intersection(cited_files))
        if expected
        else not cited_files
    )
    unique_citations = set(cited_files)
    citation_precision = (
        len(unique_citations.intersection(expected)) / len(unique_citations)
        if unique_citations
        else (1.0 if not expected else 0.0)
    )
    expected_terms = [
        str(term).casefold() for term in case.get("expected_answer_terms", [])
    ]
    answer_term_coverage = (
        sum(term in answer_text.casefold() for term in expected_terms)
        / len(expected_terms)
        if expected_terms
        else None
    )

    return {
        "id": case["id"],
        "industry": case["industry"],
        "supported": bool(expected),
        "retrieval_hit": retrieval_hit,
        "reciprocal_rank": round(reciprocal_rank, 4),
        "cited_expected_source": cited_expected,
        "citation_precision": round(citation_precision, 4),
        "answer_term_coverage": (
            round(answer_term_coverage, 4)
            if answer_term_coverage is not None
            else None
        ),
        "abstained": not cited_files,
        "retrieval_ms": round(retrieval_ms, 2),
        "answer_ms": round(answer_ms, 2),
        "retrieved_filenames": retrieved_files,
        "cited_filenames": cited_files,
    }


def write_csv(path: Path, results: list[dict[str, Any]]) -> None:
    fields = [
        "id",
        "industry",
        "supported",
        "retrieval_hit",
        "reciprocal_rank",
        "cited_expected_source",
        "citation_precision",
        "answer_term_coverage",
        "abstained",
        "retrieval_ms",
        "answer_ms",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        for result in results:
            writer.writerow({key: result.get(key) for key in fields})


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset",
        type=Path,
        default=Path("evals/industry_qa.json"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("industry-eval-results.json"),
    )
    parser.add_argument(
        "--csv-output",
        type=Path,
        help="Optional per-case CSV report path.",
    )
    args = parser.parse_args()

    base_url = os.getenv("AIRGAP_API_URL", "").strip().rstrip("/")
    token = os.getenv("AIRGAP_DEMO_READER_TOKEN", "").strip()
    if not base_url or not token:
        parser.error("AIRGAP_API_URL and AIRGAP_DEMO_READER_TOKEN are required")

    cases = json.loads(args.dataset.read_text(encoding="utf-8"))
    if not isinstance(cases, list) or not cases:
        parser.error("Evaluation dataset must be a non-empty JSON array")

    cpu_started = time.process_time()
    with httpx.Client(base_url=base_url, timeout=120.0) as client:
        results = [evaluate_case(client, token, case) for case in cases]
    cpu_seconds = round(time.process_time() - cpu_started, 3)
    runner_peak_rss_mb = peak_rss_mb()

    supported = [item for item in results if item["supported"]]
    unsupported = [item for item in results if not item["supported"]]
    retrieval_rate = (
        sum(bool(item["retrieval_hit"]) for item in supported) / len(supported)
        if supported
        else 0.0
    )
    citation_rate = (
        sum(bool(item["cited_expected_source"]) for item in supported)
        / len(supported)
        if supported
        else 0.0
    )
    citation_precision = (
        statistics.mean(float(item["citation_precision"]) for item in supported)
        if supported
        else 0.0
    )
    abstention_rate = (
        sum(bool(item["abstained"]) for item in unsupported) / len(unsupported)
        if unsupported
        else 1.0
    )
    retrieval_latencies = [float(item["retrieval_ms"]) for item in results]
    answer_latencies = [float(item["answer_ms"]) for item in results]
    term_scores = [
        float(item["answer_term_coverage"])
        for item in supported
        if item["answer_term_coverage"] is not None
    ]

    report = {
        "schema_version": 2,
        "dataset": str(args.dataset),
        "case_count": len(results),
        "environment": {
            "python_version": platform.python_version(),
            "platform": platform.platform(),
            "api_url": base_url,
            "chat_model": os.getenv("OLLAMA_CHAT_MODEL", "not-reported"),
            "embedding_model": os.getenv("OLLAMA_EMBEDDING_MODEL", "not-reported"),
        },
        "resource_use": {
            "evaluation_runner_cpu_seconds": cpu_seconds,
            "evaluation_runner_peak_rss_mb": runner_peak_rss_mb,
            "note": (
                "These values describe the evaluation client process, not the API "
                "or Ollama containers. Measure service/container CPU and memory "
                "on the deployment host before publishing resource claims."
            ),
        },
        "metrics": {
            "retrieval_hit_rate": round(retrieval_rate, 4),
            "citation_expected_source_rate": round(citation_rate, 4),
            "mean_expected_citation_precision": round(citation_precision, 4),
            "unsupported_question_abstention_rate": round(abstention_rate, 4),
            "mean_reciprocal_rank": round(
                statistics.mean(float(item["reciprocal_rank"]) for item in supported),
                4,
            )
            if supported
            else 0.0,
            "answer_term_coverage_proxy": round(statistics.mean(term_scores), 4)
            if term_scores
            else None,
            "retrieval_latency_p50_ms": percentile(retrieval_latencies, 0.5),
            "retrieval_latency_p95_ms": percentile(retrieval_latencies, 0.95),
            "answer_latency_p50_ms": percentile(answer_latencies, 0.5),
            "answer_latency_p95_ms": percentile(answer_latencies, 0.95),
        },
        "cases": results,
        "interpretation": {
            "answer_term_coverage_proxy": (
                "Lexical overlap only; it is not a semantic groundedness score."
            ),
            "citation_expected_source_rate": (
                "Checks whether at least one cited file is expected. It does not "
                "verify that each factual claim is entailed by its cited passage."
            ),
            "mean_expected_citation_precision": (
                "Measures the share of cited files that are in the expected source "
                "set. Human review remains necessary for claim-level entailment."
            ),
            "abstention": (
                "A case is counted as abstained when the API returns no sources. "
                "Review the answer text as well as this structural signal."
            ),
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if args.csv_output:
        write_csv(args.csv_output, results)
    print(json.dumps(report["metrics"], indent=2))

    if retrieval_rate < 1.0 or citation_rate < 1.0 or abstention_rate < 1.0:
        print(
            "Evaluation failed: inspect per-case metrics and review retrieval, "
            "citations, and abstention behavior.",
            file=sys.stderr,
        )
        return 1
    print(f"Evaluation passed. Report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
