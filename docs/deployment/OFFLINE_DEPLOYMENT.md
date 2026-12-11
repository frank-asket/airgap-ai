# Offline deployment and verification

## Objective

Deploy AirGap AI on customer-controlled infrastructure without requiring runtime access to public services. This is a verification target, not a current security claim. A local Docker Compose stack, local model, or populated cache does not by itself prove an air gap.

## M6 work sequence

1. **Release inventory:** package exact application images, model artifacts, runtime dependencies, database migration set, and configuration templates. Record immutable versions and SHA-256 checksums.
2. **Authenticity:** sign the release manifest with an established signing system such as Cosign. Verify signatures against an independently distributed public key before installation. The SHA-256 manifest tool detects accidental changes; it does not authenticate who produced a bundle.
3. **Disconnected installation:** install on a clean host with external network access disabled from the start. No build-time package downloads, model pulls, image pulls, telemetry, DNS dependency, or hidden bootstrap request may be required.
4. **Egress verification:** inspect host firewall policy, container network membership, DNS requests, outbound connection attempts, and packet captures during startup, inference, document upload, retrieval, and shutdown.
5. **Recovery:** test database and document-store backups, restore to a clean host, interrupted ingestion, worker restart, model-runtime restart, and a controlled signed offline update.
6. **Evidence:** retain host specification, exact image/model digests, manifest and signature verification output, firewall rules, DNS/egress observations, test results, and operator steps.

## Release bundle manifest

The repository includes a deterministic SHA-256 inventory utility:

```bash
cd apps/api
python scripts/release_bundle.py create \
  --directory ../../release-bundle \
  --version 0.1.0
python scripts/release_bundle.py verify \
  --directory ../../release-bundle
```

The manifest lists every regular file except itself. Verification rejects symlinks, missing files, unexpected files, path traversal, size changes, and checksum mismatches. It does not sign the manifest, validate model licenses, scan artifacts for malware, or prove that an image is safe. Use a trusted signature process and an independent release key for authenticity.

## Compose network review

The PDF parser is attached to the dedicated internal parser network. The API also joins the default application network. PostgreSQL, ClamAV, and Ollama are not published to host ports in the current Compose configuration, but that is not proof that the whole host or stack has no egress. Review all network definitions and container-level routes on the target host.

The current Ollama profile is designed for explicit operator-controlled model pulls. Download and verify model files before disconnecting the host. Pin exact model digests and record the model license and provenance. Do not assume a model tag is immutable.

## Acceptance evidence

M6 is not complete until the deployment owner can attach evidence for all of the following:

- A signed manifest verifies against a trusted, independently distributed public key.
- Every image, model, migration, and required dependency is present in the bundle with immutable provenance.
- A clean host installs and starts the stack with WAN access physically or administratively disabled.
- Inference, embedding, ingestion, retrieval, citations, and identity work while disconnected.
- DNS and packet-capture evidence show no unexpected external requests.
- Backup and restore recover both PostgreSQL state and document files consistently.
- Interrupted ingestion and worker/model restarts recover without silent data loss.
- An offline update is authenticated, applied, and rolled back safely.
- Results include host hardware, OS/kernel, container runtime, model digests, and test timestamps.

Never describe the product as air-gapped, disconnected-ready, or production-certified based only on CI. CI validates repeatable code paths, not the customer's host, physical network, firewall, or operator process.
