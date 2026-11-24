"""Worker entrypoint."""

from backend.app.worker.worker import WorkerLoop

if __name__ == "__main__":
    worker = WorkerLoop()
    worker.run()
