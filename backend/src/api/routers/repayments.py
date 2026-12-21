"""EP-29: post a repayment (OPERATIONS for any loan, APPLICANT for their own) (E8-S4 AC2)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.api.dependencies import get_session, require_roles
from src.api.schemas.loans import RepaymentRequest, RepaymentResult
from src.service.loan_query_service import LoanQueryService
from src.service.repayment_service import RepaymentService
from src.types.enums import Role
from src.types.identity import Actor
from src.types.views.loan_views import RepaymentView

router = APIRouter(prefix="/api/v1", tags=["loans"])

_PAYERS = require_roles(Role.OPERATIONS, Role.APPLICANT)


def get_loan_query_service(session: Annotated[Session, Depends(get_session)]) -> LoanQueryService:
    return LoanQueryService(session)


def get_repayment_service(session: Annotated[Session, Depends(get_session)]) -> RepaymentService:
    return RepaymentService(session)


@router.post("/loans/{loan_id}/repayments", status_code=201)
def post_repayment(
    loan_id: str,
    body: RepaymentRequest,
    queries: Annotated[LoanQueryService, Depends(get_loan_query_service)],
    service: Annotated[RepaymentService, Depends(get_repayment_service)],
    actor: Annotated[Actor, Depends(_PAYERS)],
) -> RepaymentResult:
    """Another applicant's loan is 'not found' before anything is written (F182)."""
    loan = queries.get_visible_loan(loan_id, actor)
    repayment = service.post(loan.id, body.amount, actor)
    return RepaymentResult.of(RepaymentView.model_validate(repayment), queries.summarise(loan))
