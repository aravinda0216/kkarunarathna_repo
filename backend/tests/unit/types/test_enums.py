from enum import Enum
from typing import Any

import pytest

from src.types.enums import (
    ApplicationState,
    AuditAction,
    Bucket,
    DecisionOutcome,
    DocumentStatus,
    FundingSource,
    LoanState,
    PaymentStatus,
    PolicyStatus,
    Role,
)


def names(enum_cls: type[Enum]) -> set[str]:
    return {m.name for m in enum_cls}


@pytest.mark.parametrize(
    ("enum_cls", "expected"),
    [
        (Role, {"APPLICANT", "POLICY_MANAGER", "UNDERWRITER", "OPERATIONS", "ADMIN"}),
        (
            ApplicationState,
            {
                "SUBMITTED",
                "SCORED",
                "AUTO_APPROVED",
                "AUTO_REJECTED",
                "MANUAL_REVIEW",
                "OVERRIDDEN",
                "DOCS_PENDING",
                "DOCS_VERIFIED",
                "APPROVED",
                "REJECTED",
                "DISBURSED",
                "ACTIVE",
                "CLOSED",
            },
        ),  # fmt: skip
        (
            DecisionOutcome,
            {"AUTO_APPROVE", "AUTO_REJECT", "MANUAL_REVIEW", "APPROVE", "REJECT", "OVERRIDE"},
        ),
        (DocumentStatus, {"PENDING", "UPLOADED", "VERIFIED", "REJECTED"}),
        (Bucket, {"CURRENT", "DPD_30", "DPD_60", "DPD_90", "NPA"}),
    ],
)
def test_ac1_enum_member_names_are_exact(enum_cls: type[Enum], expected: set[str]) -> None:
    assert names(enum_cls) == expected


@pytest.mark.parametrize(
    ("enum_cls", "expected"),
    [
        (LoanState, {"APPROVED", "ACTIVE", "CLOSED"}),
        (PolicyStatus, {"ACTIVE", "SUPERSEDED"}),
        (FundingSource, {"NEFT-STUB", "RTGS-STUB", "IMPS-STUB"}),
        (PaymentStatus, {"UNPAID", "PARTIALLY_PAID", "PAID"}),
    ],
)
def test_supporting_enum_values(enum_cls: type[Any], expected: set[str]) -> None:
    assert {m.value for m in enum_cls} == expected


def test_audit_action_has_all_fifteen_actions() -> None:
    assert len(AuditAction) == 15
    assert AuditAction.SIGNED_IN.value == "SIGNED_IN"


def test_enum_members_are_strings() -> None:
    assert Role.ADMIN == "ADMIN"
    assert Bucket("DPD_30") is Bucket.DPD_30
