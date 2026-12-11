# Offline deployment and verification

## Objective

Deploy NYA Intelligence on customer-controlled infrastructure without requiring runtime access to public services. This is a verification target, not a current security claim. A local Docker Compose stack, local model, or populated cache does not by itself prove an air gap.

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


## Build an offline release bundle

Build the release on a connected, trusted build host. Use a dedicated environment file with valid non-production packaging credentials. The packager reads that file for Compose interpolation but never copies it into the bundle.

```bash
# From the repository root. Keep the output outside this checkout.
python apps/api/scripts/package_offline_release.py \
  --env-file .env \
  --output /tmp/nya-intelligence-release-0.1.0 \
  --version 0.1.0

# Optional: stage a previously downloaded and reviewed Ollama model store.
python apps/api/scripts/package_offline_release.py \
  --env-file .env \
  --output /tmp/nya-intelligence-release-0.1.0 \
  --version 0.1.0 \
  --models-dir /path/to/staged/ollama-models
```

The packager builds local services, pulls external service images for every Compose profile, saves all resolved images to `images/images.tar`, records image IDs/tags/repo digests, copies the Compose file and required migration/realm inputs, and creates the SHA-256 manifest. It uses the fixed Compose project name `airgap-ai` so Compose-generated image names remain stable at installation. It does not copy the operator's `.env` file. Review the bundle and its size before transferring it.

The optional model directory is copied as supplied. The packager does not fetch, transform, or validate model files, licenses, or model provenance. Do not point it at a live Ollama volume while inference is running. Stage a consistent model snapshot first and record the model name, digest, source, license, and snapshot procedure separately.

### Install on a disconnected host

Copy the complete release directory to the target host. Install Docker Engine and the Docker Compose plugin before disconnecting it. Transfer any required host packages and their verified dependencies separately.

```bash
cd /path/to/nya-intelligence-release-0.1.0
python tools/release_bundle.py verify --directory .
docker image load --input images/images.tar

# Create a private operator env file from the template. Set strong unique secrets.
cp .env.example .env
# Edit .env before starting the services.

docker compose --project-name airgap-ai --env-file .env \
  --profile inference up -d ollama

# If a reviewed models/ directory was included, copy its contents into the
# running Ollama container's model store before starting the API.
OLLAMA_ID=$(docker compose --project-name airgap-ai --env-file .env ps -q ollama)
if [ -d models ]; then
  docker exec "$OLLAMA_ID" mkdir -p /root/.ollama/models
  tar -C models -cf - . | docker exec -i "$OLLAMA_ID" \
    tar -C /root/.ollama/models -xf -
fi

docker compose --project-name airgap-ai --env-file .env \
  --profile inference up -d --no-build --pull never
```

The example above assumes the deployment uses the Ollama inference profile. If identity is provided by the bundled Keycloak development profile, it must be configured for production before use; the current Compose Keycloak command is explicitly development-only. A production deployment must use an approved identity configuration and must test its realm/client bootstrap while disconnected.

The bundle's checksum manifest is not a signature. Until a signed manifest and independently distributed verification key are implemented, transfer the bundle over an authenticated channel and verify its checksum through a separate trusted channel. Do not treat this procedure as proof of air-gap isolation. Capture DNS, firewall, and packet evidence on the actual target host.


## Sign and verify a release

Install a pinned Cosign release on the trusted release workstation. Keep the private key in a protected signing environment. Do not put the private key in the repository, release directory, container image, or transfer media.

Create a key pair once, using the organization's approved key-management procedure:

```bash
cosign generate-key-pair
```

Store `cosign.key` in the protected signing environment. Distribute `cosign.pub` to deployment operators through a separate trusted channel. The public key must not be accepted merely because it arrived beside the release bundle.

After packaging, sign the verified manifest. Store the detached signature outside the bundle:

```bash
python tools/release_signing.py sign \
  --bundle /tmp/nya-intelligence-release-0.1.0 \
  --key /secure/signing/cosign.key \
  --signature /secure/transfer/nya-intelligence-release-0.1.0.sig
```

Transfer the bundle, detached signature, and public key as separate items. On the disconnected host, verify the signature first and then verify the complete bundle inventory:

```bash
python tools/release_signing.py verify \
  --bundle /media/nya-intelligence-release-0.1.0 \
  --public-key /trusted-keys/cosign.pub \
  --signature /media/nya-intelligence-release-0.1.0.sig
```

The signing helper refuses to sign a bundle whose SHA-256 inventory does not verify. Verification authenticates the manifest against the supplied public key, then checks every file against the manifest. The signature is detached and must remain outside the bundle so it does not change the signed inventory.

This implementation uses Cosign's key-pair blob-signing mode. It does not establish organizational key custody, key rotation, revocation, timestamping, or a trusted build provenance chain. Those controls must be defined and operated by the release owner. Pin and verify the Cosign binary version used by both the signer and verifier.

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
