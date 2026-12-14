"""Admin API test world: real submissions and loans written into the running app's database.

Every helper opens its own session on the app's shared in-memory engine and commits, so the
rows are visible to the next HTTP request made through the `client` fixture.
"""

from collections.abc import Callable
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from src.repository.database import SessionLocal
from src.service.application_service import ApplicationService
from src.service.audit_service import AuditService
from src.service.policy_service import PolicyService
from src.types.enums import ApplicationState, AuditAction, Role
from src.types.identity import Actor
from src.types.policy_document import PolicyDocument
from src.types.views.application_views import ApplicationDetail
from tests.factories.intake import APPLICANT, OTHER_APPLICANT, command
from tests.factories.loans import make_scheduled_loan

ADMIN_ID = "u-admin"
NON_ADMIN_USERS = {
    "APPLICANT": "u-applicant-1",
    "UNDERWRITER": "u-underwriter",
    "OPERATIONS": "u-operations",
    "POLICY_MANAGER": "u-policy-manager",
}
OVERRIDE_REASON = "O-OVR-01"
OVERRIDE_COMMENT = "Salary credit history verified manually"


def _committed[T](work: Callable[[Session], T]) -> T:
    with SessionLocal() as session:
        result = work(session)
        session.commit()
        return result


def _max_tenure(session: Session, product_code: str) -> int:
    document = PolicyDocument.model_validate(
        PolicyService(session).get_active().model_dump()["document"]
    )
    (product,) = [item for item in document.products if item.code == product_code]
    return product.max_tenure_months


def submit_application(
    applicant: Actor = APPLICANT, *, reject: bool = False, **overrides: Any
) -> ApplicationDetail:
    """Submit through ApplicationService; `reject` asks for one month over the product maximum."""

    def work(session: Session) -> ApplicationDetail:
        values: dict[str, Any] = dict(overrides)
        if reject:
            product_code = values.get("product_code", "PERSONAL")
            values["tenure_months"] = _max_tenure(session, product_code) + 1
        return ApplicationService(session).submit(applicant, command(**values))

    return _committed(work)


def auto_rejected(product_code: str = "PERSONAL") -> ApplicationDetail:
    detail = submit_application(OTHER_APPLICANT, reject=True, product_code=product_code)
    assert detail.state is ApplicationState.AUTO_REJECTED, detail.state
    return detail


def active_loans() -> None:
    """Two ACTIVE PERSONAL loans (CURRENT, DPD_30) and one ACTIVE VEHICLE loan (NPA)."""

    def work(session: Session) -> None:
        for amount, product, name, bucket, dpd in (
            ("300000.00", "PERSONAL", "Personal Loan", "CURRENT", 0),
            ("150000.50", "PERSONAL", "Personal Loan", "DPD_30", 31),
            ("800000.25", "VEHICLE", "Vehicle Loan", "NPA", 95),
        ):
            make_scheduled_loan(
                session,
                amount=Decimal(amount),
                product_code=product,
                product_name=name,
                bucket=bucket,
                dpd=dpd,
            )

    _committed(work)


def audit_rows(count: int) -> None:
    """`count` DOCUMENT_REJECTED rows by the underwriter, entity 'document'."""

    def work(session: Session) -> None:
        audit = AuditService(session)
        for number in range(1, count + 1):
            audit.record(
                "u-underwriter",
                Role.UNDERWRITER,
                AuditAction.DOCUMENT_REJECTED,
                "document",
                f"DOC-{number:06d}",
                "Rejected: blurred salary slip",
                1,
            )

    _committed(work)
