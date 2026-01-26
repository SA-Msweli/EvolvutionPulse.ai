EvolvutionPulse.ai — Backend (FastAPI)

Quickstart (local):

1. Copy `.env.example` to `.env` and fill keys.
2. Start dependencies:

```bash
docker-compose up -d postgres redis
```

3. Build backend image and run:

```bash
docker-compose build backend
docker-compose up backend
```

4. Visit http://localhost:8000/health

Notes:
- This is a minimal skeleton. Replace `app/core/gemini_client.py` with the official Gemini SDK integration and add proper background workers, migrations, and auth.
- Use the `/api/opik/export` endpoint as a stub for exporting experiment results to judges.
