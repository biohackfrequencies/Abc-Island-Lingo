#!/usr/bin/env python3
"""Prepare and submit ABC Island Lingo iOS 1.0.4 for App Store review.

Talks only to app 6757818698 (bundle id com.papiamentolearn.app). A status
run reads the version, build, and screenshot sets. A submit run is refused
unless the confirmation value is exactly submit-1.0.4. A release run is refused
unless the confirmation value is exactly release-1.0.4, and it only releases
the approved iOS 1.0.4 version while Apple is waiting for the developer.

The iPhone 6.9" slot is the asset-library placement group that accepts
1320x2868 screenshots. Apple's deprecated screenshot-set enum for that same
slot is APP_IPHONE_67. There is no APP_IPHONE_69 value.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable


APP_ID = "6757818698"
BUNDLE_ID = "com.papiamentolearn.app"
VERSION = "1.0.4"
BUILD_NUMBER = "17"
CONFIRM_VALUE = "submit-1.0.4"
RELEASE_CONFIRM = "release-1.0.4"
VERSION_ID = "59a5f305-3f99-4215-a3a8-110cf4074806"
RELEASE_STATE = "PENDING_DEVELOPER_RELEASE"
CONFIRM_FOR_MODE = {
    "submit": CONFIRM_VALUE,
    "release": RELEASE_CONFIRM,
}
FORBIDDEN_APP_IDS = frozenset({"6760415383", "6752577584"})
PREFERRED_GROUP = "IPHONE_DYNAMIC_ISLAND_LARGE_PROFILE"
CLASSIC_DISPLAY = "APP_IPHONE_67"
SCREENSHOT_SIZE = (1320, 2868)
API_HOST = "api.appstoreconnect.apple.com"
LOCALES = (
    ("en-US", "en"),
    ("nl-NL", "nl"),
    ("es-MX", "es"),
)
EXPECTED_SCREENSHOTS = (
    "01-units.png",
    "02-tap-picture.png",
    "03-picture-word.png",
    "04-flashcard-front.png",
    "05-flashcard-back.png",
    "06-word-bank.png",
)
EDITABLE_VERSION_STATES = frozenset(
    {
        "PREPARE_FOR_SUBMISSION",
        "READY_FOR_REVIEW",
        "DEVELOPER_REJECTED",
        "REJECTED",
        "METADATA_REJECTED",
        "INVALID_BINARY",
        "WAITING_FOR_EXPORT_COMPLIANCE",
    }
)
ALREADY_MOVING_STATES = frozenset(
    {
        "WAITING_FOR_REVIEW",
        "IN_REVIEW",
        "PENDING_DEVELOPER_RELEASE",
        "PENDING_APPLE_RELEASE",
        "PROCESSING_FOR_APP_STORE",
        "PROCESSING_FOR_DISTRIBUTION",
        "READY_FOR_SALE",
        "READY_FOR_DISTRIBUTION",
        "ACCEPTED",
    }
)
COPYABLE_RELEASE_TYPES = frozenset({"MANUAL", "AFTER_APPROVAL"})
LIVE_VERSION_STATES = frozenset({"READY_FOR_SALE", "READY_FOR_DISTRIBUTION"})
IN_FLIGHT_SUBMISSIONS = frozenset(
    {
        "WAITING_FOR_REVIEW",
        "IN_REVIEW",
        "UNRESOLVED_ISSUES",
        "CANCELING",
        "COMPLETING",
    }
)
ASSET_READY_STATES = frozenset({"PREPARE_FOR_SUBMISSION", "APPROVED", "COMPLETE"})
ROOT = Path(__file__).resolve().parents[1]
SHOT_ROOT = ROOT / "app-store" / "ios" / "1.0.4" / "screenshots"
NOTES_ROOT = ROOT / "app-store" / "ios" / "1.0.4" / "whats-new"

SendFunc = Callable[[str, str, dict[str, str], bytes | None, int], tuple[int, Any, bytes]]


class Stop(SystemExit):
    """A controlled stop. The message was already printed."""


def die(message: str) -> None:
    print(f"::error::{message}", file=sys.stderr)
    raise Stop(1)


def note_text(path: Path) -> str:
    raw = path.read_text(encoding="utf-8")
    if raw.endswith("\n"):
        raw = raw[:-1]
    if raw.endswith("\r"):
        raw = raw[:-1]
    return raw


def load_release_notes() -> dict[str, str]:
    notes: dict[str, str] = {}
    for locale, _folder in LOCALES:
        path = NOTES_ROOT / f"{locale}.txt"
        if not path.is_file():
            die(f"Missing What's New text at {path.relative_to(ROOT)}.")
        text = note_text(path)
        if not text.strip():
            die(f"What's New text for {locale} is empty.")
        if len(text) > 4000:
            die(f"What's New text for {locale} is longer than 4000 characters.")
        notes[locale] = text
    return notes


def png_has_trns(data: bytes) -> bool:
    pos = 8
    while pos + 12 <= len(data):
        length = int.from_bytes(data[pos : pos + 4], "big")
        chunk = data[pos + 4 : pos + 8]
        if chunk == b"tRNS":
            return True
        if chunk == b"IEND":
            return False
        pos += 12 + length
        if length < 0 or pos > len(data):
            break
    return False


def validate_png(path: Path) -> bytes:
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        die(f"{path.name} is not a PNG.")
    width, height, bit_depth, color_type = (
        int.from_bytes(data[16:20], "big"),
        int.from_bytes(data[20:24], "big"),
        data[24],
        data[25],
    )
    if (width, height) != SCREENSHOT_SIZE:
        die(f"{path.name} is {width}x{height}. iPhone 6.9\" screenshots must be 1320x2868.")
    if bit_depth != 8 or color_type != 2 or png_has_trns(data):
        die(f"{path.name} must be 8-bit RGB with no alpha channel.")
    return data


def load_screenshots() -> dict[str, list[dict[str, Any]]]:
    loaded: dict[str, list[dict[str, Any]]] = {}
    for locale, folder in LOCALES:
        directory = SHOT_ROOT / folder
        if not directory.is_dir():
            die(f"Missing screenshots directory {directory.relative_to(ROOT)}.")
        names = tuple(sorted(path.name for path in directory.iterdir() if path.is_file()))
        if names != EXPECTED_SCREENSHOTS:
            die(
                f"{directory.relative_to(ROOT)} must contain exactly "
                + ", ".join(EXPECTED_SCREENSHOTS)
                + "."
            )
        shots = []
        for name in EXPECTED_SCREENSHOTS:
            path = directory / name
            data = validate_png(path)
            shots.append(
                {
                    "name": name,
                    "data": data,
                    "md5": hashlib.md5(data).hexdigest(),
                    "reference": f"{VERSION} {locale} {name}",
                }
            )
        loaded[locale] = shots
    return loaded


def mutation_allowed(mode: str, confirm: str) -> bool:
    expected = CONFIRM_FOR_MODE.get(mode)
    return bool(expected) and confirm.strip() == expected


def version_is_editable(state: str) -> bool:
    return state in EDITABLE_VERSION_STATES


def parse_version(value: str) -> tuple[int, ...]:
    parts: list[int] = []
    for piece in value.split("."):
        if not piece.isdigit():
            return tuple(parts)
        parts.append(int(piece))
    return tuple(parts)


def template_version(versions: list[dict[str, Any]], current_id: str) -> dict[str, Any] | None:
    others = [
        version
        for version in versions
        if version["id"] != current_id and version.get("platform", "IOS") == "IOS"
    ]
    live = [version for version in others if version.get("state") in LIVE_VERSION_STATES]
    pool = live or others
    if not pool:
        return None
    return max(pool, key=lambda version: (parse_version(version.get("version") or ""), version.get("created") or ""))


def screenshot_systems(
    asset_api: bool,
    asset_count: int,
    classic_api: bool,
    classic_count: int,
) -> list[str]:
    systems: list[str] = []
    if asset_api and asset_count > 0:
        systems.append("asset")
    if classic_api and classic_count > 0:
        systems.append("classic")
    if not systems:
        if asset_api:
            systems.append("asset")
        elif classic_api:
            systems.append("classic")
    return systems


def review_item_targets(item: dict[str, Any]) -> list[tuple[str, str]]:
    targets: list[tuple[str, str]] = []
    for name, relationship in (item.get("relationships") or {}).items():
        if name == "reviewSubmission":
            continue
        data = (relationship or {}).get("data")
        if not data:
            continue
        rows = data if isinstance(data, list) else [data]
        for row in rows:
            if isinstance(row, dict) and row.get("id"):
                targets.append((name, str(row["id"])))
    return targets


def submission_is_only_this_version(items: list[dict[str, Any]], version_id: str) -> bool:
    if len(items) != 1:
        return False
    targets = review_item_targets(items[0])
    return targets == [("appStoreVersion", version_id)]


def _group_blob(group_id: str, group: dict[str, Any] | None) -> str:
    return (group_id + " " + json.dumps(group or {}, sort_keys=True)).upper()


def is_large_iphone_group(group_id: str, group: dict[str, Any] | None) -> bool:
    blob = _group_blob(group_id, group)
    if any(word in blob for word in ("IMESSAGE", "IPAD", "WATCH", "APPLE_TV", "VISION", "DESKTOP")):
        return False
    return "IPHONE" in blob


def _spec_id(spec: dict[str, Any]) -> str:
    for key in ("specId", "id", "identifier"):
        value = spec.get(key)
        if isinstance(value, str) and value:
            return value
    return ""


def _spec_is_1320x2868(spec: dict[str, Any]) -> bool:
    dimensions = spec.get("dimensions") or {}
    width = dimensions.get("minWidth", spec.get("width"))
    height = dimensions.get("minHeight", spec.get("height"))
    max_width = dimensions.get("maxWidth", width)
    max_height = dimensions.get("maxHeight", height)
    return width == max_width == 1320 and height == max_height == 2868


def _type_name(entry: dict[str, Any]) -> str:
    for key in ("id", "placementType", "type", "name"):
        value = entry.get(key)
        if isinstance(value, str) and value:
            return value
    return ""


def _mapping_pairs(mapping: Any) -> list[tuple[str, list[str]]]:
    if isinstance(mapping, list):
        pairs: list[tuple[str, list[str]]] = []
        for item in mapping:
            pairs.extend(_mapping_pairs(item))
        return pairs
    if not isinstance(mapping, dict):
        return []
    spec_values = None
    for key in ("specs", "specIds", "specifications"):
        if isinstance(mapping.get(key), list):
            spec_values = [str(item) for item in mapping[key]]
            break
    if spec_values is not None:
        group_id = ""
        for key in ("id", "groupId", "placementGroupId", "placementGroup", "group"):
            value = mapping.get(key)
            if isinstance(value, str) and value:
                group_id = value
                break
        return [(group_id, spec_values)] if group_id else []
    pairs = []
    for key, value in mapping.items():
        if isinstance(value, list) and all(isinstance(item, str) for item in value):
            pairs.append((str(key), [str(item) for item in value]))
        elif isinstance(value, dict):
            nested = _mapping_pairs(value)
            if nested:
                pairs.extend(nested)
            else:
                group_id = str(value.get("id") or key)
                specs = value.get("specs") or value.get("specIds") or []
                if isinstance(specs, list):
                    pairs.append((group_id, [str(item) for item in specs]))
    return pairs


def ref_attributes(payload: dict[str, Any]) -> dict[str, Any]:
    data = payload.get("data")
    if isinstance(data, list):
        if not data:
            return {}
        return data[0].get("attributes") or {}
    if isinstance(data, dict):
        return data.get("attributes") or {}
    return payload.get("attributes") or {}


def resolve_iphone_69_group(payload: dict[str, Any]) -> tuple[str | None, str]:
    attributes = ref_attributes(payload)
    specs = [item for item in attributes.get("imageSpecs") or [] if isinstance(item, dict)]
    groups = [item for item in attributes.get("placementProfileGroups") or [] if isinstance(item, dict)]
    types = [item for item in attributes.get("placementTypes") or [] if isinstance(item, dict)]
    target_specs = {spec_id for spec in specs if (spec_id := _spec_id(spec)) and _spec_is_1320x2868(spec)}
    screenshot_specs = set()
    for spec in specs:
        spec_id = _spec_id(spec)
        if spec_id not in target_specs:
            continue
        compatible = spec.get("compatiblePlacementTypes")
        if compatible is None or "APP_SCREENSHOT" in compatible:
            screenshot_specs.add(spec_id)
    group_by_id: dict[str, dict[str, Any]] = {}
    for group in groups:
        group_id = ""
        for key in ("id", "groupId", "identifier"):
            value = group.get(key)
            if isinstance(value, str) and value:
                group_id = value
                break
        if group_id:
            group_by_id[group_id] = group

    linked: set[str] = set()
    for entry in types:
        if _type_name(entry) != "APP_SCREENSHOT":
            continue
        mappings = None
        for key in ("specMappings", "mappings", "groups"):
            if entry.get(key) is not None:
                mappings = entry[key]
                break
        for group_id, spec_ids in _mapping_pairs(mappings):
            if screenshot_specs.intersection(spec_ids):
                linked.add(group_id)

    candidates = [group_id for group_id in linked if is_large_iphone_group(group_id, group_by_id.get(group_id))]
    if PREFERRED_GROUP in candidates:
        return PREFERRED_GROUP, "reference data maps this group to 1320x2868 screenshots"
    if len(candidates) == 1:
        return candidates[0], "reference data maps this group to 1320x2868 screenshots"
    if len(candidates) > 1:
        return None, "more than one iPhone group accepts 1320x2868: " + ", ".join(sorted(candidates))
    preferred_known = PREFERRED_GROUP in group_by_id and bool(screenshot_specs)
    if preferred_known:
        return PREFERRED_GROUP, "documented 6.9-inch group; reference data did not link specs to groups"
    if not screenshot_specs:
        return None, "reference data has no 1320x2868 screenshot specification"
    return None, "reference data did not identify the iPhone 6.9-inch placement group"


def b64url(data: bytes) -> str:
    import base64

    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def der_to_raw_es256(der: bytes) -> bytes:
    if not der or der[0] != 0x30:
        raise ValueError("OpenSSL did not return a DER signature.")
    index = 1
    sequence_length = der[index]
    index += 1
    if sequence_length & 0x80:
        count = sequence_length & 0x7F
        sequence_length = int.from_bytes(der[index : index + count], "big")
        index += count
    end = index + sequence_length

    def read_integer() -> bytes:
        nonlocal index
        if index >= end or der[index] != 0x02:
            raise ValueError("DER signature is missing an integer.")
        index += 1
        length = der[index]
        index += 1
        value = der[index : index + length]
        index += length
        value = value.lstrip(b"\x00") or b"\x00"
        if len(value) > 32:
            raise ValueError("DER signature integer is too long for P-256.")
        return value.rjust(32, b"\x00")

    raw = read_integer() + read_integer()
    if len(raw) != 64:
        raise ValueError("ES256 signature must be 64 bytes.")
    return raw


def issue_token(key_id: str, issuer_id: str, key_path: str) -> tuple[str, int]:
    now = int(time.time())
    header = {"alg": "ES256", "kid": key_id, "typ": "JWT"}
    payload = {
        "iss": issuer_id,
        "iat": now - 10,
        "exp": now + 15 * 60,
        "aud": "appstoreconnect-v1",
    }
    signing_input = (
        f"{b64url(json.dumps(header, separators=(',', ':')).encode())}."
        f"{b64url(json.dumps(payload, separators=(',', ':')).encode())}"
    ).encode()
    completed = subprocess.run(
        ["openssl", "dgst", "-sha256", "-sign", key_path],
        input=signing_input,
        capture_output=True,
        check=False,
    )
    if completed.returncode != 0:
        detail = completed.stderr.decode("utf-8", "replace")
        if "PRIVATE KEY" in detail or "BEGIN" in detail:
            detail = "openssl could not read the private key"
        die(f"Could not sign the App Store Connect token. {detail[:180]}")
    try:
        signature = der_to_raw_es256(completed.stdout)
    except ValueError as exc:
        die(str(exc))
    return signing_input.decode() + "." + b64url(signature), payload["exp"]


def redact(text: str) -> str:
    text = re.sub(r"Bearer\s+[A-Za-z0-9_\-\.]+", "Bearer [redacted]", text)
    text = re.sub(
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----",
        "[redacted key]",
        text,
        flags=re.DOTALL,
    )
    return text


def format_errors(status: int, errors: list[dict[str, Any]]) -> str:
    if not errors:
        return f"App Store Connect returned HTTP {status}."
    parts = []
    for error in errors[:5]:
        code = error.get("code") or ""
        title = error.get("title") or ""
        detail = error.get("detail") or ""
        parts.append(" ".join(piece for piece in (str(status), code, title, detail) if piece))
    return redact(" | ".join(parts))[:1200]


class AscError(Exception):
    def __init__(self, status: int, errors: list[dict[str, Any]], method: str, path: str):
        self.status = status
        self.errors = errors
        self.method = method
        self.path = path
        super().__init__(format_errors(status, errors))


class Scope:
    def __init__(self) -> None:
        self.ids = {APP_ID}

    def allow(self, resource_id: str) -> str:
        if resource_id in FORBIDDEN_APP_IDS:
            die(f"Refusing to use app {resource_id}.")
        if not resource_id or "/" in resource_id or resource_id.startswith("http"):
            die("Refusing an unusable App Store Connect resource id.")
        self.ids.add(resource_id)
        return resource_id

    def require(self, resource_id: str) -> None:
        if resource_id in FORBIDDEN_APP_IDS:
            die(f"Refusing to use app {resource_id}.")
        if resource_id not in self.ids:
            die(f"Refusing to change {resource_id}; it was not loaded for ABC Island Lingo.")


def iter_ids(value: Any) -> list[str]:
    found: list[str] = []
    if isinstance(value, dict):
        resource_id = value.get("id")
        if isinstance(resource_id, str):
            found.append(resource_id)
        for child in value.values():
            found.extend(iter_ids(child))
    elif isinstance(value, list):
        for child in value:
            found.extend(iter_ids(child))
    return found


def assert_public_url(url: str, upload: bool) -> None:
    for forbidden in FORBIDDEN_APP_IDS:
        if forbidden in url:
            die(f"Refusing a request that names app {forbidden}.")
    parsed = urllib.parse.urlparse(url)
    host = parsed.hostname or ""
    if parsed.scheme != "https":
        die("Refusing a non-HTTPS App Store Connect request.")
    if upload:
        if not (host == "apple.com" or host.endswith(".apple.com")):
            die(f"Refusing a screenshot upload host {host}.")
        return
    if host != API_HOST:
        die(f"Refusing a request to {host}.")
    if "/apps/" in parsed.path and f"/apps/{APP_ID}" not in parsed.path:
        die("Refusing to read an app other than ABC Island Lingo.")


def default_send(method: str, url: str, headers: dict[str, str], body: bytes | None, timeout: int):
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers, exc.read()


class Client:
    def __init__(self, token_provider: Callable[[], str], allow_mutation: bool, send: SendFunc | None = None):
        self.token_provider = token_provider
        self.allow_mutation = allow_mutation
        self.send = send or default_send
        self.scope = Scope()

    def _request(self, method: str, url: str, body: dict[str, Any] | None, timeout: int) -> dict[str, Any]:
        assert_public_url(url, upload=False)
        if method != "GET" and not self.allow_mutation:
            die(f"Status mode tried to {method} {urllib.parse.urlparse(url).path}.")
        parsed = urllib.parse.urlparse(url)
        path_parts = [part for part in parsed.path.split("/") if part]
        path_ids = [path_parts[2]] if len(path_parts) >= 3 else []
        body_ids = iter_ids(body) if body is not None else []
        if method != "GET":
            for resource_id in path_ids + body_ids:
                self.scope.require(resource_id)
        payload = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers = {
            "Authorization": f"Bearer {self.token_provider()}",
            "Accept": "application/json",
            "User-Agent": "abc-island-lingo-appstore-submit",
        }
        if payload is not None:
            headers["Content-Type"] = "application/json"
        delays = (1, 2, 4, 8)
        status = 0
        raw = b""
        for attempt, delay in enumerate(delays, start=1):
            try:
                status, response_headers, raw = self.send(method, url, headers, payload, timeout)
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
                if attempt == len(delays):
                    die(f"App Store Connect {method} {parsed.path} failed before a response.")
                time.sleep(delay)
                continue
            if status == 429 or (method == "GET" and status in {500, 502, 503, 504}):
                if attempt == len(delays):
                    break
                retry_after = 0
                try:
                    retry_after = int(response_headers.get("Retry-After") or 0)
                except (TypeError, ValueError, AttributeError):
                    retry_after = 0
                time.sleep(retry_after or delay)
                continue
            break
        if status == 204:
            return {}
        try:
            decoded = json.loads(raw.decode("utf-8")) if raw else {}
        except json.JSONDecodeError:
            decoded = {}
        if status >= 400:
            errors = decoded.get("errors") if isinstance(decoded, dict) else None
            raise AscError(status, errors or [], method, parsed.path)
        return decoded if isinstance(decoded, dict) else {}

    def get(self, path: str, query: dict[str, str] | None = None) -> dict[str, Any]:
        try:
            return self._get(path, query)
        except AscError as exc:
            reduced = query_without_limit_and_fields(query)
            if limit_not_allowed(exc) and reduced != query:
                print(f"App Store Connect rejected limit on {path}; retrying without limit or fields.")
                return self._get(path, reduced)
            raise

    def _get(self, path: str, query: dict[str, str] | None) -> dict[str, Any]:
        url = f"https://{API_HOST}{path}"
        if query:
            if query.get("filter[app]") not in (None, APP_ID):
                die("Refusing a query for an app other than ABC Island Lingo.")
            url += "?" + urllib.parse.urlencode(query)
        return self._request("GET", url, None, 60)

    def collection(self, path: str, query: dict[str, str] | None = None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        first = self.get(path, query)
        items = list(first.get("data") or [])
        included = list(first.get("included") or [])
        next_url = (first.get("links") or {}).get("next")
        pages = 1
        while next_url:
            pages += 1
            if pages > 20:
                die("App Store Connect returned too many pages.")
            assert_public_url(next_url, upload=False)
            page = self._request("GET", next_url, None, 60)
            items.extend(page.get("data") or [])
            included.extend(page.get("included") or [])
            next_url = (page.get("links") or {}).get("next")
        return items, included

    def mutate(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        return self._request(method, f"https://{API_HOST}{path}", body, 60)

    def upload(self, method: str, url: str, headers: dict[str, str], chunk: bytes) -> None:
        if not self.allow_mutation:
            die("Status mode tried to upload a screenshot.")
        assert_public_url(url, upload=True)
        if method.upper() != "PUT":
            die("Refusing a screenshot upload that is not an HTTP PUT.")
        safe_headers = {key: value for key, value in headers.items() if key.lower() != "authorization"}
        delays = (1, 2, 4)
        status = 0
        host = urllib.parse.urlparse(url).hostname or "upload host"
        for attempt, delay in enumerate(delays, start=1):
            try:
                status, _response_headers, _raw = self.send(method.upper(), url, safe_headers, chunk, 180)
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
                if attempt == len(delays):
                    die(f"Screenshot upload to {host} failed before a response.")
                time.sleep(delay)
                continue
            if status in {429, 500, 502, 503, 504} and attempt < len(delays):
                time.sleep(delay)
                continue
            break
        if status < 200 or status >= 300:
            die(f"Screenshot upload to {host} failed with HTTP {status}.")


def limit_not_allowed(exc: AscError) -> bool:
    if exc.status != 400:
        return False
    for error in exc.errors:
        text = f"{error.get('code') or ''} {error.get('detail') or ''}".lower()
        if "limit" in text and "not" in text and "allowed" in text:
            return True
        if "parameter 'limit'" in text or 'parameter "limit"' in text:
            return True
    return False


def query_without_limit_and_fields(query: dict[str, str] | None) -> dict[str, str] | None:
    if not query:
        return None
    reduced = {
        key: value
        for key, value in query.items()
        if key != "limit" and key != "fields" and not key.startswith("fields[")
    }
    return reduced or None


def attribute(resource: dict[str, Any], name: str, default: Any = None) -> Any:
    return (resource.get("attributes") or {}).get(name, default)


def included_map(included: list[dict[str, Any]]) -> dict[tuple[str, str], dict[str, Any]]:
    return {(item.get("type", ""), item.get("id", "")): item for item in included}


def relationship_id(resource: dict[str, Any], name: str) -> str | None:
    data = ((resource.get("relationships") or {}).get(name) or {}).get("data")
    if isinstance(data, dict):
        return data.get("id")
    return None


def allow_resources(client: Client, resources: list[dict[str, Any]]) -> None:
    for resource in resources:
        resource_id = resource.get("id")
        if isinstance(resource_id, str):
            client.scope.allow(resource_id)


def load_app(client: Client) -> dict[str, Any]:
    try:
        payload = client.get(f"/v1/apps/{APP_ID}")
    except AscError as exc:
        if exc.status in {401, 403}:
            die(
                "The App Store Connect API key cannot read ABC Island Lingo. "
                f"{exc}"
            )
        raise
    app = payload.get("data") or {}
    bundle = attribute(app, "bundleId")
    name = attribute(app, "name") or ""
    if app.get("id") != APP_ID or bundle != BUNDLE_ID:
        die(f"App {APP_ID} is {name!r} ({bundle}), not ABC Island Lingo ({BUNDLE_ID}). Nothing was changed.")
    print(f"App: {name} ({bundle}, id {APP_ID})")
    return app


def version_record(resource: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": resource["id"],
        "version": attribute(resource, "versionString") or "",
        "state": attribute(resource, "appStoreState") or "",
        "platform": attribute(resource, "platform") or "IOS",
        "release_type": attribute(resource, "releaseType"),
        "copyright": attribute(resource, "copyright"),
        "created": attribute(resource, "createdDate") or "",
    }


def list_versions(client: Client) -> list[dict[str, Any]]:
    resources, _included = client.collection(
        f"/v1/apps/{APP_ID}/appStoreVersions",
        {"filter[platform]": "IOS", "limit": "20"},
    )
    allow_resources(client, resources)
    versions = [version_record(resource) for resource in resources if attribute(resource, "platform", "IOS") == "IOS"]
    return versions


def find_target(versions: list[dict[str, Any]]) -> dict[str, Any] | None:
    matches = [version for version in versions if version["version"] == VERSION]
    if len(matches) > 1:
        die("More than one iOS version is numbered 1.0.4. Nothing further was changed.")
    return matches[0] if matches else None


def create_version(client: Client) -> dict[str, Any]:
    payload = client.mutate(
        "POST",
        "/v1/appStoreVersions",
        {
            "data": {
                "type": "appStoreVersions",
                "attributes": {"platform": "IOS", "versionString": VERSION},
                "relationships": {"app": {"data": {"type": "apps", "id": APP_ID}}},
            }
        },
    )
    resource = payload.get("data") or {}
    client.scope.allow(resource["id"])
    print(f"Created iOS version {VERSION} ({resource['id']}).")
    return version_record(resource)


def ensure_version(client: Client) -> tuple[dict[str, Any], list[dict[str, Any]], bool]:
    versions = list_versions(client)
    target = find_target(versions)
    created = False
    if target is None:
        try:
            target = create_version(client)
            created = True
        except AscError as exc:
            if exc.status != 409:
                die(f"Could not create version {VERSION}. {exc}")
            versions = list_versions(client)
            target = find_target(versions)
            if target is None:
                die(f"Version {VERSION} could not be created or reused. {exc}")
        versions = list_versions(client)
        target = find_target(versions) or target
    if target["state"] in ALREADY_MOVING_STATES:
        die(
            f"iOS {VERSION} is already {target['state']}. "
            "This workflow will not withdraw it or create another 1.0.4."
        )
    if not version_is_editable(target["state"]):
        die(f"iOS {VERSION} is {target['state'] or 'in an unknown state'}, so it was not edited.")
    print(f"Using iOS {VERSION} ({target['id']}) in {target['state']}.")
    return target, versions, created


def list_localizations(client: Client, version_id: str) -> list[dict[str, Any]]:
    resources, _included = client.collection(
        f"/v1/appStoreVersions/{version_id}/appStoreVersionLocalizations",
        {"limit": "50"},
    )
    allow_resources(client, resources)
    locales = []
    for resource in resources:
        locales.append(
            {
                "id": resource["id"],
                "locale": attribute(resource, "locale") or "",
                "whats_new": attribute(resource, "whatsNew"),
                "description": attribute(resource, "description"),
                "support_url": attribute(resource, "supportUrl"),
            }
        )
    return locales


def update_whats_new(client: Client, version_id: str, notes: dict[str, str]) -> list[dict[str, Any]]:
    locales: list[dict[str, Any]] = []
    by_locale: dict[str, dict[str, Any]] = {}
    for attempt in range(6):
        locales = list_localizations(client, version_id)
        by_locale = {item["locale"]: item for item in locales}
        if all(locale in by_locale for locale, _folder in LOCALES):
            break
        if attempt < 5:
            time.sleep(3)
    missing = [locale for locale, _folder in LOCALES if locale not in by_locale]
    if missing:
        present = ", ".join(sorted(by_locale)) or "none"
        die(
            "Version 1.0.4 has no localization for "
            + ", ".join(missing)
            + f". Existing locales: {present}. No localization was created."
        )
    for locale, _folder in LOCALES:
        item = by_locale[locale]
        if item["whats_new"] == notes[locale]:
            print(f"What's New for {locale} already matches.")
            continue
        client.mutate(
            "PATCH",
            f"/v1/appStoreVersionLocalizations/{item['id']}",
            {
                "data": {
                    "type": "appStoreVersionLocalizations",
                    "id": item["id"],
                    "attributes": {"whatsNew": notes[locale]},
                }
            },
        )
        print(f"Set What's New for {locale}.")
    return list_localizations(client, version_id)


def fill_empty_version_fields(client: Client, target: dict[str, Any], versions: list[dict[str, Any]]) -> dict[str, Any]:
    template = template_version(versions, target["id"])
    attributes: dict[str, Any] = {}
    if not target.get("release_type") and template and template.get("release_type") in COPYABLE_RELEASE_TYPES:
        attributes["releaseType"] = template["release_type"]
        print(f"Set releaseType to {template['release_type']} to match iOS {template['version']}.")
    elif not target.get("release_type") and template and template.get("release_type") == "SCHEDULED":
        die(
            "Version 1.0.4 has no release option, and the previous version is scheduled. "
            "This workflow will not pick a new release date."
        )
    if not (target.get("copyright") or "").strip() and template and (template.get("copyright") or "").strip():
        attributes["copyright"] = template["copyright"]
        print(f"Copied the copyright line from iOS {template['version']}.")
    if attributes:
        client.mutate(
            "PATCH",
            f"/v1/appStoreVersions/{target['id']}",
            {"data": {"type": "appStoreVersions", "id": target["id"], "attributes": attributes}},
        )
        versions = list_versions(client)
        target = find_target(versions) or target
    return target


def list_candidate_builds(client: Client) -> list[dict[str, Any]]:
    query = {
        "filter[app]": APP_ID,
        "filter[version]": BUILD_NUMBER,
        "include": "preReleaseVersion",
        "limit": "20",
    }
    try:
        resources, included = client.collection("/v1/builds", query)
    except AscError as exc:
        if exc.status != 400:
            raise
        resources, included = client.collection(
            "/v1/builds",
            {"filter[app]": APP_ID, "filter[version]": BUILD_NUMBER, "limit": "20"},
        )
    known = included_map(included)
    builds = []
    for resource in resources:
        if attribute(resource, "version") != BUILD_NUMBER:
            continue
        marketing = None
        pre_id = relationship_id(resource, "preReleaseVersion")
        if pre_id:
            pre = known.get(("preReleaseVersions", pre_id))
            if pre is None:
                try:
                    pre_payload = client.get(f"/v1/preReleaseVersions/{pre_id}")
                    pre = pre_payload.get("data")
                except AscError:
                    pre = None
            if pre:
                marketing = attribute(pre, "version")
        if marketing != VERSION:
            continue
        client.scope.allow(resource["id"])
        builds.append(
            {
                "id": resource["id"],
                "build_number": BUILD_NUMBER,
                "marketing_version": marketing,
                "processing_state": attribute(resource, "processingState") or "",
                "expired": bool(attribute(resource, "expired")),
                "uploaded_date": attribute(resource, "uploadedDate") or "",
                "encryption": attribute(resource, "usesNonExemptEncryption"),
            }
        )
    usable = [build for build in builds if not build["expired"]]
    if len(usable) > 1:
        die(f"Found {len(usable)} unexpired builds for {VERSION} ({BUILD_NUMBER}). Refusing to guess.")
    return usable


def refresh_build(client: Client, build_id: str) -> dict[str, Any]:
    resource = client.get(f"/v1/builds/{build_id}").get("data") or {}
    return {
        "id": build_id,
        "build_number": attribute(resource, "version") or BUILD_NUMBER,
        "marketing_version": VERSION,
        "processing_state": attribute(resource, "processingState") or "",
        "expired": bool(attribute(resource, "expired")),
        "uploaded_date": attribute(resource, "uploadedDate") or "",
        "encryption": attribute(resource, "usesNonExemptEncryption"),
    }


def wait_for_build(client: Client, build: dict[str, Any]) -> dict[str, Any]:
    deadline = time.time() + 40 * 60
    while build["processing_state"] not in {"VALID", "FAILED", "INVALID"}:
        if time.time() > deadline:
            die(
                f"Build {VERSION} ({BUILD_NUMBER}) is still {build['processing_state'] or 'unprocessed'}. "
                "Run this workflow again after Apple finishes processing it. Nothing was submitted."
            )
        print(f"Build {VERSION} ({BUILD_NUMBER}) processingState={build['processing_state'] or 'UNKNOWN'}.")
        time.sleep(20)
        build = refresh_build(client, build["id"])
    print(f"Build {VERSION} ({BUILD_NUMBER}) processingState={build['processing_state']}.")
    if build["processing_state"] != "VALID":
        die(f"Build {VERSION} ({BUILD_NUMBER}) is {build['processing_state']}. It was not attached.")
    return build


def ensure_encryption(client: Client, build: dict[str, Any]) -> dict[str, Any]:
    if build["encryption"] is not None:
        print(f"Build usesNonExemptEncryption={build['encryption']}.")
        return build
    client.mutate(
        "PATCH",
        f"/v1/builds/{build['id']}",
        {
            "data": {
                "type": "builds",
                "id": build["id"],
                "attributes": {"usesNonExemptEncryption": False},
            }
        },
    )
    print(f"Set usesNonExemptEncryption=false on build {BUILD_NUMBER}. The app uses standard HTTPS only.")
    return refresh_build(client, build["id"])


def attach_build(client: Client, version_id: str, build_id: str) -> None:
    try:
        current = client.get(f"/v1/appStoreVersions/{version_id}/relationships/build")
    except AscError as exc:
        if exc.status != 404:
            raise
        current = {}
    current_id = (current.get("data") or {}).get("id")
    if current_id == build_id:
        print(f"Build {BUILD_NUMBER} is already attached to {VERSION}.")
        return
    if current_id:
        client.scope.allow(current_id)
    client.mutate(
        "PATCH",
        f"/v1/appStoreVersions/{version_id}/relationships/build",
        {"data": {"type": "builds", "id": build_id}},
    )
    print(f"Attached build {VERSION} ({BUILD_NUMBER}) to version {VERSION}.")


def asset_library_id(client: Client) -> str | None:
    try:
        payload = client.get(f"/v1/apps/{APP_ID}/assetLibrary")
    except AscError as exc:
        if exc.status in {400, 403, 404}:
            print(f"Asset library is not available ({exc.status}).")
            return None
        raise
    library = payload.get("data") or {}
    library_id = library.get("id")
    if not library_id:
        return None
    client.scope.allow(library_id)
    return library_id


def load_group(client: Client) -> tuple[str | None, str]:
    try:
        payload = client.get(
            "/v1/appAssetLibraryRefData",
            {"fields[appAssetLibraryRefData]": "imageSpecs,placementProfileGroups,placementTypes"},
        )
    except AscError as exc:
        if exc.status not in {400, 403, 404}:
            return None, f"asset library reference data is unusable ({exc})"
        try:
            payload = client.get("/v1/appAssetLibraryRefData")
        except AscError as second:
            return None, f"asset library reference data is unusable ({second})"
    group_id, reason = resolve_iphone_69_group(payload)
    if not group_id:
        print(f"iPhone 6.9\" placement group was not resolved ({reason}).")
        return None, reason
    print(f"iPhone 6.9\" placement group: {group_id} ({reason}).")
    return group_id, reason


def list_placements(
    client: Client,
    localization_id: str,
    group_id: str | None,
    strict: bool,
) -> tuple[bool, list[dict[str, Any]]]:
    if not group_id:
        return False, []
    queries = [
        {
            "filter[placementType]": "APP_SCREENSHOT",
            "filter[placementGroup]": group_id,
            "limit": "20",
            "sort": "placementGroupPosition",
            "include": "image",
        },
        {
            "filter[placementType]": "APP_SCREENSHOT",
            "filter[placementGroup]": group_id,
            "limit": "20",
            "include": "image",
        },
        {"filter[placementType]": "APP_SCREENSHOT", "filter[placementGroup]": group_id, "limit": "20"},
    ]
    resources: list[dict[str, Any]] | None = None
    included: list[dict[str, Any]] = []
    last_error: AscError | None = None
    for query in queries:
        try:
            resources, included = client.collection(
                f"/v1/appStoreVersionLocalizations/{localization_id}/placements",
                query,
            )
            break
        except AscError as exc:
            last_error = exc
            if exc.status in {403, 404}:
                return False, []
            if exc.status != 400:
                raise
    if resources is None:
        message = f"Could not list iPhone 6.9\" screenshots. {last_error}"
        if strict:
            die(message)
        print(message)
        return False, []
    known = included_map(included)
    placements = []
    for resource in resources:
        if attribute(resource, "placementType") not in (None, "APP_SCREENSHOT"):
            continue
        if attribute(resource, "placementGroup") != group_id:
            if strict:
                die("A screenshot placement did not name the iPhone 6.9\" group, so none were changed.")
            continue
        image_id = relationship_id(resource, "image")
        image = known.get(("appAssetLibraryImages", image_id or ""))
        image_asset = attribute(image, "imageAsset") if image else None
        client.scope.allow(resource["id"])
        if image_id:
            client.scope.allow(image_id)
        placements.append(
            {
                "id": resource["id"],
                "group": group_id,
                "image_id": image_id,
                "file_name": attribute(image, "fileName") if image else "",
                "reference": attribute(image, "referenceName") if image else "",
                "state": attribute(image, "state") if image else "",
                "width": (image_asset or {}).get("width") if isinstance(image_asset, dict) else None,
                "height": (image_asset or {}).get("height") if isinstance(image_asset, dict) else None,
            }
        )
    return True, placements


def placements_are_ours(placements: list[dict[str, Any]], shots: list[dict[str, Any]]) -> bool:
    if len(placements) != len(shots):
        return False
    for placement, shot in zip(placements, shots):
        if placement["reference"] != shot["reference"]:
            return False
        if placement["state"] not in ASSET_READY_STATES:
            return False
        if placement["width"] != 1320 or placement["height"] != 2868:
            return False
    return True


def reserve_image(client: Client, library_id: str, shot: dict[str, Any]) -> dict[str, Any]:
    payload = client.mutate(
        "POST",
        "/v1/appAssetLibraryImages",
        {
            "data": {
                "type": "appAssetLibraryImages",
                "attributes": {
                    "fileName": shot["name"],
                    "fileSize": len(shot["data"]),
                    "category": "APP_SCREENSHOTS_AND_PREVIEWS",
                    "referenceName": shot["reference"],
                },
                "relationships": {"assetLibrary": {"data": {"type": "appAssetLibraries", "id": library_id}}},
            }
        },
    )
    image = payload.get("data") or {}
    client.scope.allow(image["id"])
    return image


def upload_operations(client: Client, operations: list[dict[str, Any]], data: bytes) -> None:
    covered = 0
    for operation in operations:
        offset = int(operation.get("offset") or 0)
        length = int(operation.get("length") or 0)
        chunk = data[offset : offset + length]
        if len(chunk) != length:
            die("App Store Connect asked for a screenshot byte range the file does not contain.")
        headers = {
            item["name"]: item["value"]
            for item in operation.get("requestHeaders") or []
            if item.get("name") and item.get("value") is not None
        }
        client.upload(str(operation.get("method") or "PUT"), str(operation["url"]), headers, chunk)
        covered += length
    if covered != len(data):
        die("Screenshot upload parts did not cover the whole file.")


def wait_for_images(client: Client, image_ids: list[str]) -> None:
    pending = list(image_ids)
    deadline = time.time() + 20 * 60
    while pending:
        if time.time() > deadline:
            die("Screenshots did not finish processing. Nothing was submitted.")
        still = []
        for image_id in pending:
            resource = client.get(f"/v1/appAssetLibraryImages/{image_id}").get("data") or {}
            state = attribute(resource, "state") or ""
            if state in ASSET_READY_STATES:
                image_asset = attribute(resource, "imageAsset") or {}
                width = image_asset.get("width") if isinstance(image_asset, dict) else None
                height = image_asset.get("height") if isinstance(image_asset, dict) else None
                if width == 1320 and height == 2868:
                    continue
                if width is None or height is None:
                    still.append(image_id)
                    continue
                die(f"Processed screenshot {attribute(resource, 'fileName')} is {width}x{height}.")
            if state == "FAILED":
                detail = attribute(resource, "stateDetails") or "processing failed"
                die(f"Screenshot processing failed ({detail}).")
            still.append(image_id)
        pending = still
        if pending:
            print(f"Waiting for {len(pending)} screenshot(s) to finish processing.")
            time.sleep(5)


def replace_asset_placements(
    client: Client,
    library_id: str,
    group_id: str,
    localization: dict[str, Any],
    shots: list[dict[str, Any]],
) -> None:
    available, existing = list_placements(client, localization["id"], group_id, strict=True)
    if not available:
        die(f"Could not read iPhone 6.9\" screenshots for {localization['locale']}.")
    if placements_are_ours(existing, shots):
        print(f"{localization['locale']} iPhone 6.9\" screenshots already match this release.")
        return
    images = [reserve_image(client, library_id, shot) for shot in shots]
    for image, shot in zip(images, shots):
        upload_operations(client, attribute(image, "uploadOperations") or [], shot["data"])
        client.mutate(
            "PATCH",
            f"/v1/appAssetLibraryImages/{image['id']}",
            {"data": {"type": "appAssetLibraryImages", "id": image["id"], "attributes": {"uploaded": True}}},
        )
    wait_for_images(client, [image["id"] for image in images])
    _available, current = list_placements(client, localization["id"], group_id, strict=True)
    for placement in current:
        client.mutate("DELETE", f"/v1/appAssetLibraryPlacements/{placement['id']}")
    _available, leftover = list_placements(client, localization["id"], group_id, strict=True)
    if leftover:
        die(f"Could not remove the existing iPhone 6.9\" screenshots for {localization['locale']}.")
    placed_ids = []
    for image in images:
        created = client.mutate(
            "POST",
            "/v1/appAssetLibraryPlacements",
            {
                "data": {
                    "type": "appAssetLibraryPlacements",
                    "attributes": {"placementType": "APP_SCREENSHOT", "placementGroup": group_id},
                    "relationships": {
                        "image": {"data": {"type": "appAssetLibraryImages", "id": image["id"]}},
                        "appStoreVersionLocalization": {
                            "data": {"type": "appStoreVersionLocalizations", "id": localization["id"]}
                        },
                    },
                }
            },
        )
        placement_id = (created.get("data") or {})["id"]
        client.scope.allow(placement_id)
        placed_ids.append(placement_id)
    client.mutate(
        "POST",
        "/v1/appAssetLibraryPlacementOrderingRequests",
        {
            "data": {
                "type": "appAssetLibraryPlacementOrderingRequests",
                "attributes": {"placementGroup": group_id},
                "relationships": {
                    "orderedPlacements": {
                        "data": [{"type": "appAssetLibraryPlacements", "id": placement_id} for placement_id in placed_ids]
                    },
                    "appStoreVersionLocalization": {
                        "data": {"type": "appStoreVersionLocalizations", "id": localization["id"]}
                    },
                },
            }
        },
    )
    print(f"Replaced {localization['locale']} iPhone 6.9\" asset-library screenshots.")


def list_classic(client: Client, localization_id: str) -> tuple[str | None, list[dict[str, Any]], bool]:
    try:
        sets, _included = client.collection(
            f"/v1/appStoreVersionLocalizations/{localization_id}/appScreenshotSets",
            {"limit": "20"},
        )
    except AscError as exc:
        if exc.status in {403, 404}:
            return None, [], False
        raise
    matched = [item for item in sets if attribute(item, "screenshotDisplayType") == CLASSIC_DISPLAY]
    if len(matched) > 1:
        die(f"More than one {CLASSIC_DISPLAY} screenshot set exists. Nothing further was changed.")
    if not matched:
        return None, [], True
    set_id = matched[0]["id"]
    client.scope.allow(set_id)
    shots, _shot_included = client.collection(f"/v1/appScreenshotSets/{set_id}/appScreenshots", {"limit": "20"})
    allow_resources(client, shots)
    rows = []
    for shot in shots:
        delivery = attribute(shot, "assetDeliveryState") or {}
        rows.append(
            {
                "id": shot["id"],
                "file_name": attribute(shot, "fileName") or "",
                "checksum": (attribute(shot, "sourceFileChecksum") or "").lower(),
                "state": (delivery.get("state") if isinstance(delivery, dict) else "") or "",
            }
        )
    return set_id, rows, True


def classic_is_ours(rows: list[dict[str, Any]], shots: list[dict[str, Any]]) -> bool:
    if len(rows) != len(shots):
        return False
    for row, shot in zip(rows, shots):
        if row["file_name"] != shot["name"] or row["checksum"] != shot["md5"] or row["state"] != "COMPLETE":
            return False
    return True


def classic_ids(rows: list[dict[str, Any]]) -> list[str]:
    return [row["id"] for row in rows]


def upload_classic_shot(client: Client, set_id: str, shot: dict[str, Any]) -> str:
    created = client.mutate(
        "POST",
        "/v1/appScreenshots",
        {
            "data": {
                "type": "appScreenshots",
                "attributes": {"fileName": shot["name"], "fileSize": len(shot["data"])},
                "relationships": {"appScreenshotSet": {"data": {"type": "appScreenshotSets", "id": set_id}}},
            }
        },
    )
    resource = created.get("data") or {}
    client.scope.allow(resource["id"])
    upload_operations(client, attribute(resource, "uploadOperations") or [], shot["data"])
    client.mutate(
        "PATCH",
        f"/v1/appScreenshots/{resource['id']}",
        {
            "data": {
                "type": "appScreenshots",
                "id": resource["id"],
                "attributes": {"uploaded": True, "sourceFileChecksum": shot["md5"]},
            }
        },
    )
    return resource["id"]


def wait_for_classic(client: Client, screenshot_ids: list[str]) -> None:
    pending = list(screenshot_ids)
    deadline = time.time() + 20 * 60
    while pending:
        if time.time() > deadline:
            die("Classic screenshots did not finish processing. Nothing was submitted.")
        still = []
        for screenshot_id in pending:
            resource = client.get(f"/v1/appScreenshots/{screenshot_id}").get("data") or {}
            delivery = attribute(resource, "assetDeliveryState") or {}
            state = delivery.get("state") if isinstance(delivery, dict) else ""
            if state == "COMPLETE":
                continue
            if state == "FAILED":
                errors = delivery.get("errors") if isinstance(delivery, dict) else None
                die(f"Classic screenshot processing failed ({errors or 'FAILED'}).")
            still.append(screenshot_id)
        pending = still
        if pending:
            print(f"Waiting for {len(pending)} classic screenshot(s) to finish processing.")
            time.sleep(5)


def ensure_classic_set(client: Client, localization_id: str, set_id: str | None) -> str:
    if set_id:
        return set_id
    created = client.mutate(
        "POST",
        "/v1/appScreenshotSets",
        {
            "data": {
                "type": "appScreenshotSets",
                "attributes": {"screenshotDisplayType": CLASSIC_DISPLAY},
                "relationships": {
                    "appStoreVersionLocalization": {
                        "data": {"type": "appStoreVersionLocalizations", "id": localization_id}
                    }
                },
            }
        },
    )
    new_id = (created.get("data") or {})["id"]
    client.scope.allow(new_id)
    return new_id


def classic_files_match(rows: list[dict[str, Any]], shots: list[dict[str, Any]]) -> bool:
    got = sorted((row["file_name"], row["checksum"], row["state"]) for row in rows)
    expected = sorted((shot["name"], shot["md5"], "COMPLETE") for shot in shots)
    return got == expected


def replace_classic_set(
    client: Client,
    localization: dict[str, Any],
    set_id: str | None,
    rows: list[dict[str, Any]],
    shots: list[dict[str, Any]],
) -> None:
    if classic_is_ours(rows, shots):
        print(f"{localization['locale']} classic iPhone 6.9\" screenshots already match this release.")
        return
    set_id = ensure_classic_set(client, localization["id"], set_id)
    if classic_files_match(rows, shots):
        by_name = {row["file_name"]: row["id"] for row in rows}
        client.mutate(
            "PATCH",
            f"/v1/appScreenshotSets/{set_id}/relationships/appScreenshots",
            {"data": [{"type": "appScreenshots", "id": by_name[shot["name"]]} for shot in shots]},
        )
        print(f"Reordered {localization['locale']} classic {CLASSIC_DISPLAY} screenshots.")
        return
    for row in rows:
        client.mutate("DELETE", f"/v1/appScreenshots/{row['id']}")
    uploaded = [upload_classic_shot(client, set_id, shot) for shot in shots]
    wait_for_classic(client, uploaded)
    client.mutate(
        "PATCH",
        f"/v1/appScreenshotSets/{set_id}/relationships/appScreenshots",
        {"data": [{"type": "appScreenshots", "id": screenshot_id} for screenshot_id in uploaded]},
    )
    print(f"Replaced {localization['locale']} classic {CLASSIC_DISPLAY} screenshots.")


def resolve_asset_library(client: Client) -> tuple[str | None, str | None]:
    """Return the asset library id and 6.9\" group, or neither when that API cannot be used."""
    try:
        library_id = asset_library_id(client)
    except AscError as exc:
        print(f"Asset library is unusable ({exc}). Using classic {CLASSIC_DISPLAY} screenshots.")
        return None, None
    if not library_id:
        print(f"Asset library is unavailable. Using classic {CLASSIC_DISPLAY} screenshots.")
        return None, None
    group_id, reason = load_group(client)
    if not group_id:
        print(f"Asset library screenshots will not be used ({reason}). Using classic {CLASSIC_DISPLAY} screenshots.")
        return None, None
    return library_id, group_id


def replace_screenshots(client: Client, locales: list[dict[str, Any]], shots_by_locale: dict[str, list[dict[str, Any]]]) -> None:
    by_locale = {item["locale"]: item for item in locales}
    library_id, group_id = resolve_asset_library(client)
    for locale, _folder in LOCALES:
        localization = by_locale[locale]
        shots = shots_by_locale[locale]
        asset_api, placements = (
            list_placements(client, localization["id"], group_id, strict=False)
            if library_id and group_id
            else (False, [])
        )
        set_id, classic_rows, classic_api = list_classic(client, localization["id"])
        systems = screenshot_systems(asset_api, len(placements), classic_api, len(classic_rows))
        if not systems:
            die(f"Could not read screenshot sets for {locale}.")
        print(
            f"{locale}: asset-library 6.9\" screenshots={len(placements) if asset_api else 'unavailable'}, "
            f"classic {CLASSIC_DISPLAY} screenshots={len(classic_rows) if classic_api else 'unavailable'}."
        )
        before_classic = classic_ids(classic_rows)
        if "asset" in systems and library_id and group_id:
            replace_asset_placements(client, library_id, group_id, localization, shots)
            set_id, classic_rows, classic_api = list_classic(client, localization["id"])
            if classic_ids(classic_rows) != before_classic:
                print(f"{locale}: the classic screenshot set changed with the asset library, so it was not uploaded twice.")
                systems = [system for system in systems if system != "classic"]
        if "classic" in systems and classic_api:
            replace_classic_set(client, localization, set_id, classic_rows, shots)


def list_submissions(client: Client) -> list[dict[str, Any]]:
    try:
        resources, _included = client.collection(
            f"/v1/apps/{APP_ID}/reviewSubmissions",
            {"filter[platform]": "IOS", "limit": "20"},
        )
    except AscError as exc:
        if exc.status != 400:
            raise
        resources, _included = client.collection(f"/v1/apps/{APP_ID}/reviewSubmissions", {"limit": "20"})
        resources = [item for item in resources if attribute(item, "platform") in (None, "IOS")]
    allow_resources(client, resources)
    return [
        {"id": item["id"], "state": attribute(item, "state") or "", "platform": attribute(item, "platform") or "IOS"}
        for item in resources
    ]


def list_items(client: Client, submission_id: str) -> list[dict[str, Any]]:
    try:
        resources, _included = client.collection(
            f"/v1/reviewSubmissions/{submission_id}/items",
            {"limit": "50", "include": "appStoreVersion"},
        )
    except AscError as exc:
        if exc.status != 400:
            raise
        resources, _included = client.collection(
            f"/v1/reviewSubmissions/{submission_id}/items",
            {"limit": "50"},
        )
    allow_resources(client, resources)
    return resources


def describe_items(items: list[dict[str, Any]]) -> str:
    if not items:
        return "no items"
    parts = []
    for item in items:
        targets = review_item_targets(item) or [("unlinked", item.get("id", ""))]
        parts.append(", ".join(f"{name} {resource_id}" for name, resource_id in targets))
    return "; ".join(parts)


def submit_review(client: Client, version_id: str) -> None:
    submissions = list_submissions(client)
    in_flight = [item for item in submissions if item["state"] in IN_FLIGHT_SUBMISSIONS]
    if in_flight:
        die(
            "An iOS review submission is already "
            + ", ".join(f"{item['state']} ({item['id']})" for item in in_flight)
            + ". This workflow will not cancel it or start another."
        )
    drafts = [item for item in submissions if item["state"] == "READY_FOR_REVIEW"]
    if len(drafts) > 1:
        die("More than one unsent iOS review submission exists. Nothing was submitted.")
    if drafts:
        submission_id = drafts[0]["id"]
        items = list_items(client, submission_id)
        extra = [item for item in items if review_item_targets(item) != [("appStoreVersion", version_id)]]
        if extra:
            die(
                "The open review submission contains "
                + describe_items(items)
                + ". It was left unchanged so in-app purchases and other items are not submitted."
            )
        if not any(review_item_targets(item) == [("appStoreVersion", version_id)] for item in items):
            created = client.mutate(
                "POST",
                "/v1/reviewSubmissionItems",
                {
                    "data": {
                        "type": "reviewSubmissionItems",
                        "relationships": {
                            "reviewSubmission": {"data": {"type": "reviewSubmissions", "id": submission_id}},
                            "appStoreVersion": {"data": {"type": "appStoreVersions", "id": version_id}},
                        },
                    }
                },
            )
            client.scope.allow((created.get("data") or {})["id"])
    else:
        created = client.mutate(
            "POST",
            "/v1/reviewSubmissions",
            {
                "data": {
                    "type": "reviewSubmissions",
                    "attributes": {"platform": "IOS"},
                    "relationships": {"app": {"data": {"type": "apps", "id": APP_ID}}},
                }
            },
        )
        submission_id = (created.get("data") or {})["id"]
        client.scope.allow(submission_id)
        item = client.mutate(
            "POST",
            "/v1/reviewSubmissionItems",
            {
                "data": {
                    "type": "reviewSubmissionItems",
                    "relationships": {
                        "reviewSubmission": {"data": {"type": "reviewSubmissions", "id": submission_id}},
                        "appStoreVersion": {"data": {"type": "appStoreVersions", "id": version_id}},
                    },
                }
            },
        )
        client.scope.allow((item.get("data") or {})["id"])
    items = list_items(client, submission_id)
    if not submission_is_only_this_version(items, version_id):
        die(
            "Refusing to submit because the review submission is not limited to iOS 1.0.4 ("
            + describe_items(items)
            + ")."
        )
    updated = client.mutate(
        "PATCH",
        f"/v1/reviewSubmissions/{submission_id}",
        {"data": {"type": "reviewSubmissions", "id": submission_id, "attributes": {"submitted": True}}},
    )
    state = attribute(updated.get("data") or {}, "state") or "submitted"
    print(f"Submitted iOS {VERSION} for review. Review submission {submission_id} is {state}.")


def require_ready(locales: list[dict[str, Any]], notes: dict[str, str]) -> None:
    by_locale = {item["locale"]: item for item in locales}
    for locale, _folder in LOCALES:
        item = by_locale[locale]
        if item["whats_new"] != notes[locale]:
            die(f"What's New for {locale} does not match the release notes. Nothing was submitted.")
        if not (item["description"] or "").strip() or not (item["support_url"] or "").strip():
            die(f"{locale} is missing a description or support URL. Those fields were not invented, and nothing was submitted.")
    others = [
        item["locale"]
        for item in locales
        if item["locale"] not in notes and not (item["whats_new"] or "").strip()
    ]
    if others:
        die(
            "These locales have no What's New text: "
            + ", ".join(others)
            + ". This workflow only writes en-US, nl-NL, and es-MX, so nothing was submitted."
        )


def print_status(
    versions: list[dict[str, Any]],
    target: dict[str, Any] | None,
    locales: list[dict[str, Any]],
    builds: list[dict[str, Any]],
    notes: dict[str, str],
    client: Client | None = None,
) -> None:
    print("iOS versions:")
    if not versions:
        print("- none")
    for version in versions:
        print(
            f"- {version['version']} {version['state']} releaseType={version['release_type'] or 'unset'} "
            f"copyright={'set' if version['copyright'] else 'unset'}"
        )
    if target is None:
        print(f"No iOS version {VERSION} exists yet.")
    else:
        print(f"Target version: {target['version']} ({target['id']}) {target['state']}.")
    if not builds:
        print(f"Build {VERSION} ({BUILD_NUMBER}) was not found.")
    for build in builds:
        print(
            f"Build {build['marketing_version']} ({build['build_number']}) "
            f"processingState={build['processing_state'] or 'UNKNOWN'} "
            f"expired={build['expired']} usesNonExemptEncryption={build['encryption']} id={build['id']}"
        )
    if target and client and locales:
        library_id = asset_library_id(client)
        group_id = None
        if library_id:
            group_id, _reason = load_group(client)
        for locale in locales:
            marker = "matches" if locale["locale"] in notes and locale["whats_new"] == notes[locale["locale"]] else "different"
            if locale["locale"] not in notes:
                marker = "not managed by this workflow"
            print(
                f"Locale {locale['locale']}: What's New {marker}; "
                f"description={'set' if locale['description'] else 'empty'}; "
                f"supportUrl={'set' if locale['support_url'] else 'empty'}"
            )
            if locale["locale"] in notes:
                asset_ok, placements = (
                    list_placements(client, locale["id"], group_id, strict=False) if group_id else (False, [])
                )
                set_id, rows, classic_api = list_classic(client, locale["id"])
                del set_id
                asset_label = str(len(placements)) if asset_ok else "unavailable"
                classic_label = str(len(rows)) if classic_api else "unavailable"
                names = ", ".join(row["file_name"] or row["reference"] or row["id"] for row in (placements or rows)[:10])
                print(f"  iPhone 6.9\" asset library: {asset_label}; classic {CLASSIC_DISPLAY}: {classic_label}. {names}")
    if client:
        try:
            submissions = list_submissions(client)
        except AscError as exc:
            print(f"Review submissions could not be read ({exc}).")
            submissions = []
        if not submissions:
            print("Review submissions: none listed.")
        for submission in submissions:
            try:
                items = list_items(client, submission["id"])
                detail = describe_items(items)
            except AscError as exc:
                detail = str(exc)
            print(f"Review submission {submission['id']} {submission['state']}: {detail}")


def validate_local_files() -> None:
    notes = load_release_notes()
    shots = load_screenshots()
    if set(notes) != {locale for locale, _folder in LOCALES}:
        die("What's New locales did not match en-US, nl-NL, and es-MX.")
    if set(shots) != {locale for locale, _folder in LOCALES}:
        die("Screenshot locales did not match en-US, nl-NL, and es-MX.")
    for locale, rows in shots.items():
        if [row["name"] for row in rows] != list(EXPECTED_SCREENSHOTS):
            die(f"Screenshot order for {locale} is not filename order.")
    print("Local 1.0.4 screenshots and What's New text match the files in this repository.")


def check_key_material() -> tuple[str, str, str]:
    key_id = (os.environ.get("ASC_KEY_ID") or "").strip()
    issuer_id = (os.environ.get("ASC_ISSUER_ID") or "").strip()
    key_path = (os.environ.get("ASC_KEY_PATH") or "").strip()
    missing = [
        name
        for name, value in (("ASC_KEY_ID", key_id), ("ASC_ISSUER_ID", issuer_id), ("ASC_KEY_PATH", key_path))
        if not value
    ]
    if missing:
        die("Missing " + ", ".join(missing) + ".")
    if not re.fullmatch(r"[A-Za-z0-9]{8,32}", key_id):
        die("ASC_KEY_ID does not look like an App Store Connect Key ID.")
    if not re.fullmatch(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", issuer_id):
        die("ASC_ISSUER_ID does not look like an Issuer ID.")
    key_file = Path(key_path)
    if not key_file.is_file():
        die("The App Store Connect API key file is missing.")
    text = key_file.read_text(encoding="utf-8", errors="replace")
    if "PRIVATE KEY" not in text:
        die("The App Store Connect API key file is not a private key.")
    return key_id, issuer_id, key_path


def make_client(allow_mutation: bool) -> Client:
    key_id, issuer_id, key_path = check_key_material()
    cache = {"value": "", "exp": 0}

    def provider() -> str:
        if time.time() > cache["exp"] - 60:
            cache["value"], cache["exp"] = issue_token(key_id, issuer_id, key_path)
        return str(cache["value"])

    print("App Store Connect API key is present.")
    return Client(provider, allow_mutation)


def run_status(client: Client) -> None:
    notes = load_release_notes()
    load_screenshots()
    load_app(client)
    versions = list_versions(client)
    target = find_target(versions)
    locales = list_localizations(client, target["id"]) if target else []
    builds = list_candidate_builds(client)
    print_status(versions, target, locales, builds, notes, client)
    print("Status mode changes nothing.")


def run_submit(client: Client) -> None:
    notes = load_release_notes()
    shots = load_screenshots()
    load_app(client)
    target, versions, _created = ensure_version(client)
    target = fill_empty_version_fields(client, target, versions)
    locales = update_whats_new(client, target["id"], notes)
    replace_screenshots(client, locales, shots)
    builds = list_candidate_builds(client)
    if not builds:
        die(f"Build {VERSION} ({BUILD_NUMBER}) was not found. Nothing was submitted.")
    build = wait_for_build(client, builds[0])
    build = ensure_encryption(client, build)
    attach_build(client, target["id"], build["id"])
    locales = list_localizations(client, target["id"])
    require_ready(locales, notes)
    versions = list_versions(client)
    current = find_target(versions)
    if current is None or current["id"] != target["id"]:
        die("Version 1.0.4 disappeared before submission. Nothing was submitted.")
    if current["state"] in ALREADY_MOVING_STATES:
        die(f"Version 1.0.4 moved to {current['state']} before submission. Nothing further was submitted.")
    submit_review(client, target["id"])


def release_version(client: Client) -> None:
    """Release the approved iOS 1.0.4 version. This creates no other App Store change."""
    load_app(client)
    versions = list_versions(client)
    target = find_target(versions)
    if target is None:
        die(f"No iOS version {VERSION} exists. Nothing was released.")
    if target["id"] != VERSION_ID:
        die(
            f"iOS {VERSION} is {target['id']}, not the approved version {VERSION_ID}. Nothing was released."
        )
    state = target["state"]
    if state in {
        "PROCESSING_FOR_APP_STORE",
        "PROCESSING_FOR_DISTRIBUTION",
        "READY_FOR_SALE",
        "READY_FOR_DISTRIBUTION",
        "PENDING_APPLE_RELEASE",
    }:
        print(f"iOS {VERSION} is already {state}. No release request was created.")
        return
    if state != RELEASE_STATE:
        die(f"iOS {VERSION} is {state or 'in an unknown state'}, not {RELEASE_STATE}. Nothing was released.")
    created = client.mutate(
        "POST",
        "/v1/appStoreVersionReleaseRequests",
        {
            "data": {
                "type": "appStoreVersionReleaseRequests",
                "relationships": {
                    "appStoreVersion": {"data": {"type": "appStoreVersions", "id": VERSION_ID}}
                }
            }
        },
    )
    request_id = (created.get("data") or {}).get("id") or "created"
    print(f"Released iOS {VERSION} ({VERSION_ID}). Release request {request_id}.")


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Submit ABC Island Lingo iOS 1.0.4, or report its status.")
    parser.add_argument("--mode", default=os.environ.get("SUBMIT_MODE", "status"))
    parser.add_argument("--confirm", default=os.environ.get("SUBMIT_CONFIRM", ""))
    parser.add_argument("--self-check", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    try:
        _main(argv)
    except AscError as exc:
        die(f"App Store Connect request failed. {exc}")


def _main(argv: list[str] | None = None) -> None:
    args = parse_args(argv if argv is not None else sys.argv[1:])
    if args.self_check:
        validate_local_files()
        return
    mode = (args.mode or "").strip().lower()
    confirm = args.confirm or ""
    if mode not in {"status", "submit", "release"}:
        die("mode must be status, submit, or release.")
    if APP_ID in FORBIDDEN_APP_IDS:
        die(f"Refusing to use app {APP_ID}.")
    if mode in {"submit", "release"} and not mutation_allowed(mode, confirm):
        phrase = CONFIRM_FOR_MODE[mode]
        print(
            f"::error::Refusing to {mode}. The confirmation box must be {phrase}. Nothing was changed.",
            file=sys.stderr,
        )
        run_status(make_client(False))
        raise Stop(1)
    if mode == "submit":
        print(f"Confirmation accepted. Updating ABC Island Lingo {VERSION} and submitting it for review.")
        run_submit(make_client(True))
        return
    if mode == "release":
        print(f"Confirmation accepted. Releasing ABC Island Lingo {VERSION} ({VERSION_ID}).")
        release_version(make_client(True))
        return
    print("Status only. Nothing will be changed.")
    run_status(make_client(False))


if __name__ == "__main__":
    main()
