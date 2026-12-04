# AI_REVIEW.md

AI used: Claude. I gave it my API `Dockerfile`, my `ffmpeg/Dockerfile` and my `docker-compose.yml` and asked for a review of image size, running as root, layer caching and secrets.

## Image size

Measured with `docker images` after `docker compose build`.

| Image | Before | After |
|---|---|---|
| api | 161MB | 157MB |
| ffmpeg | 186MB | 56.2MB |

## Review

For each suggestion: what the AI proposed, whether I accepted or rejected it, and why.

| # | Suggestion | Verdict |
|---|---|---|
| 1 | Run both containers as a non-root user (same UID in both, `/shared` owned by it) | Accepted |
| 2 | Use a smaller base image for FFmpeg (Alpine instead of Debian) | Accepted. Significantly reduced image size of ffmpeg |
| 3 | Split test dependencies out of the API image (multi-stage with a test target) | Reject. Q7 requires docker compose run api pytest, so pytest, pytest-cov, httpx and tests/ have to be in the image compose builds. |
| 4 | Drop `scikit-image` and write my own SSIM to avoid scipy | Reject. It saves a lot of space, but a hand-written SSIM risks wrong results in /battle, and correctness is worth more than the size (186MB -> 56.2MB) |
| 5 | Multi-stage build for the API image | Reject |
| 6 | Pin versions in `requirements.txt` and use a specific Python tag | added versions to `requirements.txt` but not the Python tag because it would require manual updates for security patches. |
| 7 | BuildKit pip cache mount | Reject. My layer order is is requirements first, then code. So builds are fast already. This is just a small tweak. |
| 8 | Set `PYTHONUNBUFFERED=1` and `PYTHONDONTWRITEBYTECODE=1` | accepted. logs show immediately and no .pyc files are written (a tidiness and debugging benefit) |
| 9 | Remove the unused `WORKDIR /data` in the FFmpeg Dockerfile | Accept - it was unused |
| 10 | Keep secrets out of `ENV`/`ARG`; add `.env*`, `.git`, `.venv` and caches to `.dockerignore` and `.gitignore` | Reject. There are no secrets in my files till now. But would be wise to accept it if there will be secrets. |
| 11 | Bind the API port to localhost (`127.0.0.1:8000:8000`) | Accept - API isn't exposed to my network - good for Q10 |
| 12 | Compose hardening: `no-new-privileges`, `cap_drop: [ALL]`, `read_only: true` | Accept for no-new-privileges and cap_drop. read_only works for ffmpeg (it only writes to /shared), but reject it for api: pytest writes .coverage and .pytest_cache, and uploads use /tmp. |
| 13 | Resource limits (for example `mem_limit: 1g` on ffmpeg) | Accept - good for Q10. |

## Findings with no change needed

- **Layer caching:** the API Dockerfile already copies and installs `requirements.txt` before the code, so code changes don't reinstall packages. The FFmpeg Dockerfile already uses `--no-install-recommends` and removes the apt lists in the same layer.
- **Secrets:** there are no secrets in the Dockerfiles or the compose file.
