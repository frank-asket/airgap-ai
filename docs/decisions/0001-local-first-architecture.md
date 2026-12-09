# ADR 0001: Local-first architecture

- **Status:** Accepted
- **Date:** 2026-12-09

## Context

The target organizations need AI-assisted workflows while maintaining control over sensitive documents and inference infrastructure. The initial product must be demonstrable on a developer workstation and evolve toward controlled offline deployment.

## Decision

Build a local-first application with a FastAPI backend, a replaceable inference adapter, local document processing, and customer-controlled persistence. External inference and hosted data services are not part of the offline deployment profile.

## Consequences

- Local model quality and hardware capacity must be benchmarked.
- Model, embedding, and application assets need a controlled offline distribution process.
- Identity, observability, updates, and backups must not silently depend on cloud services.
- Local-first design does not itself establish air-gap security; network isolation must be independently tested.
