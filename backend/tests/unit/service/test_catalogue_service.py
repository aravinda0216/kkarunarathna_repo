"""E3-S4: CatalogueService projects the ACTIVE policy without score cut-offs."""

from datetime import date

import pytest
from sqlalchemy.orm import Session

from src.config.settings import Settings
from src.repository.identity_seed import load_identity_seed, seed_identity
from src.repository.policy_seed import seed_policy_v1
from src.service.catalogue_service import CatalogueService
from src.service.clock_service import ClockService
from src.service.policy_service import PolicyService
from src.types.enums import Role
from src.types.identity import Actor
from tests.factories.policy import edited_policy, seed_policy_dict

POLICY_MANAGER = Actor(
    user_id="u-policy-manager", role=Role.POLICY_MANAGER, display_name="Priya Nair"
)
CUT_OFFS = {"auto_approve_score", "auto_reject_score"}


@pytest.fixture
def seeded_session(session: Session) -> Session:
    clock = ClockService(session)
    clock.initialise(date(2027, 2, 3))
    settings = Settings()
    seed_identity(
        session, load_identity_seed(settings.resolved_seed_dir() / "users.json"), clock.now_utc()
    )
    seed_policy_v1(session, settings.resolved_seed_dir() / "policy-v1.json", clock.now_utc())
    return session


def test_projects_every_seed_product_in_policy_order(seeded_session: Session) -> None:
    seed = seed_policy_dict()

    catalogue = CatalogueService(seeded_session).get_catalogue()

    assert catalogue.policy_version == 1
    assert [p.product_code for p in catalogue.products] == [p["code"] for p in seed["products"]]
    for projected, source in zip(catalogue.products, seed["products"], strict=True):
        assert projected.product_name == source["name"]
        assert str(projected.min_monthly_income) == source["min_monthly_income"]
        assert str(projected.max_amount) == source["max_amount"]
        assert str(projected.annual_rate) == source["annual_rate"]
        assert (projected.min_age, projected.max_age) == (source["min_age"], source["max_age"])
        assert projected.min_tenure_months == source["min_tenure_months"]
        assert [d.model_dump() for d in projected.required_documents] == source[
            "required_documents"
        ]


def test_omits_score_cut_offs(seeded_session: Session) -> None:
    dumped = CatalogueService(seeded_session).get_catalogue().model_dump(mode="json")

    for product in dumped["products"]:
        assert CUT_OFFS.isdisjoint(product)


def test_reflects_a_newly_published_version_on_the_next_call(seeded_session: Session) -> None:
    service = CatalogueService(seeded_session)
    assert service.get_catalogue().policy_version == 1

    PolicyService(seeded_session).publish(
        edited_policy(annual_rate="14.25"), "Raise personal rate", POLICY_MANAGER
    )

    catalogue = service.get_catalogue()
    assert catalogue.policy_version == 2
    assert str(catalogue.products[0].annual_rate) == "14.25"
