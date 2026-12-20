"""The scenario file is validated; the runner fails loudly when the services disagree."""

from typing import Any

import pytest
from pydantic import ValidationError
from sqlalchemy.orm import Session

from src.service.seed.scenario_models import ScenarioFile
from src.service.seed.seed_actions import SeedActions, SeedError
from src.service.seed.seed_runner import SeedRunner
from src.types.enums import Bucket, DecisionOutcome, FundingSource, Role
from tests.integration.conftest import SeededDb

pytestmark = pytest.mark.integration


def _dump(scenarios: ScenarioFile) -> dict[str, Any]:
    return scenarios.model_dump(mode="json") | {
        "applications": [
            a.model_dump(mode="json")
            | {"pan": a.pan.get_secret_value()}
            | {"aadhaar": a.aadhaar.get_secret_value()}
            for a in scenarios.applications
        ]
    }


def test_duplicate_keys_are_rejected(scenarios: ScenarioFile) -> None:
    data = _dump(scenarios)
    data["applications"][1]["key"] = data["applications"][0]["key"]
    with pytest.raises(ValidationError, match="unique"):
        ScenarioFile.model_validate(data)


def test_submission_before_the_rewound_start_is_rejected(scenarios: ScenarioFile) -> None:
    data = _dump(scenarios) | {"rewind_days": 5}
    with pytest.raises(ValidationError, match="rewound start"):
        ScenarioFile.model_validate(data)


def test_days_must_not_go_back(scenarios: ScenarioFile) -> None:
    data = _dump(scenarios)
    looped = next(a for a in data["applications"] if a["loan"])
    looped["loan"]["approve_day_offset"] = looped["submit_day_offset"] - 1
    with pytest.raises(ValidationError, match="must not go back"):
        ScenarioFile.model_validate(data)


def test_a_wrong_expected_outcome_fails_the_seed(
    seeded_db: SeededDb, scenarios: ScenarioFile
) -> None:
    session, _ = seeded_db()
    wrong = scenarios.applications[0].model_copy(
        update={"expected_outcome": DecisionOutcome.AUTO_REJECT, "loan": None}
    )
    actions = SeedActions(session, FundingSource.NEFT_STUB)
    with pytest.raises(SeedError, match="scenario expects"):
        actions.submit(wrong)


def test_a_wrong_expected_bucket_fails_the_seed(
    engine: Any, session: Session, scenarios: ScenarioFile
) -> None:
    from src.config.settings import Settings
    from src.service.startup import s20_identity_seed, s30_policy_seed, s40_clock_init
    from tests.integration.conftest import SEED_DIR

    settings = Settings(seed_dir=str(SEED_DIR))
    for step in (s20_identity_seed, s30_policy_seed, s40_clock_init):
        step.run(session, settings)
    index = next(i for i, a in enumerate(scenarios.applications) if a.loan)
    original = scenarios.applications[index]
    assert original.loan is not None
    changed = original.model_copy(
        update={"loan": original.loan.model_copy(update={"expected_bucket": Bucket.NPA})}
    )
    applications = list(scenarios.applications)
    applications[index] = changed
    with pytest.raises(SeedError, match="scenario expects"):
        SeedRunner(session).run(scenarios.model_copy(update={"applications": applications}))


def test_missing_seed_user_fails_loudly(engine: Any, session: Session) -> None:
    with pytest.raises(SeedError, match="u-operations"):
        SeedActions(session, FundingSource.NEFT_STUB)


def test_actor_role_must_match(seeded_db: SeededDb) -> None:
    session, _ = seeded_db()
    actions = SeedActions(session, FundingSource.NEFT_STUB)
    with pytest.raises(SeedError, match="UNDERWRITER"):
        actions.actor("u-applicant-1", Role.UNDERWRITER)


def test_unknown_loan_fails_loudly(seeded_db: SeededDb) -> None:
    session, _ = seeded_db()
    with pytest.raises(SeedError, match="LN-999999"):
        SeedActions(session, FundingSource.NEFT_STUB).loan("LN-999999")
