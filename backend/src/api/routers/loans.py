"""EP-25..EP-27: list loans, loan detail and repayment schedule (E7-S4 AC2-AC4)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from src.api.dependencies import page_params, require_roles
from src.api.routers.repayments import get_loan_query_service
from src.service.loan_query_service import LoanQueryService
from src.types.enums import Bucket, LoanState, Role
from src.types.identity import Actor
from src.types.pagination import Page, PageParams
from src.types.views.loan_views import LoanDetail, LoanSummary, ScheduleView

MAX_FILTER_LENGTH = 64  # product code / free-text needle: bounded input for the SQL filter

router = APIRouter(prefix="/api/v1", tags=["loans"])

Queries = Annotated[LoanQueryService, Depends(get_loan_query_service)]
Reader = Annotated[Actor, Depends(require_roles(Role.APPLICANT, Role.OPERATIONS, Role.ADMIN))]


@router.get("/loans")
def list_loans(
    actor: Reader,
    queries: Queries,
    params: Annotated[PageParams, Depends(page_params)],
    status: Annotated[list[LoanState] | None, Query(max_length=len(LoanState))] = None,
    bucket: Annotated[list[Bucket] | None, Query(max_length=len(Bucket))] = None,
    product: Annotated[str | None, Query(max_length=MAX_FILTER_LENGTH)] = None,
    q: Annotated[str | None, Query(max_length=MAX_FILTER_LENGTH)] = None,
) -> Page[LoanSummary]:
    return queries.list_visible(
        actor, params.limit, params.offset, status, bucket, product_code=product, q=q
    )


@router.get("/loans/{loan_id}")
def read_loan(loan_id: str, actor: Reader, queries: Queries) -> LoanDetail:
    """Another applicant's loan is 'not found', same as a missing one (F161)."""
    return queries.detail(queries.get_visible_loan(loan_id, actor))


@router.get("/loans/{loan_id}/schedule")
def read_schedule(loan_id: str, actor: Reader, queries: Queries) -> ScheduleView:
    return queries.schedule(queries.get_visible_loan(loan_id, actor))
