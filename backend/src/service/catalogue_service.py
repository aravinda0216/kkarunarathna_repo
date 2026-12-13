"""The applicant-facing product catalogue, projected from the ACTIVE policy (E3-S4).

Nothing is cached or hard-coded: every call reads the ACTIVE version, so a publish is visible
on the very next request. Score cut-offs are internal and never projected.
"""

from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from src.repository.policy_version_repository import PolicyVersionRepository
from src.types.money import Money, Rate
from src.types.policy_document import PolicyDocument, Product, RequiredDocument


class CatalogueProduct(BaseModel):
    model_config = ConfigDict(frozen=True)

    product_code: str
    product_name: str
    min_monthly_income: Money
    min_age: int
    max_age: int
    min_amount: Money
    max_amount: Money
    min_tenure_months: int
    max_tenure_months: int
    annual_rate: Rate
    required_documents: list[RequiredDocument]


class CatalogueView(BaseModel):
    model_config = ConfigDict(frozen=True)

    policy_version: int
    products: list[CatalogueProduct]


def _project(product: Product) -> CatalogueProduct:
    return CatalogueProduct(
        product_code=product.code,
        product_name=product.name,
        min_monthly_income=product.min_monthly_income,
        min_age=product.min_age,
        max_age=product.max_age,
        min_amount=product.min_amount,
        max_amount=product.max_amount,
        min_tenure_months=product.min_tenure_months,
        max_tenure_months=product.max_tenure_months,
        annual_rate=product.annual_rate,
        required_documents=product.required_documents,
    )


class CatalogueService:
    def __init__(self, session: Session) -> None:
        self._versions = PolicyVersionRepository(session)

    def get_catalogue(self) -> CatalogueView:
        active = self._versions.get_active()
        document = PolicyDocument.model_validate(active.document)
        return CatalogueView(
            policy_version=active.version,
            products=[_project(product) for product in document.products],
        )
