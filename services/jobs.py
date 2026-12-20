import threading
import uuid


class JobStore:
    """Background jobs with progress, kept in memory (lost when the server restarts)."""

    def __init__(self):
        self._jobs = {}
        self._lock = threading.Lock()

    def create(self, total):
        job_id = uuid.uuid4().hex[:12]
        with self._lock:
            self._jobs[job_id] = {
                "status": "running", "step": 0, "total": total,
                "message": "Queued", "result": None,
            }
        return job_id

    def get(self, job_id):
        with self._lock:
            job = self._jobs.get(job_id)
            return dict(job) if job else None

    def _update(self, job_id, **fields):
        with self._lock:
            self._jobs[job_id].update(fields)

    def run(self, job_id, work):
        """Run work(progress) in a background thread; work returns the result dictionary."""
        total = self.get(job_id)["total"]

        def progress(step, message):
            self._update(job_id, step=step, message=message)

        def target():
            try:
                result = work(progress)
            except TimeoutError:
                self._update(job_id, status="error",
                             message="The video took too long to process. Try a shorter length.")
            except RuntimeError:
                self._update(job_id, status="error",
                             message="FFmpeg could not process this file. Is it a valid video?")
            except Exception as error:
                self._update(job_id, status="error", message=f"Unexpected error: {error}")
            else:
                self._update(job_id, status="done", step=total, message="Done", result=result)

        threading.Thread(target=target, daemon=True).start()
