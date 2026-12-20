"""Safe HTTP error mapping."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from agenthub.agent.service import AgentConfigurationError, AgentExecutionError
from agenthub.repositories.data import DataRepositoryError


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AgentConfigurationError)
    async def configuration_error(
        request: Request,
        exc: AgentConfigurationError,
    ) -> JSONResponse:
        del request
        return JSONResponse(
            status_code=503,
            content={"code": "openai_not_configured", "message": str(exc)},
        )

    @app.exception_handler(AgentExecutionError)
    async def execution_error(request: Request, exc: AgentExecutionError) -> JSONResponse:
        del request
        return JSONResponse(
            status_code=502,
            content={"code": "agent_execution_failed", "message": str(exc)},
        )

    @app.exception_handler(DataRepositoryError)
    async def data_error(request: Request, exc: DataRepositoryError) -> JSONResponse:
        del request, exc
        return JSONResponse(
            status_code=500,
            content={
                "code": "company_data_unavailable",
                "message": "Company data is temporarily unavailable.",
            },
        )
