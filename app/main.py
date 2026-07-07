from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import JSONResponse

from app.config import settings
from app.exceptions import DomainError
from app.features.pull_requests import api as pull_requests_api
from app.features.shared.schemas import ErrorEnvelope, ErrorResponse
from app.features.stats import api as stats_api
from app.features.teams import api as teams_api
from app.features.users import api as users_api


async def health() -> dict[str, str]:
    return {"status": "ok"}


async def domain_error_handler(_: Request, exc: DomainError) -> JSONResponse:
    payload = ErrorResponse(error=ErrorEnvelope(code=exc.code, message=exc.message))
    return JSONResponse(status_code=exc.status_code, content=payload.model_dump())


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name, version="1.0.0")
    api_v1 = APIRouter(prefix="/api/v1")
    api_v1.include_router(teams_api.router)
    api_v1.include_router(users_api.router)
    api_v1.include_router(pull_requests_api.router)
    api_v1.include_router(stats_api.router)

    app.include_router(api_v1)
    app.add_api_route("/api/v1/health", health, methods=["GET"], tags=["Health"])
    app.add_exception_handler(DomainError, domain_error_handler)

    return app


app = create_app()
