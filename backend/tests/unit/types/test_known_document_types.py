"""KNOWN_DOCUMENT_TYPES must cover every document type of the v1 seed policy."""

from src.types.policy_validation import KNOWN_DOCUMENT_TYPES
from tests.factories.policy import seed_policy_dict


def test_covers_every_seed_document_type_with_its_label() -> None:
    seeded = {
        (doc["document_type"], doc["label"])
        for product in seed_policy_dict()["products"]
        for doc in product["required_documents"]
    }
    assert seeded
    assert seeded <= set(KNOWN_DOCUMENT_TYPES)


def test_codes_are_unique_and_sorted() -> None:
    codes = [code for code, _ in KNOWN_DOCUMENT_TYPES]
    assert codes == sorted(set(codes))
