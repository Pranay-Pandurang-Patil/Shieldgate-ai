from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

from fastapi import FastAPI, Request
from starlette.responses import Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from firewall import AuditStore, scan_text
from firewall.gemini_client import GEMINI_MODEL, generate_response

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"


class ScanRequest(BaseModel):
    text: str = Field(default="", max_length=100_000)
    client_id: Optional[str] = Field(default=None, max_length=100)


class ChatMessage(BaseModel):
    # Clients cannot submit privileged system messages.
    role: Literal["user", "assistant"] = "user"
    content: str = Field(default="", max_length=12_000)


class ChatCompletionRequest(BaseModel):
    model: Optional[str] = None
    messages: List[ChatMessage] = Field(
        default_factory=list,
        min_length=1,
        max_length=20,
    )
    client_id: Optional[str] = Field(default=None, max_length=100)


def create_app(db_path: str | None = None) -> FastAPI:
    app = FastAPI(
        title="SHIELDGATE AI - Industrial AI Security Gateway",
        version="2.0.0",
    )

    @app.middleware("http")
    async def limit_request_body(request: Request, call_next):
        if not (
            request.url.path.startswith("/api/") or request.url.path.startswith("/v1/")
        ):
            return await call_next(request)

        max_body_size = 1_000_000
        body = await request.body()

        if len(body) > max_body_size:
            return JSONResponse(
                status_code=413,
                content={"error": "Request body exceeds the 1 MB limit."},
            )

        return await call_next(request)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

    store = AuditStore(db_path or os.getenv("GUARDRAIL_DB_PATH", "guardrail_logs.db"))

    @app.get("/", response_class=HTMLResponse)
    def dashboard(request: Request):
        return templates.TemplateResponse(
            request=request,
            name="dashboard.html",
            context={
                "stats": store.stats(),
                "logs": store.recent_logs(limit=20),
            },
        )

    @app.get("/api/stats")
    def api_stats() -> Dict[str, Any]:
        return store.stats()

    @app.get("/api/logs")
    def api_logs(limit: int = 25) -> Dict[str, Any]:
        safe_limit = max(1, min(limit, 100))
        return {"logs": store.recent_logs(limit=safe_limit)}

    @app.post("/v1/guard/scan")
    def guard_scan(payload: ScanRequest, request: Request):
        start = time.perf_counter()

        client_host = request.client.host if request.client else "local"
        client_id = payload.client_id or client_host

        result = scan_text(payload.text)

        latency_ms = (time.perf_counter() - start) * 1000.0

        log_id = store.log_event(
            client_id=client_id,
            endpoint="/v1/guard/scan",
            raw_prompt=payload.text,
            redacted_prompt=result.redacted_text,
            decision=result.decision,
            risk_score=result.risk_score,
            severity=result.severity,
            rule_ids=[m.rule_id for m in result.matches],
            latency_ms=latency_ms,
        )

        return {
            "log_id": log_id,
            "latency_ms": round(latency_ms, 2),
            **result.to_dict(),
        }

    @app.post("/v1/chat/completions")
    async def guarded_chat_completions(
        payload: ChatCompletionRequest,
        request: Request,
    ):
        start = time.perf_counter()

        client_host = request.client.host if request.client else "local"
        client_id = payload.client_id or client_host

        if not payload.messages:
            return JSONResponse(
                status_code=400,
                content={"error": "At least one message is required."},
            )

        combined_length = sum(len(message.content) for message in payload.messages)

        if combined_length > 50_000:
            return JSONResponse(
                status_code=413,
                content={
                    "error": "Combined message content exceeds the 50,000 character limit."
                },
            )

        # -------------------------------------------------
        # STAGE 1: INPUT SECURITY INSPECTION
        # -------------------------------------------------

        combined_input = "\n".join(message.content for message in payload.messages)

        input_scan = scan_text(combined_input)

        # -------------------------------------------------
        # STAGE 2: BLOCK OR FLAG SUSPICIOUS REQUESTS
        # -------------------------------------------------

        if input_scan.decision in ("BLOCK", "FLAG"):
            latency_ms = (time.perf_counter() - start) * 1000.0

            log_id = store.log_event(
                client_id=client_id,
                endpoint="/v1/chat/completions",
                raw_prompt=combined_input,
                redacted_prompt=input_scan.redacted_text,
                decision=input_scan.decision,
                risk_score=input_scan.risk_score,
                severity=input_scan.severity,
                rule_ids=[m.rule_id for m in input_scan.matches],
                latency_ms=latency_ms,
            )

            status_code = 403 if input_scan.decision == "BLOCK" else 422

            return JSONResponse(
                status_code=status_code,
                content={
                    "error": "Request rejected by SHIELDGATE AI.",
                    "log_id": log_id,
                    "decision": input_scan.decision,
                    "risk_score": input_scan.risk_score,
                    "severity": input_scan.severity,
                    "matches": [m.__dict__ for m in input_scan.matches],
                    "message": (
                        "The request contains content that violates "
                        "the security policy. It was not forwarded "
                        "to Gemini."
                    ),
                },
            )

        # -------------------------------------------------
        # STAGE 3: SANITIZE APPROVED MESSAGES
        # -------------------------------------------------

        sanitized_messages = []

        for message in payload.messages:
            message_scan = scan_text(message.content)

            sanitized_messages.append(
                {
                    "role": message.role,
                    "content": message_scan.redacted_text,
                }
            )

        # -------------------------------------------------
        # STAGE 4: FORWARD APPROVED REQUEST TO GEMINI
        # -------------------------------------------------

        try:
            gemini_response = await generate_response(
                messages=sanitized_messages,
            )

        except Exception:
            latency_ms = (time.perf_counter() - start) * 1000.0

            store.log_event(
                client_id=client_id,
                endpoint="/v1/chat/completions",
                raw_prompt=combined_input,
                redacted_prompt=input_scan.redacted_text,
                decision="ERROR",
                risk_score=input_scan.risk_score,
                severity=input_scan.severity,
                rule_ids=[m.rule_id for m in input_scan.matches],
                latency_ms=latency_ms,
            )

            return JSONResponse(
                status_code=502,
                content={
                    "error": "The upstream AI service could not "
                    "complete the request.",
                    "decision": "ERROR",
                },
            )

        # -------------------------------------------------
        # STAGE 5: INSPECT GEMINI OUTPUT
        # -------------------------------------------------

        output_scan = scan_text(gemini_response)

        # Never return suspicious model output to the client.
        if output_scan.decision in ("BLOCK", "FLAG"):
            safe_response = (
                "SHIELDGATE AI withheld this response because "
                "the generated content did not pass security inspection."
            )
            final_decision = output_scan.decision
        else:
            safe_response = output_scan.redacted_text
            final_decision = "ALLOW"

        # -------------------------------------------------
        # STAGE 6: AUDIT LOGGING
        # -------------------------------------------------

        latency_ms = (time.perf_counter() - start) * 1000.0

        max_score = max(
            input_scan.risk_score,
            output_scan.risk_score,
        )

        overall_severity = (
            output_scan.severity
            if output_scan.risk_score > input_scan.risk_score
            else input_scan.severity
        )

        all_rules = sorted(
            {match.rule_id for match in input_scan.matches + output_scan.matches}
        )

        log_id = store.log_event(
            client_id=client_id,
            endpoint="/v1/chat/completions",
            raw_prompt=combined_input,
            redacted_prompt=input_scan.redacted_text,
            decision=final_decision,
            risk_score=max_score,
            severity=overall_severity,
            rule_ids=all_rules,
            latency_ms=latency_ms,
        )

        # -------------------------------------------------
        # STAGE 7: RETURN OPENAI-COMPATIBLE RESPONSE
        # -------------------------------------------------

        return {
            "id": f"guard-{log_id}",
            "object": "chat.completion",
            "model": GEMINI_MODEL,
            "decision": final_decision,
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": safe_response,
                    },
                    "finish_reason": "stop",
                }
            ],
            "guardrail": {
                "log_id": log_id,
                "input_decision": input_scan.decision,
                "input_risk_score": input_scan.risk_score,
                "output_decision": output_scan.decision,
                "output_risk_score": output_scan.risk_score,
                "severity": overall_severity,
                "latency_ms": round(latency_ms, 2),
                "output_withheld": output_scan.decision != "ALLOW",
                "matches": all_rules,
            },
        }

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app:app",
        host="127.0.0.1",
        port=5050,
        reload=False,
    )
