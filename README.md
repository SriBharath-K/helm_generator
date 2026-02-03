Helm Chart Generator

Run locally (Windows PowerShell):

```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
uvicorn main:app --reload
```

Run with Docker:

```powershell
# build image
docker build -t helm-generator .
# run container
docker run -p 8000:8000 helm-generator
```

Or with docker-compose:

```powershell
docker-compose up --build
```

API endpoint: `POST /generate` accepts the structured JSON payload and returns a `.tgz` Helm chart.

Static chart location

The service expects the static Helm chart to be available under `helm/` in the repository root or under `helm_templates/api-app/`. If your chart lives elsewhere, update `backend/generator.py` -> `locate_static_chart()`.
