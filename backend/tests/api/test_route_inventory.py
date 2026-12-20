"""Every API route is registered with its path and method (inventory, split from test_auth.py)."""

from fastapi import FastAPI
from fastapi.routing import APIRoute


def test_every_api_path_is_a_fastapi_route(app: FastAPI) -> None:
    """A plain Starlette route or mount at /api or below would bypass the inventory below."""
    others = [
        getattr(route, "path", "")
        for route in app.routes
        if not isinstance(route, APIRoute) and getattr(route, "path", "").startswith("/api")
    ]
    assert others == []


def test_every_api_route_is_listed_with_its_path_and_method(app: FastAPI) -> None:
    routes = {
        (method, route.path)
        for route in app.routes
        if isinstance(route, APIRoute)
        for method in route.methods or ()
        if route.path.startswith("/api/")
    }
    assert routes == {
        ("GET", "/api/v1/auth/users"),
        ("POST", "/api/v1/auth/sign-in"),
        ("POST", "/api/v1/auth/sign-out"),
        ("GET", "/api/v1/auth/me"),
        ("GET", "/api/v1/business-date"),
        # Group F: EP-09 catalogue (E3-S4); EP-10..EP-14 and EP-36 policy editor (E4-S1)
        ("GET", "/api/v1/catalogue"),
        ("GET", "/api/v1/policies"),
        ("GET", "/api/v1/policies/active"),
        ("GET", "/api/v1/policies/editor-metadata"),
        ("GET", "/api/v1/policies/{version}"),
        ("POST", "/api/v1/policies/validate"),
        ("POST", "/api/v1/policies"),
        # Group G: EP-07, EP-08 (E8-S4); EP-15..EP-17 (E5-S5); EP-18..EP-23 (E6-S2);
        # EP-29..EP-31 (E8-S4); EP-32..EP-35 (E10-S3)
        ("POST", "/api/v1/business-date/advance"),
        ("POST", "/api/v1/operations/eod"),
        ("POST", "/api/v1/applications"),
        ("GET", "/api/v1/applications"),
        ("GET", "/api/v1/applications/{application_id}"),
        ("POST", "/api/v1/applications/{application_id}/documents/{document_id}/upload"),
        ("POST", "/api/v1/applications/{application_id}/documents/{document_id}/verify"),
        ("POST", "/api/v1/applications/{application_id}/documents/{document_id}/reject"),
        ("GET", "/api/v1/underwriting/queue"),
        ("POST", "/api/v1/applications/{application_id}/request-reupload"),
        ("POST", "/api/v1/applications/{application_id}/reject"),
        ("POST", "/api/v1/loans/{loan_id}/repayments"),
        ("GET", "/api/v1/disbursements/pending"),
        ("POST", "/api/v1/loans/{loan_id}/disburse"),
        ("GET", "/api/v1/admin/applications"),
        ("POST", "/api/v1/admin/applications/{application_id}/override"),
        ("GET", "/api/v1/admin/portfolio"),
        ("GET", "/api/v1/admin/audit-log"),
        # Group H: EP-24 approve, EP-25..EP-27 loans, loan detail, schedule (E7-S4)
        ("POST", "/api/v1/applications/{application_id}/approve"),
        ("GET", "/api/v1/loans"),
        ("GET", "/api/v1/loans/{loan_id}"),
        ("GET", "/api/v1/loans/{loan_id}/schedule"),
    }
