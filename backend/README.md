Helm Chart Generator API

Run:

```powershell
# create and activate venv (Windows PowerShell)
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app:app --host 0.0.0.0 --port 8000
```

POST /generate - Accepts JSON per platform contract and returns `.tgz` Helm chart for download.

Notes:
- The static chart directory defaults to `../helm/` (next to this backend folder). Make sure the static chart exists there.
- The service is stateless and creates the package in-memory.
