import json
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

DEVICE_CODE_URL = "https://github.com/login/device/code"
ACCESS_TOKEN_URL = "https://github.com/login/oauth/access_token"
GIST_API_URL = "https://api.github.com/gists"
SETTINGS_FILENAME = "netralang-studio-settings.json"
SETTINGS_DESCRIPTION = "Private NetraLang Studio preferences"
API_VERSION = "2026-03-10"


class GitHubSyncError(RuntimeError):
    pass


@dataclass(frozen=True)
class GistSyncResult:
    gist_id: str
    settings: dict
    direction: str
    updated_at: str


def _read_json_response(request, timeout=15):
    try:
        with urlopen(request, timeout=timeout) as response:
            data = response.read()
    except HTTPError as exc:
        try:
            response_data = json.loads(exc.read().decode("utf-8"))
            message = response_data.get("message", "GitHub request failed")
        except (UnicodeDecodeError, json.JSONDecodeError, AttributeError):
            message = "GitHub request failed"
        raise GitHubSyncError(f"GitHub returned HTTP {exc.code}: {message}") from exc
    except URLError as exc:
        raise GitHubSyncError(f"Could not reach GitHub: {exc.reason}") from exc
    try:
        return json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise GitHubSyncError("GitHub returned an invalid JSON response") from exc


def request_device_code(client_id):
    if not client_id.strip():
        raise GitHubSyncError("Enter your GitHub OAuth App client ID first.")
    request = Request(
        DEVICE_CODE_URL,
        data=urlencode(
            {
                "client_id": client_id.strip(),
                "scope": "gist",
            }
        ).encode("ascii"),
        headers={
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )
    response = _read_json_response(request)
    if not isinstance(response, dict):
        raise GitHubSyncError("GitHub returned an invalid device authorization response.")
    if not all(
        key in response
        for key in ("device_code", "user_code", "verification_uri", "expires_in")
    ):
        raise GitHubSyncError(response.get("error_description", "Could not start GitHub sign-in"))
    if not all(
        isinstance(response[key], str) and response[key]
        for key in ("device_code", "user_code", "verification_uri")
    ):
        raise GitHubSyncError("GitHub returned incomplete device authorization details.")
    try:
        response["expires_in"] = int(response["expires_in"])
        response["interval"] = int(response.get("interval", 5))
    except (TypeError, ValueError) as exc:
        raise GitHubSyncError("GitHub returned invalid device authorization timing.") from exc
    verification_uri = urlparse(response["verification_uri"])
    if verification_uri.scheme != "https" or verification_uri.hostname != "github.com":
        raise GitHubSyncError("GitHub returned an unsafe device verification URL.")
    return response


def poll_for_access_token(client_id, device, sleep=time.sleep, clock=time.monotonic):
    expires_at = clock() + int(device["expires_in"])
    interval = max(1, int(device.get("interval", 5)))
    body = urlencode(
        {
            "client_id": client_id.strip(),
            "device_code": device["device_code"],
            "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
        }
    ).encode("ascii")
    while clock() < expires_at:
        sleep(interval)
        request = Request(
            ACCESS_TOKEN_URL,
            data=body,
            headers={
                "Accept": "application/json",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            method="POST",
        )
        response = _read_json_response(request)
        if not isinstance(response, dict):
            raise GitHubSyncError("GitHub returned an invalid token response.")
        if response.get("access_token"):
            return response["access_token"]
        error = response.get("error")
        if error == "authorization_pending":
            continue
        if error == "slow_down":
            interval += 5
            continue
        if error == "access_denied":
            raise GitHubSyncError("GitHub sign-in was denied.")
        if error == "expired_token":
            break
        raise GitHubSyncError(
            response.get("error_description", "GitHub sign-in failed")
        )
    raise GitHubSyncError("GitHub sign-in expired before it was approved.")


def _api_request(method, url, token, payload=None):
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": API_VERSION,
        "User-Agent": "NetraLang-Studio",
    }
    data = None
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    response = _read_json_response(
        Request(url, data=data, headers=headers, method=method)
    )
    if not isinstance(response, dict):
        raise GitHubSyncError("GitHub returned an invalid API response.")
    return response


def _timestamp(value):
    if not isinstance(value, str) or not value:
        return datetime.min.replace(tzinfo=timezone.utc)
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise GitHubSyncError("Settings sync data contains an invalid timestamp.") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def is_newer_timestamp(first, second):
    return _timestamp(first) > _timestamp(second)


def _settings_file_content(payload):
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def sync_private_gist(token, gist_id, settings_payload):
    if gist_id and not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", gist_id):
        raise GitHubSyncError("The configured Gist ID contains unsupported characters.")
    local_timestamp = settings_payload.get("updated_at")

    if not gist_id:
        if not local_timestamp:
            local_timestamp = datetime.now(timezone.utc).isoformat()
            settings_payload = dict(settings_payload, updated_at=local_timestamp)
        created = _api_request(
            "POST",
            GIST_API_URL,
            token,
            {
                "description": SETTINGS_DESCRIPTION,
                "public": False,
                "files": {
                    SETTINGS_FILENAME: {
                        "content": _settings_file_content(settings_payload)
                    }
                },
            },
        )
        if (
            not isinstance(created.get("id"), str)
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", created["id"])
            or created.get("public") is not False
        ):
            raise GitHubSyncError("GitHub did not create a private settings Gist.")
        return GistSyncResult(
            created["id"],
            settings_payload["settings"],
            "uploaded",
            settings_payload["updated_at"],
        )

    remote = _api_request("GET", f"{GIST_API_URL}/{gist_id}", token)
    if remote.get("public") is not False:
        raise GitHubSyncError("The configured Gist is public; choose a private Gist instead.")
    files = remote.get("files", {})
    if not isinstance(files, dict):
        raise GitHubSyncError("GitHub returned an invalid Gist file list.")
    file_data = files.get(SETTINGS_FILENAME)
    remote_payload = None
    if file_data is not None:
        if not isinstance(file_data, dict):
            raise GitHubSyncError("The Gist settings file metadata is invalid.")
        content = file_data.get("content")
        if file_data.get("truncated"):
            raise GitHubSyncError("Settings file in the Gist is unexpectedly truncated.")
        if not isinstance(content, str):
            raise GitHubSyncError("Could not read the settings file from the Gist.")
        try:
            remote_payload = json.loads(content)
        except json.JSONDecodeError as exc:
            raise GitHubSyncError("The Gist settings file is not valid JSON.") from exc
        if (
            not isinstance(remote_payload, dict)
            or remote_payload.get("schema_version") != 1
            or not isinstance(remote_payload.get("settings"), dict)
        ):
            raise GitHubSyncError("The Gist does not contain compatible NetraLang settings.")

    if remote_payload is not None:
        remote_timestamp = remote_payload.get("updated_at")
        if remote_timestamp and (
            not local_timestamp or _timestamp(remote_timestamp) > _timestamp(local_timestamp)
        ):
            return GistSyncResult(
                gist_id,
                remote_payload["settings"],
                "downloaded",
                remote_timestamp,
            )

    if not local_timestamp:
        local_timestamp = datetime.now(timezone.utc).isoformat()
        settings_payload = dict(settings_payload, updated_at=local_timestamp)

    _api_request(
        "PATCH",
        f"{GIST_API_URL}/{gist_id}",
        token,
        {
            "files": {
                SETTINGS_FILENAME: {
                    "content": _settings_file_content(settings_payload)
                }
            }
        },
    )
    return GistSyncResult(
        gist_id,
        settings_payload["settings"],
        "uploaded",
        settings_payload["updated_at"],
    )


def make_settings_payload(settings, updated_at=None):
    from src.ide.settings import PROFILE_KEYS

    synced_values = {
        key: settings[key]
        for key in PROFILE_KEYS
    }
    synced_values.update(
        {
            "active_profile": settings["active_profile"],
            "profiles": settings["profiles"],
            "custom_snippets": settings["custom_snippets"],
        }
    )
    return {
        "schema_version": 1,
        "updated_at": (
            updated_at if updated_at is not None else settings.get("last_modified")
        ),
        "settings": synced_values,
    }


def validate_synced_settings(settings, local_settings):
    from src.ide.settings import merge_synced_settings

    if not isinstance(settings, dict):
        raise GitHubSyncError("The Gist settings payload must be an object.")
    try:
        return merge_synced_settings(local_settings, settings)
    except ValueError as exc:
        raise GitHubSyncError(f"The Gist contains invalid Studio settings: {exc}") from exc
