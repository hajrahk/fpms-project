"""Layer 1B: FastAPI REST API exposing /api/v1/ endpoints backed by FPMSService."""

from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, FastAPI, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from fpms.services.fpms_service import (
    AuthorizationError,
    FPMSService,
    NotFoundError,
    ValidationError,
)

app = FastAPI(
    title="Freelancing Project Management System (FPMS) API",
    description="4-Tier Layered Architecture REST API for FPMS",
    version="1.0.0",
    docs_url="/docs",
)

service = FPMSService()
router = APIRouter(prefix="/api/v1")


@app.exception_handler(AuthorizationError)
async def authorization_handler(_: Request, exc: AuthorizationError) -> JSONResponse:
    return JSONResponse(status_code=status.HTTP_403_FORBIDDEN, content={"detail": str(exc)})


@app.exception_handler(NotFoundError)
async def not_found_handler(_: Request, exc: NotFoundError) -> JSONResponse:
    return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"detail": str(exc)})


@app.exception_handler(ValidationError)
async def validation_handler(_: Request, exc: ValidationError) -> JSONResponse:
    return JSONResponse(status_code=status.HTTP_400_BAD_REQUEST, content={"detail": str(exc)})


class RegisterUserRequest(BaseModel):
    name: str = Field(..., min_length=2)
    email: str = Field(..., min_length=3)
    role: str = Field(..., description="Client, Freelancer, or Admin")
    skills: str = ""


class PostProjectRequest(BaseModel):
    client_id: int
    title: str = Field(..., min_length=2)
    description: str = Field(..., min_length=2)
    budget_usd: float = Field(..., gt=0)


class SubmitProposalRequest(BaseModel):
    freelancer_id: int
    bid_amount_usd: float = Field(..., gt=0)
    cover_letter: str = Field(..., min_length=2)


class AcceptProposalRequest(BaseModel):
    client_id: int


class CreateMilestoneRequest(BaseModel):
    client_id: int
    title: str = Field(..., min_length=2)
    description: str = ""
    amount_usd: float = Field(..., gt=0)
    due_date: str = "2026-12-31"


class SubmitMilestoneRequest(BaseModel):
    freelancer_id: int
    deliverable_note: str = Field(..., min_length=2)


class ApprovePayMilestoneRequest(BaseModel):
    client_id: int
    gateway_name: str = Field(..., description="Stripe or JazzCash")


@router.get("/health", tags=["System"])
def health() -> dict[str, str]:
    return {"status": "ok", "service": "fpms-api"}


@router.get("/users", tags=["Users"])
def get_users() -> dict[str, Any]:
    return {"users": [u.to_dict() for u in service.list_users()]}


@router.post("/users", status_code=status.HTTP_201_CREATED, tags=["Users"])
def create_user(payload: RegisterUserRequest) -> dict[str, Any]:
    user = service.register_user(
        name=payload.name,
        email=payload.email,
        role=payload.role,
        skills=payload.skills,
    )
    return {"user": user.to_dict()}


@router.get("/projects", tags=["Projects"])
def get_projects(status_filter: Optional[str] = None) -> dict[str, Any]:
    return {
        "projects": [p.to_dict() for p in service.list_projects(status=status_filter)]
    }


@router.post("/projects", status_code=status.HTTP_201_CREATED, tags=["Projects"])
def create_project(payload: PostProjectRequest) -> dict[str, Any]:
    project = service.post_project(
        client_id=payload.client_id,
        title=payload.title,
        description=payload.description,
        budget_usd=payload.budget_usd,
    )
    return {"project": project.to_dict()}


@router.get("/projects/{project_id}/proposals", tags=["Proposals"])
def get_project_proposals(project_id: int) -> dict[str, Any]:
    return {
        "proposals": [p.to_dict() for p in service.list_project_proposals(project_id)]
    }


@router.post(
    "/projects/{project_id}/proposals",
    status_code=status.HTTP_201_CREATED,
    tags=["Proposals"],
)
def submit_proposal(project_id: int, payload: SubmitProposalRequest) -> dict[str, Any]:
    proposal = service.submit_proposal(
        freelancer_id=payload.freelancer_id,
        project_id=project_id,
        bid_amount_usd=payload.bid_amount_usd,
        cover_letter=payload.cover_letter,
    )
    return {"proposal": proposal.to_dict()}


@router.post("/proposals/{proposal_id}/accept", tags=["Proposals"])
def accept_proposal(proposal_id: int, payload: AcceptProposalRequest) -> dict[str, Any]:
    project = service.accept_proposal(client_id=payload.client_id, proposal_id=proposal_id)
    return {"project": project.to_dict()}


@router.get("/projects/{project_id}/milestones", tags=["Milestones"])
def get_project_milestones(project_id: int) -> dict[str, Any]:
    return {
        "milestones": [m.to_dict() for m in service.list_project_milestones(project_id)]
    }


@router.post(
    "/projects/{project_id}/milestones",
    status_code=status.HTTP_201_CREATED,
    tags=["Milestones"],
)
def create_milestone(project_id: int, payload: CreateMilestoneRequest) -> dict[str, Any]:
    milestone = service.create_milestone(
        client_id=payload.client_id,
        project_id=project_id,
        title=payload.title,
        description=payload.description,
        amount_usd=payload.amount_usd,
        due_date=payload.due_date,
    )
    return {"milestone": milestone.to_dict()}


@router.post("/milestones/{milestone_id}/submit", tags=["Milestones"])
def submit_milestone(milestone_id: int, payload: SubmitMilestoneRequest) -> dict[str, Any]:
    milestone = service.submit_milestone_deliverable(
        freelancer_id=payload.freelancer_id,
        milestone_id=milestone_id,
        deliverable_note=payload.deliverable_note,
    )
    return {"milestone": milestone.to_dict()}


@router.post("/milestones/{milestone_id}/approve-pay", tags=["Milestones"])
def approve_and_pay_milestone(
    milestone_id: int, payload: ApprovePayMilestoneRequest
) -> dict[str, Any]:
    milestone, receipt = service.approve_and_pay_milestone(
        client_id=payload.client_id,
        milestone_id=milestone_id,
        gateway_name=payload.gateway_name,
    )
    return {"milestone": milestone.to_dict(), "receipt": receipt.to_dict()}


@router.get("/notifications/{user_id}", tags=["Notifications"])
def get_notifications(user_id: int) -> dict[str, Any]:
    return {"notifications": service.get_notifications(user_id)}


@router.get("/admin/payments", tags=["Admin"])
def get_admin_payments(admin_id: Optional[int] = None) -> dict[str, Any]:
    receipts = service.get_payment_audit_logs(admin_id=admin_id)
    return {"payments": [r.to_dict() for r in receipts]}


app.include_router(router)
