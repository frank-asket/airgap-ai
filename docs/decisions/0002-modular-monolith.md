# ADR 0002: Start with a modular monolith

- **Status:** Accepted
- **Date:** 2026-12-09

## Context

The initial scope is a focused enterprise document-intelligence product. Prematurely splitting the system into multiple independently deployed services would increase operational complexity before scale or team boundaries are known.

## Decision

Start with a modular FastAPI application and separate runtime dependencies only where there is a clear operational reason, such as local model serving or database persistence.

## Consequences

- Keep domain boundaries explicit in code.
- Define interfaces for inference, storage, retrieval, and identity.
- Extract services only when scaling, isolation, or deployment requirements justify it.
