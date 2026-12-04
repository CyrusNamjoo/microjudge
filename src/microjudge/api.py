"""HTTP API for MicroJudge (FastAPI).

    python -m microjudge.api --policy configs/policy.json --mode fast --port 8000

Endpoints:
  POST /verify  {"document": "...", "claim": "...", "question": null} -> verdict JSON
  GET  /health  -> {"status": "ok", "mode": ..., "models_loaded": ...}
  GET  /stats   -> rolling abstain / stage-2 rates and latency (re-fit the policy if they drift)
"""

from __future__ import annotations

import argparse

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from microjudge.service import MicroJudge

MAX_DOC_CHARS = 200_000


class VerifyRequest(BaseModel):
    document: str = Field(..., description="Source text the claim must be grounded in")
    claim: str = Field(..., description="AI-generated statement to check")
    question: str | None = Field(None, description="Optional user question the claim answers")


class VerifyResponse(BaseModel):
    verdict: str
    p_supported: float
    stage: int
    escalate: bool
    latency_ms: float
    mode: str


def create_app(judge: MicroJudge) -> FastAPI:
    app = FastAPI(title="MicroJudge", version="0.1.0",
                  description="Checks whether an AI answer is supported by a source document; abstains when unsure.")

    @app.post("/verify", response_model=VerifyResponse)
    def verify(req: VerifyRequest):
        if len(req.document) > MAX_DOC_CHARS:
            raise HTTPException(413, f"document longer than {MAX_DOC_CHARS} characters")
        try:
            return judge.check(req.document, req.claim, req.question)
        except ValueError as e:
            raise HTTPException(422, str(e)) from e

    @app.get("/health")
    def health():
        return {"status": "ok", "mode": judge.mode, "models_loaded": sorted(judge._verifiers)}

    @app.get("/stats")
    def stats():
        return judge.stats()

    return app


def main(argv=None) -> int:
    import uvicorn

    ap = argparse.ArgumentParser(description="Run the MicroJudge HTTP API")
    ap.add_argument("--policy", default="configs/policy.json")
    ap.add_argument("--mode", choices=["fast", "accurate"], default="fast")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--no-warmup", action="store_true", help="load models on first request instead of at start")
    args = ap.parse_args(argv)
    judge = MicroJudge.from_policy(args.policy, args.mode)
    if not args.no_warmup:
        judge.warm_up()
    uvicorn.run(create_app(judge), host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
