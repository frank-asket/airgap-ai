import logging
import os
import time

from app.documents import repository, storage

logger = logging.getLogger(__name__)


def process_deletion_batch(
    *, batch_size: int = 10, lease_seconds: int = 60
) -> tuple[int, int]:
    jobs = repository.claim_document_deletions(
        batch_size=batch_size, lease_seconds=lease_seconds
    )
    completed = 0
    failed = 0
    for job_id, storage_key, attempts in jobs:
        try:
            storage.delete_document(storage_key)
            repository.complete_document_deletion(job_id=job_id)
            completed += 1
        except ValueError as exc:
            repository.fail_document_deletion(
                job_id=job_id, error=f"{type(exc).__name__}: {exc}"
            )
            failed += 1
            logger.exception("Document cleanup job %s contains an invalid key", job_id)
        except Exception as exc:
            delay = min(300, 2 ** min(attempts, 8))
            repository.retry_document_deletion(
                job_id=job_id,
                error=f"{type(exc).__name__}: {exc}",
                delay_seconds=delay,
            )
            failed += 1
            logger.exception("Document cleanup job %s will be retried", job_id)
    return completed, failed


def main() -> None:
    poll_seconds = max(1.0, float(os.getenv("CLEANUP_POLL_SECONDS", "5")))
    batch_size = max(1, int(os.getenv("CLEANUP_BATCH_SIZE", "10")))
    lease_seconds = max(10, int(os.getenv("CLEANUP_LEASE_SECONDS", "60")))
    logger.info("Document cleanup worker started")
    while True:
        completed, failed = process_deletion_batch(
            batch_size=batch_size, lease_seconds=lease_seconds
        )
        if completed or failed:
            logger.info(
                "Document cleanup batch finished: completed=%s failed=%s",
                completed,
                failed,
            )
        if completed + failed == 0:
            time.sleep(poll_seconds)


if __name__ == "__main__":
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    main()
