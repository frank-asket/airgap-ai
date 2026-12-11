"""Run the finance document-access demonstration against a configured AirGap API.

Required environment:
  AIRGAP_API_URL
  AIRGAP_DEMO_WRITER_TOKEN
  AIRGAP_DEMO_READER_TOKEN
  AIRGAP_DEMO_READER_SUBJECT
  AIRGAP_DEMO_UNGRANTED_TOKEN
  AIRGAP_DEMO_CROSS_WORKSPACE_TOKEN

Tokens must belong to distinct synthetic demo users. The writer and reader must
share one workspace; the ungranted user must be in that workspace; the final
user must belong to a different workspace. No token is printed or persisted.
"""

from __future__ import annotations

import os
import re
from typing import Any

import httpx

from app.demo_corpus import DEMO_DOCUMENTS, build_pdf


def _required_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise SystemExit(f"Missing required environment variable: {name}")
    return value


def _search(
    client: httpx.Client, token: str, question: str
) -> list[dict[str, Any]]:
    response = client.get(
        "/v1/documents/search",
        params={"q": question, "limit": 20},
        headers={"Authorization": f"Bearer {token}"},
    )
    response.raise_for_status()
    payload = response.json()
    results = payload.get("results")
    if not isinstance(results, list):
        raise RuntimeError("Search response did not contain a results list")
    return results


def _answer(
    client: httpx.Client, token: str, question: str
) -> dict[str, Any]:
    response = client.post(
        "/v1/documents/answer",
        json={"question": question},
        headers={"Authorization": f"Bearer {token}"},
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise RuntimeError("Answer response was not an object")
    return payload


def main() -> None:
    base_url = _required_env("AIRGAP_API_URL").rstrip("/")
    writer_token = _required_env("AIRGAP_DEMO_WRITER_TOKEN")
    reader_token = _required_env("AIRGAP_DEMO_READER_TOKEN")
    reader_subject = _required_env("AIRGAP_DEMO_READER_SUBJECT")
    ungranted_token = _required_env("AIRGAP_DEMO_UNGRANTED_TOKEN")
    cross_workspace_token = _required_env("AIRGAP_DEMO_CROSS_WORKSPACE_TOKEN")

    finance_documents = [
        document for document in DEMO_DOCUMENTS if document.industry == "finance"
    ]
    if len(finance_documents) != 2:
        raise RuntimeError("Expected exactly two synthetic finance documents")

    with httpx.Client(base_url=base_url, timeout=60.0) as client:
        uploaded: list[tuple[str, str]] = []
        for document in finance_documents:
            response = client.post(
                "/v1/documents",
                params={"title": document.title},
                headers={"Authorization": f"Bearer {writer_token}"},
                files={
                    "file": (
                        document.filename,
                        build_pdf(document),
                        "application/pdf",
                    )
                },
            )
            response.raise_for_status()
            result = response.json()
            document_id = result.get("id")
            if not isinstance(document_id, str) or not document_id:
                raise RuntimeError("Upload response did not contain a document id")
            uploaded.append((document.filename, document_id))

            grant = client.post(
                f"/v1/documents/{document_id}/acl",
                headers={"Authorization": f"Bearer {writer_token}"},
                json={"subject": reader_subject, "permission": "read"},
            )
            grant.raise_for_status()

        question = "How many calendar days are allowed to submit an expense claim?"
        reader_results = _search(client, reader_token, question)
        expected_filenames = {filename for filename, _ in uploaded}
        cited_filenames = {
            result.get("filename")
            for result in reader_results
            if isinstance(result.get("filename"), str)
        }
        if not expected_filenames.intersection(cited_filenames):
            raise AssertionError(
                "Authorized reader received no source citation from the finance corpus"
            )
        for result in reader_results:
            if result.get("filename") in expected_filenames:
                if not result.get("title") or not result.get("snippet"):
                    raise AssertionError(
                        "Retrieved source is missing citation metadata"
                    )

        answer = _answer(client, reader_token, question)
        answer_text = answer.get("answer")
        answer_sources = answer.get("sources")
        if not isinstance(answer_text, str) or not answer_text:
            raise AssertionError("Grounded answer endpoint returned no answer")
        if not isinstance(answer_sources, list):
            raise AssertionError("Grounded answer response has no source list")
        cited_files = {
            source.get("filename")
            for source in answer_sources
            if isinstance(source, dict)
        }
        if not expected_filenames.intersection(cited_files):
            raise AssertionError(
                "Grounded answer did not cite an uploaded finance source"
            )
        if not re.search(r"\\[S[1-9][0-9]*\\]", answer_text):
            raise AssertionError("Grounded answer did not include a citation marker")

        ungranted_results = _search(client, ungranted_token, question)
        if any(
            result.get("filename") in expected_filenames
            for result in ungranted_results
        ):
            raise AssertionError(
                "An ungranted same-workspace user retrieved a restricted document"
            )

        cross_workspace_results = _search(client, cross_workspace_token, question)
        if any(
            result.get("filename") in expected_filenames
            for result in cross_workspace_results
        ):
            raise AssertionError("A different workspace retrieved a finance document")

    print("Finance demo passed.")
    print(f"- Uploaded synthetic documents: {len(uploaded)}")
    print("- Authorized reader: grounded answer and source citation returned")
    print("- Same-workspace user without ACL: no restricted source returned")
    print("- Different workspace: no restricted source returned")
    print("- No bearer tokens or document contents were printed")


if __name__ == "__main__":
    main()
