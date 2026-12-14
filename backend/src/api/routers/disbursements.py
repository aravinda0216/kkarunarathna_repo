"""EP-30, EP-31: pending disbursements and the single full release (E8-S4 AC1, AC5)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.api.dependencies import get_session, page_params, require_roles
from src.api.routers.repayments import get_loan_query_service
from src.api.schemas.loans import DisbursementResult, DisburseRequest
from src.service.disbursement_service import DisbursementService
from src.service.loan_query_service import LoanQueryService
from src.types.enums import LoanState, Role
from src.types.identity import Actor
from src.types.pagination import Page, PageParams
from src.types.views.loan_views import DisbursementView, LoanSummary

router = APIRouter(prefix="/api/v1", tags=["disbursements"])

_OPERATIONS = require_roles(Role.OPERATIONS)
Queries = Annotated[LoanQueryService, Depends(get_loan_query_service)]


def get_disbursement_service(
    session: Annotated[Session, Depends(get_session)],
) -> DisbursementService:
    return DisbursementService(session)


@router.get("/disbursements/pending")
def list_pending_disbursements(
    params: Annotated[PageParams, Depends(page_params)],
    queries: Queries,
    _actor: Annotated[Actor, Depends(_OPERATIONS)],
) -> Page[LoanSummary]:
    return queries.pending_disbursements(params.limit, params.offset)


@router.post("/loans/{loan_id}/disburse", status_code=201)
def disburse_loan(
    loan_id: str,
    body: DisburseRequest,
    queries: Queries,
    service: Annotated[DisbursementService, Depends(get_disbursement_service)],
    actor: Annotated[Actor, Depends(_OPERATIONS)],
) -> DisbursementResult:
    disbursement = service.disburse(loan_id, body.funding_source, actor, body.amount)
    loan = queries.get_loan(loan_id)
    return DisbursementResult(
        disbursement=DisbursementView.model_validate(disbursement),
        loan_state=LoanState(loan.state),
        application_state=queries.application_state(loan),
    )
