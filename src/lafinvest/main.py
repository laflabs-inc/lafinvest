from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import asdict

from fastapi import FastAPI, HTTPException, Request, status

from lafinvest.api.schemas import (
    FindingSchema,
    MessageSchema,
    ModelSchema,
    ResponseCreateRequest,
    ResponseSchema,
    VerificationResultSchema,
    VerificationSchema,
    VerificationSummarySchema,
)
from lafinvest.application.services import ResponseService, new_id
from lafinvest.domain.models import Response, Verification
from lafinvest.infrastructure.memory import (
    InMemoryResponseRepository,
    InMemoryVerificationRepository,
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.response_service = ResponseService(
        InMemoryResponseRepository(), InMemoryVerificationRepository()
    )
    yield


def response_output(response: Response, verification: Verification) -> ResponseSchema:
    summary = VerificationSummarySchema(**asdict(verification.summary))
    findings = [FindingSchema(**asdict(finding)) for finding in verification.findings]
    return ResponseSchema(
        id=response.id,
        created_at=response.created_at,
        completed_at=response.completed_at,
        model=response.model,
        metadata=response.metadata,
        output=[
            VerificationResultSchema(
                id=new_id("item"),
                verification_id=verification.id,
                status=verification.status,
                score=verification.score,
                summary=summary,
            ),
            *findings,
            MessageSchema(
                id=new_id("msg"),
                content=[{"type": "output_text", "text": response.output_text}],
            ),
        ],
    )


def verification_output(verification: Verification) -> VerificationSchema:
    return VerificationSchema(
        id=verification.id,
        status=verification.status,
        score=verification.score,
        policy=verification.policy,
        checks=list(verification.checks),
        summary=VerificationSummarySchema(**asdict(verification.summary)),
        findings=[FindingSchema(**asdict(finding)) for finding in verification.findings],
        as_of=verification.as_of,
        created_at=verification.created_at,
        engine={"version": verification.engine_version},
    )


def create_app() -> FastAPI:
    app = FastAPI(
        title="Lafinvest Verify API",
        version="0.1.0",
        description="Evidence-backed financial AI verification infrastructure.",
        lifespan=lifespan,
    )

    @app.get("/healthz")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/v1/models", response_model=list[ModelSchema])
    async def models() -> list[ModelSchema]:
        return [ModelSchema(id="lafinvest-verify-1")]

    @app.post(
        "/v1/responses", response_model=ResponseSchema, status_code=status.HTTP_201_CREATED
    )
    async def create_response(request: Request, body: ResponseCreateRequest) -> ResponseSchema:
        service: ResponseService = request.app.state.response_service
        response, verification = await service.create(
            model=body.model,
            input_text=body.input,
            checks=tuple(body.task.checks),
            policy=body.task.policy,
            sources=tuple(body.sources),
            metadata=body.metadata,
        )
        return response_output(response, verification)

    @app.get("/v1/responses/{response_id}", response_model=ResponseSchema)
    async def get_response(request: Request, response_id: str) -> ResponseSchema:
        service: ResponseService = request.app.state.response_service
        response = await service.responses.get(response_id)
        if response is None:
            raise HTTPException(status_code=404, detail="response_not_found")
        verification = await service.verifications.get(response.verification_id)
        if verification is None:
            raise HTTPException(status_code=500, detail="verification_not_found")
        return response_output(response, verification)

    @app.get("/v1/verifications/{verification_id}", response_model=VerificationSchema)
    async def get_verification(request: Request, verification_id: str) -> VerificationSchema:
        service: ResponseService = request.app.state.response_service
        verification = await service.verifications.get(verification_id)
        if verification is None:
            raise HTTPException(status_code=404, detail="verification_not_found")
        return verification_output(verification)

    return app


app = create_app()
