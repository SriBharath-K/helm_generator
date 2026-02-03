from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.exceptions import RequestValidationError
from backend.schemas import InputModel
from backend.generator import package_chart
from backend.config import STATIC_CHART_PATH
from backend.utils import ValidationError

app = FastAPI(title="Helm Chart Generator")


@app.exception_handler(ValidationError)
async def validation_exception_handler(request: Request, exc: ValidationError):
    return JSONResponse(status_code=400, content={
        "error": "ValidationError",
        "message": exc.message,
        "field": exc.field,
        "hint": exc.hint
    })


@app.exception_handler(RequestValidationError)
async def request_validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = exc.errors()
    if not errors:
        return JSONResponse(status_code=400, content={"error": "ValidationError", "message": "Invalid request payload.", "field": "request", "hint": None})
    first = errors[0]
    loc = first.get('loc', [])
    field = '.'.join(str(p) for p in loc if p != 'body')
    message = first.get('msg', 'Invalid value')
    return JSONResponse(status_code=400, content={"error": "ValidationError", "message": message, "field": field, "hint": None})


@app.post('/api/helm/generate')
async def generate_chart(data: InputModel):
    try:
        buf, filename = package_chart(data)
    except FileNotFoundError as e:
        raise ValidationError(
            str(e),
            'server.static_chart',
            f'Expected path: {STATIC_CHART_PATH}'
        )

    headers = {
        'Content-Type': 'application/gzip',
        'Content-Disposition': f'attachment; filename="{filename}"'
    }
    return StreamingResponse(buf, media_type='application/gzip', headers=headers)
