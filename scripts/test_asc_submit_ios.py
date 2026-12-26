#!/usr/bin/env python3
"""Local checks for the iOS 1.0.5 App Store submit workflow. No network."""

from __future__ import annotations

import base64
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import asc_submit_ios as asc  # noqa: E402


ENGLISH = (
    "- New: choose Aruba Papiamento or Bonaire and Curaçao Papiamentu. "
    "You can change the spelling later in Profile.\n"
    "- The Christmas and New Year lesson is no longer in the app.\n"
    "- Small fixes and improvements."
)
DUTCH = (
    "- Nieuw: kies Arubaans Papiamento of Papiaments van Bonaire en Curaçao. "
    "Je kunt de spelling later wijzigen in Profiel.\n"
    "- De kerst- en nieuwjaarsles zit niet meer in de app.\n"
    "- Kleine verbeteringen en reparaties."
)
SPANISH = (
    "- Nuevo: elige papiamento de Aruba o papiamentu de Bonaire y Curazao. "
    "Puedes cambiar la ortografía después en Perfil.\n"
    "- La lección de Navidad y Año Nuevo ya no está en la app.\n"
    "- Pequeñas mejoras y correcciones."
)


def raw_to_der(raw: bytes) -> bytes:
    def integer(value: bytes) -> bytes:
        value = value.lstrip(b"\x00") or b"\x00"
        if value[0] & 0x80:
            value = b"\x00" + value
        return bytes([0x02, len(value)]) + value

    body = integer(raw[:32]) + integer(raw[32:])
    return bytes([0x30, len(body)]) + body


class SubmitRulesTest(unittest.TestCase):
    def test_release_notes_match_the_approved_text(self) -> None:
        notes = asc.load_release_notes()
        self.assertEqual(notes["en-US"], ENGLISH)
        self.assertEqual(notes["nl-NL"], DUTCH)
        self.assertEqual(notes["es-MX"], SPANISH)

    def test_screenshots_are_six_rgb_iphone_69_images_per_locale(self) -> None:
        shots = asc.load_screenshots()
        self.assertEqual(set(shots), {"en-US", "nl-NL", "es-MX"})
        for locale, rows in shots.items():
            self.assertEqual([row["name"] for row in rows], list(asc.EXPECTED_SCREENSHOTS), locale)
            for row in rows:
                self.assertEqual(len(row["data"]), Path(asc.SHOT_ROOT).joinpath("en" if locale == "en-US" else "nl" if locale == "nl-NL" else "es", row["name"]).stat().st_size)
                self.assertEqual(len(row["md5"]), 32)

    def test_confirmation_gate(self) -> None:
        self.assertTrue(asc.mutation_allowed("submit", "submit-1.0.5"))
        self.assertTrue(asc.mutation_allowed("submit", " submit-1.0.5 "))
        self.assertFalse(asc.mutation_allowed("status", "submit-1.0.5"))
        self.assertFalse(asc.mutation_allowed("submit", "submit-1.0.4"))
        self.assertFalse(asc.mutation_allowed("submit", "Submit-1.0.5"))
        self.assertFalse(asc.mutation_allowed("submit", ""))
        self.assertTrue(asc.mutation_allowed("release", "release-1.0.5"))
        self.assertTrue(asc.mutation_allowed("release", " release-1.0.5 "))
        self.assertFalse(asc.mutation_allowed("release", "submit-1.0.5"))
        self.assertFalse(asc.mutation_allowed("submit", "release-1.0.5"))
        self.assertFalse(asc.mutation_allowed("status", "release-1.0.5"))

    def test_only_editable_versions_are_reused(self) -> None:
        for state in ("PREPARE_FOR_SUBMISSION", "REJECTED", "METADATA_REJECTED", "DEVELOPER_REJECTED", "INVALID_BINARY"):
            self.assertTrue(asc.version_is_editable(state), state)
        for state in ("WAITING_FOR_REVIEW", "IN_REVIEW", "READY_FOR_SALE", "READY_FOR_DISTRIBUTION", ""):
            self.assertFalse(asc.version_is_editable(state), state)

    def test_copyright_template_comes_from_the_live_version(self) -> None:
        versions = [
            {"id": "new", "version": "1.0.5", "state": "PREPARE_FOR_SUBMISSION", "platform": "IOS", "release_type": None, "created": "2026-12-26"},
            {"id": "old", "version": "1.0.4", "state": "READY_FOR_SALE", "platform": "IOS", "release_type": "MANUAL", "created": "2026-12-07"},
            {"id": "draft", "version": "1.0.3", "state": "PREPARE_FOR_SUBMISSION", "platform": "IOS", "release_type": "AFTER_APPROVAL", "created": "2026-12-01"},
        ]
        chosen = asc.template_version(versions, "new")
        self.assertEqual(chosen["id"], "old")
        self.assertEqual(asc.VERSION, "1.0.5")
        self.assertEqual(asc.BUILD_NUMBER, "18")
        self.assertIn("1.0.5", str(asc.NOTES_ROOT))
        self.assertIn("1.0.4", str(asc.SHOT_ROOT))

    def test_empty_release_type_is_set_to_manual(self) -> None:
        patches: list[dict] = []

        def send(method, url, headers, body, timeout):
            del headers, timeout
            if method == "PATCH":
                patches.append(json.loads(body or b"{}"))
                return 200, {}, b'{"data":{"type":"appStoreVersions","id":"version-1-0-5"}}'
            payload = {
                "data": [
                    {
                        "type": "appStoreVersions",
                        "id": "version-1-0-5",
                        "attributes": {
                            "versionString": "1.0.5",
                            "appStoreState": "PREPARE_FOR_SUBMISSION",
                            "platform": "IOS",
                            "releaseType": "MANUAL" if patches else None,
                            "copyright": "set",
                        },
                    }
                ]
            }
            return 200, {}, json.dumps(payload).encode()

        client = asc.Client(lambda: "token", allow_mutation=True, send=send)
        client.scope.allow("version-1-0-5")
        target = {
            "id": "version-1-0-5",
            "version": "1.0.5",
            "state": "PREPARE_FOR_SUBMISSION",
            "platform": "IOS",
            "release_type": None,
            "copyright": "set",
            "created": "2026-12-26",
        }
        updated = asc.fill_empty_version_fields(client, target, [target])
        self.assertEqual(patches[0]["data"]["attributes"]["releaseType"], "MANUAL")
        self.assertEqual(updated["release_type"], "MANUAL")

    def test_automatic_release_is_refused(self) -> None:
        def send(method, url, headers, body, timeout):
            del url, headers, body, timeout
            return 500, {}, b'{"errors":[{"status":"500","detail":"must not change release type"}]}'

        client = asc.Client(lambda: "token", allow_mutation=True, send=send)
        target = {
            "id": "version-1-0-5",
            "version": "1.0.5",
            "state": "PREPARE_FOR_SUBMISSION",
            "platform": "IOS",
            "release_type": "AFTER_APPROVAL",
            "copyright": "set",
            "created": "2026-12-26",
        }
        with self.assertRaises(asc.Stop):
            asc.fill_empty_version_fields(client, target, [target])

    def test_screenshot_system_choice(self) -> None:
        self.assertEqual(asc.screenshot_systems(True, 4, True, 4), ["asset", "classic"])
        self.assertEqual(asc.screenshot_systems(True, 0, True, 3), ["classic"])
        self.assertEqual(asc.screenshot_systems(True, 2, False, 0), ["asset"])
        self.assertEqual(asc.screenshot_systems(False, 0, True, 0), ["classic"])
        self.assertEqual(asc.screenshot_systems(True, 0, True, 0), ["asset"])
        self.assertEqual(asc.screenshot_systems(False, 0, False, 0), [])

    def test_review_submission_must_contain_only_this_version(self) -> None:
        version = {"relationships": {"appStoreVersion": {"data": {"type": "appStoreVersions", "id": "ver"}}}}
        purchase = {"relationships": {"inAppPurchase": {"data": {"type": "inAppPurchases", "id": "iap"}}}}
        both = {
            "relationships": {
                "appStoreVersion": {"data": {"type": "appStoreVersions", "id": "ver"}},
                "inAppPurchase": {"data": {"type": "inAppPurchases", "id": "iap"}},
            }
        }
        self.assertTrue(asc.submission_is_only_this_version([version], "ver"))
        self.assertFalse(asc.submission_is_only_this_version([version, version], "ver"))
        self.assertFalse(asc.submission_is_only_this_version([purchase], "ver"))
        self.assertFalse(asc.submission_is_only_this_version([both], "ver"))
        self.assertEqual(asc.review_item_targets(purchase), [("inAppPurchase", "iap")])

    def test_group_resolver_picks_the_1320_slot(self) -> None:
        payload = {
            "data": [
                {
                    "attributes": {
                        "imageSpecs": [
                            {
                                "specId": "spec-69",
                                "dimensions": {"minWidth": 1320, "maxWidth": 1320, "minHeight": 2868, "maxHeight": 2868},
                                "compatiblePlacementTypes": ["APP_SCREENSHOT"],
                            },
                            {
                                "specId": "spec-65",
                                "dimensions": {"minWidth": 1284, "maxWidth": 1284, "minHeight": 2778, "maxHeight": 2778},
                            },
                        ],
                        "placementProfileGroups": [
                            {"id": "IPHONE_DYNAMIC_ISLAND_LARGE_PROFILE"},
                            {"id": "IPHONE_FACE_ID_LARGE_PROFILE"},
                            {"id": "IMESSAGE_IPHONE_DYNAMIC_ISLAND_LARGE_PROFILE"},
                            {"id": "IPAD_13_PROFILE"},
                        ],
                        "placementTypes": [
                            {
                                "id": "APP_SCREENSHOT",
                                "specMappings": [
                                    {"placementGroupId": "IPHONE_DYNAMIC_ISLAND_LARGE_PROFILE", "specIds": ["spec-69"]},
                                    {"placementGroupId": "IPHONE_FACE_ID_LARGE_PROFILE", "specIds": ["spec-65"]},
                                    {"placementGroupId": "IPAD_13_PROFILE", "specIds": ["spec-69"]},
                                ],
                            },
                            {
                                "id": "IMESSAGE_APP_SCREENSHOT",
                                "specMappings": {
                                    "IMESSAGE_IPHONE_DYNAMIC_ISLAND_LARGE_PROFILE": ["spec-69"],
                                },
                            },
                        ],
                    }
                }
            ]
        }
        group_id, reason = asc.resolve_iphone_69_group(payload)
        self.assertEqual(group_id, "IPHONE_DYNAMIC_ISLAND_LARGE_PROFILE")
        self.assertIn("1320x2868", reason)

    def test_group_resolver_refuses_an_ambiguous_catalog(self) -> None:
        payload = {
            "data": {
                "attributes": {
                    "imageSpecs": [
                        {"id": "wide", "width": 1320, "height": 2868, "compatiblePlacementTypes": ["APP_SCREENSHOT"]}
                    ],
                    "placementProfileGroups": [
                        {"id": "IPHONE_ONE"},
                        {"id": "IPHONE_TWO"},
                    ],
                    "placementTypes": [
                        {
                            "placementType": "APP_SCREENSHOT",
                            "mappings": [
                                {"group": "IPHONE_ONE", "specs": ["wide"]},
                                {"group": "IPHONE_TWO", "specs": ["wide"]},
                            ],
                        }
                    ],
                }
            }
        }
        group_id, reason = asc.resolve_iphone_69_group(payload)
        self.assertIsNone(group_id)
        self.assertIn("IPHONE_ONE", reason)
        self.assertIn("IPHONE_TWO", reason)

    def test_requests_cannot_name_another_app(self) -> None:
        for app_id in asc.FORBIDDEN_APP_IDS:
            with self.assertRaises(asc.Stop):
                asc.assert_public_url(f"https://api.appstoreconnect.apple.com/v1/apps/{app_id}", upload=False)
        with self.assertRaises(asc.Stop):
            asc.assert_public_url("https://example.com/upload", upload=True)
        asc.assert_public_url("https://store-030.blobstore.apple.com/assets/part", upload=True)

    def test_illegal_limit_is_retried_without_it(self) -> None:
        calls: list[str] = []

        def send(method, url, headers, body, timeout):
            del method, headers, body, timeout
            calls.append(url)
            if "limit=" in url:
                payload = json.dumps(
                    {
                        "errors": [
                            {
                                "status": "400",
                                "code": "PARAMETER_ERROR.ILLEGAL",
                                "detail": "The parameter 'limit' can not be used with this request",
                            }
                        ]
                    }
                ).encode()
                return 400, {}, payload
            return 200, {}, b'{"data":[]}'

        client = asc.Client(lambda: "token", allow_mutation=False, send=send)
        result = client.get(
            "/v1/appAssetLibraryRefData",
            {"limit": "5", "fields[appAssetLibraryRefData]": "imageSpecs"},
        )
        self.assertEqual(result, {"data": []})
        self.assertEqual(len(calls), 2)
        self.assertNotIn("limit=", calls[1])
        self.assertNotIn("fields", calls[1])
        self.assertTrue(calls[1].endswith("/v1/appAssetLibraryRefData"))

    def test_unusable_asset_library_uses_classic_screenshots(self) -> None:
        def send(method, url, headers, body, timeout):
            del method, headers, body, timeout
            if "appAssetLibraryRefData" in url:
                payload = json.dumps(
                    {
                        "errors": [
                            {
                                "status": "400",
                                "code": "PARAMETER_ERROR.ILLEGAL",
                                "detail": "The parameter 'limit' can not be used with this request",
                            }
                        ]
                    }
                ).encode()
                return 400, {}, payload
            return 200, {}, b'{"data":null}'

        client = asc.Client(lambda: "token", allow_mutation=False, send=send)
        group_id, reason = asc.load_group(client)
        self.assertIsNone(group_id)
        self.assertIn("unusable", reason)
        self.assertEqual(asc.screenshot_systems(False, 0, True, 3), ["classic"])
        self.assertEqual(asc.CLASSIC_DISPLAY, "APP_IPHONE_67")

    def test_existing_prepare_version_is_reused(self) -> None:
        calls: list[str] = []

        def send(method, url, headers, body, timeout):
            del headers, body, timeout
            calls.append(method)
            if method != "GET":
                return 500, {}, b'{"errors":[{"status":"500","detail":"must reuse 1.0.5"}]}'
            payload = {
                "data": [
                    {
                        "type": "appStoreVersions",
                        "id": "59a5f305-3f99-4215-a3a8-110cf4074806",
                        "attributes": {
                            "versionString": "1.0.5",
                            "appStoreState": "PREPARE_FOR_SUBMISSION",
                            "platform": "IOS",
                            "releaseType": "MANUAL",
                            "copyright": "set",
                            "createdDate": "2026-12-07T22:49:55Z",
                        },
                    }
                ]
            }
            return 200, {}, json.dumps(payload).encode()

        client = asc.Client(lambda: "token", allow_mutation=True, send=send)
        target, _versions, created = asc.ensure_version(client)
        self.assertFalse(created)
        self.assertEqual(target["id"], "59a5f305-3f99-4215-a3a8-110cf4074806")
        self.assertEqual(target["state"], "PREPARE_FOR_SUBMISSION")
        self.assertEqual(calls, ["GET"])

    def _release_client(self, state: str, version: str = "1.0.5", version_id: str = "version-1-0-5"):
        posts: list[tuple[str, bytes | None]] = []

        def send(method, url, headers, body, timeout):
            del headers, timeout
            if method == "POST":
                posts.append((url, body))
                return 201, {}, b'{"data":{"type":"appStoreVersionReleaseRequests","id":"rel-1"}}'
            if url.endswith(f"/v1/apps/{asc.APP_ID}"):
                payload = {
                    "data": {
                        "id": asc.APP_ID,
                        "type": "apps",
                        "attributes": {"bundleId": asc.BUNDLE_ID, "name": "ABC Island Lingo: Papiamento"},
                    }
                }
                return 200, {}, json.dumps(payload).encode()
            payload = {
                "data": [
                    {
                        "type": "appStoreVersions",
                        "id": version_id,
                        "attributes": {
                            "versionString": version,
                            "appStoreState": state,
                            "platform": "IOS",
                        },
                    }
                ]
            }
            return 200, {}, json.dumps(payload).encode()

        return asc.Client(lambda: "token", allow_mutation=True, send=send), posts

    def test_release_posts_only_the_approved_version(self) -> None:
        client, posts = self._release_client("PENDING_DEVELOPER_RELEASE")
        asc.release_version(client)
        self.assertEqual(len(posts), 1)
        url, body = posts[0]
        self.assertTrue(url.endswith("/v1/appStoreVersionReleaseRequests"))
        parsed = json.loads(body or b"{}")
        self.assertEqual(
            parsed["data"]["relationships"]["appStoreVersion"]["data"]["id"],
            "version-1-0-5",
        )
        self.assertEqual(set(parsed["data"]), {"type", "relationships"})

    def test_release_refuses_any_other_state_or_version(self) -> None:
        client, posts = self._release_client("PREPARE_FOR_SUBMISSION")
        with self.assertRaises(asc.Stop):
            asc.release_version(client)
        self.assertEqual(posts, [])
        client, posts = self._release_client("PENDING_DEVELOPER_RELEASE", version="1.0.4")
        with self.assertRaises(asc.Stop):
            asc.release_version(client)
        self.assertEqual(posts, [])

    def test_release_does_not_repeat_a_release_already_underway(self) -> None:
        client, posts = self._release_client("PROCESSING_FOR_APP_STORE")
        asc.release_version(client)
        self.assertEqual(posts, [])

    def test_status_mode_cannot_post(self) -> None:
        calls: list[str] = []

        def send(method, url, headers, body, timeout):
            del url, headers, body, timeout
            calls.append(method)
            return 200, {}, b"{}"

        client = asc.Client(lambda: "token", allow_mutation=False, send=send)
        with self.assertRaises(asc.Stop):
            client.mutate(
                "POST",
                "/v1/appStoreVersions",
                {"data": {"relationships": {"app": {"data": {"id": asc.APP_ID}}}}},
            )
        self.assertEqual(calls, [])

    def test_mutation_rejects_an_unscoped_id(self) -> None:
        def send(method, url, headers, body, timeout):
            del method, url, headers, body, timeout
            return 201, {}, b'{"data":{"id":"created"}}'

        client = asc.Client(lambda: "token", allow_mutation=True, send=send)
        with self.assertRaises(asc.Stop):
            client.mutate(
                "PATCH",
                "/v1/appStoreVersions/someone-else",
                {"data": {"id": "someone-else", "type": "appStoreVersions"}},
            )

    def test_signed_token_verifies(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            key = folder / "key.pem"
            public = folder / "public.pem"
            subprocess.check_call(
                ["openssl", "ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", str(key)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            subprocess.check_call(
                ["openssl", "ec", "-in", str(key), "-pubout", "-out", str(public)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            token, exp = asc.issue_token(
                "ABCD1234",
                "11111111-2222-3333-4444-555555555555",
                str(key),
            )
            header, payload, signature = token.split(".")
            self.assertGreater(exp, 0)
            raw = base64.urlsafe_b64decode(signature + "=" * (-len(signature) % 4))
            self.assertEqual(asc.der_to_raw_es256(raw_to_der(raw)), raw)
            signature_file = folder / "sig.der"
            data_file = folder / "data"
            signature_file.write_bytes(raw_to_der(raw))
            data_file.write_bytes(f"{header}.{payload}".encode())
            subprocess.check_call(
                [
                    "openssl",
                    "dgst",
                    "-sha256",
                    "-verify",
                    str(public),
                    "-signature",
                    str(signature_file),
                    str(data_file),
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )

    def test_workflow_is_manual_and_the_upload_workflow_is_unchanged(self) -> None:
        workflow = (ROOT / ".github/workflows/ios-appstore-submit.yml").read_text(encoding="utf-8")
        self.assertIn("workflow_dispatch:", workflow)
        self.assertNotIn("\n  push:", workflow)
        self.assertNotIn("pull_request:", workflow)
        self.assertIn("submit-1.0.5", workflow)
        self.assertIn("release-1.0.5", workflow)
        self.assertNotIn("submit-1.0.4", workflow)
        self.assertNotIn("release-1.0.4", workflow)
        self.assertIn("\n          - release", workflow)
        self.assertNotIn("6760415383", workflow)
        self.assertNotIn("6752577584", workflow)
        upload = (ROOT / ".github/workflows/ios-testflight.yml").read_text(encoding="utf-8")
        self.assertIn("Nothing in this file submits", upload)
        script = (ROOT / "scripts/asc_submit_ios.py").read_text(encoding="utf-8")
        for banned in (
            "inAppPurchases",
            "appPrices",
            "territoryAvailabilities",
            "subscriptionGroups",
            "appStoreVersionPhasedRelease",
        ):
            self.assertNotIn(banned, script)
        for forbidden in asc.FORBIDDEN_APP_IDS:
            self.assertIn(forbidden, script)
        self.assertIn(asc.APP_ID, script)
        self.assertIn(asc.BUNDLE_ID, script)


if __name__ == "__main__":
    unittest.main()
