from __future__ import annotations

from contextlib import AsyncExitStack, asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse

from starlette.types import ASGIApp, Receive, Scope, Send

from app.api.routes import api_router
from app.core.config import get_settings
from app.core.exceptions import SpendPilotError
from app.mcp_server.auth import MCPBearerAuthMiddleware
from app.mcp_server.server import build_mcp_server, mcp_server


class MCPPathNormalizerMiddleware:
    """Rewrite exact /mcp to /mcp/ before Starlette routing to avoid HTTP 307 redirects.

    Claude custom connectors normalize /mcp/ to /mcp and expect direct HTTP 200/401
    responses without redirect hops.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope.get("path") == "/mcp":
            scope = dict(scope)
            scope["path"] = "/mcp/"
            scope["raw_path"] = b"/mcp/"
        await self.app(scope, receive, send)


def create_app(*, use_fresh_mcp: bool = False) -> FastAPI:
    settings = get_settings()
    active_mcp = build_mcp_server() if use_fresh_mcp else mcp_server
    mcp_asgi = MCPBearerAuthMiddleware(active_mcp.streamable_http_app())

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with AsyncExitStack() as stack:
            await stack.enter_async_context(active_mcp.session_manager.run())
            yield

    app = FastAPI(
        title="SpendPilot API",
        description=(
            "Intelligent Procurement. Controlled Spending. "
            "Deterministic REST API and remote MCP server (Streamable HTTP at /mcp) "
            "for vendor comparison, budget validation, human-in-the-loop approvals, "
            "PO generation, and audit trails. Contains no AI models or LLM inference."
        ),
        version="0.3.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(MCPPathNormalizerMiddleware)

    @app.exception_handler(SpendPilotError)
    async def spendpilot_exception_handler(request: Request, exc: SpendPilotError):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.error_code,
                    "message": exc.message,
                    "details": exc.details,
                }
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        safe_errors = []
        for err in exc.errors():
            safe_errors.append(
                {
                    "loc": [str(part) for part in err.get("loc", ())],
                    "msg": str(err.get("msg", "Invalid input")),
                    "type": str(err.get("type", "value_error")),
                }
            )
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "REQUEST_VALIDATION_ERROR",
                    "message": "Invalid request payload",
                    "details": {"errors": safe_errors},
                }
            },
        )

    @app.get("/", tags=["Root"])
    def root(request: Request):
        accept = request.headers.get("accept", "")
        if "text/html" in accept and "application/json" not in accept:
            return HTMLResponse(
                content=(
                    "<!doctype html><html><head><title>SpendPilot</title>"
                    "<style>body{font-family:system-ui,sans-serif;max-width:640px;margin:48px auto;padding:0 20px;color:#0f172a}"
                    "a{color:#2563eb}code{background:#f1f5f9;padding:2px 6px;border-radius:4px}</style></head>"
                    "<body><h1>SpendPilot</h1><p><strong>Intelligent Procurement. Controlled Spending.</strong></p>"
                    "<p>Backend REST API and remote MCP server are running (frontend UI coming in Phase 4).</p>"
                    "<ul><li><a href='/docs'>Swagger API Docs (/docs)</a></li>"
                    "<li><a href='/api/v1/health'>Health Check (/api/v1/health)</a></li>"
                    "<li>MCP Streamable HTTP endpoint: <code>/mcp</code> (Bearer auth required)</li></ul>"
                    "</body></html>"
                )
            )
        return {
            "service": settings.APP_NAME,
            "tagline": "Intelligent Procurement. Controlled Spending.",
            "api_version": "v1",
            "docs": "/docs",
            "health": "/api/v1/health",
            "mcp_endpoint": "/mcp",
        }

    app.include_router(api_router)
    app.mount("/mcp", mcp_asgi)
    return app


app = create_app()
