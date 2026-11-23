"""Worker process entrypoint stub for InstaVibe (TRD §3, Phase 1)."""

import logging
import signal
import sys
import time

from backend.app.core.config import get_settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [worker] %(message)s",
)
logger = logging.getLogger("instavibe.worker")


class WorkerLoop:
    def __init__(self) -> None:
        self.running = True
        self.settings = get_settings()

    def stop(self, *args) -> None:
        logger.info("Worker received shutdown signal. Stopping...")
        self.running = False

    def run(self) -> None:
        logger.info(
            "InstaVibe worker starting (environment=%s, demo_mode=%s)",
            self.settings.APP_ENV,
            self.settings.DEMO_MODE,
        )
        signal.signal(signal.SIGINT, self.stop)
        signal.signal(signal.SIGTERM, self.stop)

        try:
            while self.running:
                logger.debug("Worker idle loop tick...")
                time.sleep(1.0)
        except Exception:
            logger.exception("Worker loop encountered unexpected error.")
            sys.exit(1)
        finally:
            logger.info("Worker stopped cleanly.")


if __name__ == "__main__":
    worker = WorkerLoop()
    worker.run()
