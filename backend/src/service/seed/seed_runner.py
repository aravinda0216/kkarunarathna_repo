"""Replays scenarios.json through the real services with a rewound business date (D12).

The business date is rewound to `today - rewind_days` with `ClockService.initialise` (the
internal, startup-only way to go back), the scenario days run in date order as the date
advances, and the final end-of-day run settles every loan into its bucket. No randomness and
no wall clock: every date is an offset from the business date found at the start.
"""

import logging
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy.orm import Session

from src.service.clock_service import ClockService
from src.service.seed.scenario_models import ApplicationScenario, ScenarioFile
from src.service.seed.seed_actions import SeedActions, SeedError

logger = logging.getLogger(__name__)

_SUBMIT, _APPROVE, _REPAY = 0, 1, 2


@dataclass(frozen=True)
class SeedSummary:
    business_date: date
    applications: int
    loans: int
    outcomes: dict[str, int]
    buckets: dict[str, int]


@dataclass(frozen=True)
class _Event:
    day: int
    phase: int
    order: int
    scenario: ApplicationScenario
    emis: int = 0


def _events(scenarios: ScenarioFile) -> list[_Event]:
    events: list[_Event] = []
    for index, scenario in enumerate(scenarios.applications):
        events.append(_Event(scenario.submit_day_offset, _SUBMIT, index, scenario))
        if scenario.loan is None:
            continue
        events.append(_Event(scenario.loan.approve_day_offset, _APPROVE, index, scenario))
        for repayment in scenario.loan.repayments:
            events.append(_Event(repayment.day_offset, _REPAY, index, scenario, repayment.emis))
    return sorted(events, key=lambda e: (e.day, e.phase, e.order))


class SeedRunner:
    def __init__(self, session: Session) -> None:
        self._session = session

    def run(self, scenarios: ScenarioFile) -> SeedSummary:
        clock = ClockService(self._session)
        today = clock.today()
        actions = SeedActions(self._session, scenarios.funding_source)
        clock.initialise(today - timedelta(days=scenarios.rewind_days))
        applications: dict[str, str] = {}
        loans: dict[str, str] = {}
        outcomes: Counter[str] = Counter()
        for event in _events(scenarios):
            actions.advance_to(today + timedelta(days=event.day))
            key = event.scenario.key
            if event.phase == _SUBMIT:
                detail = actions.submit(event.scenario)
                applications[key] = detail.id
                outcomes[detail.decision.outcome.value] += 1
            elif event.phase == _APPROVE:
                loans[key] = actions.disburse_loan(event.scenario, applications[key])
            else:
                actions.repay(loans[key], event.emis)
        actions.advance_to(today)
        actions.run_eod()
        buckets = self._check_buckets(actions, scenarios, loans)
        summary = SeedSummary(today, len(applications), len(loans), dict(outcomes), buckets)
        logger.info(
            "demo seed complete: %d applications, %d loans, outcomes %s, buckets %s",
            summary.applications,
            summary.loans,
            summary.outcomes,
            summary.buckets,
        )
        return summary

    @staticmethod
    def _check_buckets(
        actions: SeedActions, scenarios: ScenarioFile, loans: dict[str, str]
    ) -> dict[str, int]:
        buckets: Counter[str] = Counter()
        for scenario in scenarios.applications:
            if scenario.loan is None:
                continue
            actual = actions.loan(loans[scenario.key]).bucket
            if actual != scenario.loan.expected_bucket:
                raise SeedError(
                    f"{scenario.key}: ended in {actual}, scenario expects "
                    f"{scenario.loan.expected_bucket}"
                )
            buckets[actual] += 1
        return dict(buckets)
