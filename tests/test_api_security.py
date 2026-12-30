import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.main import _check_rate_limit, authorize, settings
from app.schemas import ApprovalRequest, PlanReviewRequest, PublishRetryRequest, SeriesCreateRequest


@pytest.mark.asyncio
async def test_authorization_fails_closed_when_token_is_empty(monkeypatch):
    monkeypatch.setattr(settings, "api_bearer_token", "")
    with pytest.raises(HTTPException) as exc:
        await authorize(None)
    assert exc.value.status_code == 503


@pytest.mark.asyncio
async def test_authorization_rejects_example_placeholder(monkeypatch):
    monkeypatch.setattr(settings, "api_bearer_token", "CHANGE_ME_WITH_A_LONG_RANDOM_TOKEN")
    with pytest.raises(HTTPException) as exc:
        await authorize("Bearer CHANGE_ME_WITH_A_LONG_RANDOM_TOKEN")
    assert exc.value.status_code == 503


@pytest.mark.asyncio
async def test_authorization_requires_bearer_scheme_and_matching_token(monkeypatch):
    monkeypatch.setattr(settings, "api_bearer_token", "test-token")
    with pytest.raises(HTTPException) as exc:
        await authorize("Basic test-token")
    assert exc.value.status_code == 401
    await authorize("Bearer test-token")


def test_public_schedule_confirmation_is_required():
    with pytest.raises(ValidationError):
        ApprovalRequest(approved_by="Channel owner")
    request = ApprovalRequest(approved_by="Channel owner", confirm_public_schedule=True)
    assert request.confirm_public_schedule


def test_series_request_bounds_strings_and_rejects_credential_urls():
    valid = SeriesCreateRequest(topic="Agentic content creation", reference_urls=["https://example.com/docs"])
    assert str(valid.reference_urls[0]) == "https://example.com/docs"
    with pytest.raises(ValidationError):
        SeriesCreateRequest(topic="Agentic content creation", reference_urls=["https://user:pass@example.com/docs"])
    with pytest.raises(ValidationError):
        SeriesCreateRequest(topic="Agentic content creation", channel_name="c" * 121)


def test_plan_review_requires_explicit_confirmation():
    with pytest.raises(ValidationError):
        PlanReviewRequest(approved_by="Channel owner", notes="Reviewed the plan")


def test_publish_retry_requires_explicit_confirmation():
    with pytest.raises(ValidationError):
        PublishRetryRequest()
    assert PublishRetryRequest(confirm_resume=True).confirm_resume


@pytest.mark.asyncio
async def test_expensive_api_operations_are_rate_limited():
    from types import SimpleNamespace

    request = SimpleNamespace(
        headers={"authorization": "Bearer test-token"},
        client=SimpleNamespace(host="127.0.0.1"),
    )
    await _check_rate_limit(request, "test-operation", 1)
    with pytest.raises(HTTPException) as exc:
        await _check_rate_limit(request, "test-operation", 1)
    assert exc.value.status_code == 429
    assert exc.value.headers["Retry-After"]
