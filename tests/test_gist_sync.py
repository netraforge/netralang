import json
from urllib.parse import parse_qs

import pytest

from src.ide import gist_sync
from src.ide.settings import DEFAULT_SETTINGS


def test_device_authorization_requests_gist_access_without_exposing_credentials(monkeypatch):
    observed = {}

    def fake_read(request):
        observed["url"] = request.full_url
        observed["form"] = parse_qs(request.data.decode("ascii"))
        return {
            "device_code": "device-code",
            "user_code": "ABCD-EFGH",
            "verification_uri": "https://github.com/login/device",
            "expires_in": "900",
            "interval": "5",
        }

    monkeypatch.setattr(gist_sync, "_read_json_response", fake_read)

    device = gist_sync.request_device_code("public-client-id")

    assert observed["url"] == gist_sync.DEVICE_CODE_URL
    assert observed["form"]["client_id"] == ["public-client-id"]
    assert observed["form"]["scope"] == ["gist"]
    assert device["expires_in"] == 900


def test_device_authorization_rejects_non_github_verification_url(monkeypatch):
    monkeypatch.setattr(
        gist_sync,
        "_read_json_response",
        lambda _request: {
            "device_code": "device-code",
            "user_code": "ABCD-EFGH",
            "verification_uri": "https://example.com/login/device",
            "expires_in": "900",
        },
    )

    with pytest.raises(gist_sync.GitHubSyncError, match="unsafe"):
        gist_sync.request_device_code("public-client-id")


def test_device_flow_polls_pending_then_returns_token(monkeypatch):
    responses = iter(
        [
            {"error": "authorization_pending"},
            {"access_token": "temporary-token"},
        ]
    )
    monkeypatch.setattr(gist_sync, "_read_json_response", lambda _request: next(responses))
    current_time = [0]
    sleeps = []

    def sleep(seconds):
        sleeps.append(seconds)
        current_time[0] += seconds

    token = gist_sync.poll_for_access_token(
        "client",
        {
            "device_code": "device",
            "expires_in": 30,
            "interval": 2,
        },
        sleep=sleep,
        clock=lambda: current_time[0],
    )

    assert token == "temporary-token"
    assert sleeps == [2, 2]


def test_new_gist_is_created_private_and_contains_only_settings(monkeypatch):
    calls = []

    def fake_request(method, url, token, payload=None):
        calls.append((method, url, token, payload))
        return {"id": "gist-123", "public": False}

    monkeypatch.setattr(gist_sync, "_api_request", fake_request)
    settings = dict(DEFAULT_SETTINGS)
    settings["github_client_id"] = "client-id"
    payload = gist_sync.make_settings_payload(settings)

    result = gist_sync.sync_private_gist("runtime-token", "", payload)

    assert result.gist_id == "gist-123"
    assert result.direction == "uploaded"
    sent = calls[0][3]
    assert sent["public"] is False
    content = json.loads(
        sent["files"][gist_sync.SETTINGS_FILENAME]["content"]
    )
    assert "github_client_id" not in content["settings"]
    assert "github_gist_id" not in content["settings"]
    assert "runtime-token" not in json.dumps(sent)


def test_newer_remote_gist_settings_are_downloaded(monkeypatch):
    settings = dict(DEFAULT_SETTINGS)
    settings["last_modified"] = "2026-01-01T00:00:00+00:00"
    remote_payload = gist_sync.make_settings_payload(settings)
    remote_payload["updated_at"] = "2027-01-01T00:00:00+00:00"
    remote_payload["settings"]["theme"] = "Nord"
    monkeypatch.setattr(
        gist_sync,
        "_api_request",
        lambda *_args, **_kwargs: {
            "public": False,
            "files": {
                gist_sync.SETTINGS_FILENAME: {
                    "content": json.dumps(remote_payload),
                    "truncated": False,
                }
            },
        },
    )

    result = gist_sync.sync_private_gist(
        "runtime-token",
        "gist-123",
        gist_sync.make_settings_payload(settings),
    )

    assert result.direction == "downloaded"
    assert result.settings["theme"] == "Nord"
    assert result.updated_at == "2027-01-01T00:00:00+00:00"


def test_uninitialized_local_settings_do_not_overwrite_existing_gist(monkeypatch):
    settings = dict(DEFAULT_SETTINGS)
    remote_payload = gist_sync.make_settings_payload(settings)
    remote_payload["updated_at"] = "2026-01-01T00:00:00+00:00"
    remote_payload["settings"]["theme"] = "Nord"
    monkeypatch.setattr(
        gist_sync,
        "_api_request",
        lambda *_args, **_kwargs: {
            "public": False,
            "files": {
                gist_sync.SETTINGS_FILENAME: {
                    "content": json.dumps(remote_payload),
                    "truncated": False,
                }
            },
        },
    )
    local_payload = gist_sync.make_settings_payload(settings)
    assert local_payload["updated_at"] is None

    result = gist_sync.sync_private_gist("runtime-token", "gist-123", local_payload)

    assert result.direction == "downloaded"
    assert result.settings["theme"] == "Nord"


def test_public_gist_is_rejected(monkeypatch):
    monkeypatch.setattr(
        gist_sync,
        "_api_request",
        lambda *_args, **_kwargs: {"public": True},
    )

    with pytest.raises(gist_sync.GitHubSyncError, match="public"):
        gist_sync.sync_private_gist(
            "runtime-token",
            "gist-123",
            gist_sync.make_settings_payload(dict(DEFAULT_SETTINGS)),
        )
