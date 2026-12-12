# MechWorks — Production-oriented release candidate

A workshop asset, preventive maintenance, work-order and inventory management app.

## Run with Docker (recommended for a reproducible deployment)
1. Copy `.env.example` to `.env`.
2. Set `MECHWORKS_ADMIN_PASSWORD` to a unique password of at least 12 characters.
3. Run `docker compose up --build`.
4. Open `http://localhost:8501` and sign in as `admin`.

## Run locally
Python 3.11 recommended:
```bash
python -m venv .venv
# activate the environment
pip install -r requirements.txt
# Set MECHWORKS_ADMIN_PASSWORD in your environment (12+ chars)
streamlit run app.py
```
The first launch creates the admin account only when the environment password is configured. No default password is shipped.

## Tests
```bash
pytest -q
```
CI runs the test suite on pushes and pull requests.

## Operations
- Persistent SQLite storage is configured with `MECHWORKS_DATA_DIR`.
- Admins can export database backups and restore validated SQLite backups.
- Backups should be encrypted, stored off-device and tested periodically.
- Configure HTTPS and restrict access before exposing the service publicly.

## Scope and limitations
This is a production-oriented release candidate, not a certified enterprise CMMS. It has not received an independent security audit, penetration test, load test, accessibility audit or field validation. SQLite is suitable for a small single-instance workshop deployment; multi-site/high-concurrency deployments should use a managed database and a stronger identity/access layer. Validate all operational records before relying on them for safety-critical maintenance decisions.

## AI assistance and project provenance
This codebase was prepared with AI assistance. Contributors should understand, review and genuinely modify the code before representing their own contributions. Never fabricate authorship, history, benchmarks or acceptance claims.
