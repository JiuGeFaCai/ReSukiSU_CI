"""Exercise the real bundle workflow against local gh and curl fixtures."""

from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
REPO = "example/CI"
RELEASES = f"repos/{REPO}/releases"
FIRST_PAGE = f"{RELEASES}?per_page=100&page=1"
RELEASE_ID = f"{RELEASES}/777"
BAKA_REPO = "repos/Baka-SU/BakaSU"
KOWSU_REPO = "repos/KOWX712/KernelSU"
FINASU_REPO = "repos/LyraVoid/FinaSU"
KSU_REPO = "repos/tiann/KernelSU"
NEXT_REPO = "repos/KernelSU-Next/KernelSU-Next"
FORGEJO = "https://git.nya.shirkneko.top:20003"
CODEBERG = "https://codeberg.org/zako_nya/SukiSU-CI"

BAKA_RUNS = f"{BAKA_REPO}/actions/workflows/build-manager.yml/runs?branch=main&per_page=50"
KOWSU_RUNS = f"{KOWSU_REPO}/actions/workflows/189547700/runs?branch=master&per_page=10"
FINASU_RUNS = f"{FINASU_REPO}/actions/workflows/build-manager.yml/runs?branch=master&per_page=10"
KSU_RUNS = f"{KSU_REPO}/actions/workflows/build-manager.yml/runs?branch=main&per_page=10"
NEXT_RUNS = f"{NEXT_REPO}/actions/workflows/build-manager-ci.yml/runs?branch=dev&per_page=10"
SUKISU_RUNS = (f"{FORGEJO}/api/v1/repos/shirkneko/SukiSU/actions/runs"
               "?workflow_id=ci.yml&ref=refs%2Fheads%2Fmain&limit=10&page=1")
CODEBERG_RELEASES = "https://codeberg.org/api/v1/repos/zako_nya/SukiSU-CI/releases?limit=10&page=1"
BAKA_ARTIFACTS = f"{BAKA_REPO}/actions/runs/41/artifacts?per_page=100"
KOWSU_ARTIFACTS = f"{KOWSU_REPO}/actions/runs/42/artifacts?per_page=100"
BAKA_ZIP = f"{BAKA_REPO}/actions/artifacts/98/zip"
KOWSU_ZIP = f"{KOWSU_REPO}/actions/artifacts/99/zip"
SUKISU_ACTIONS = f"{FORGEJO}/api/v1/repos/shirkneko/SukiSU/actions"
SUKISU_ARTIFACTS = f"{SUKISU_ACTIONS}/runs/825/artifacts"
SUKISU_ZIP = f"{SUKISU_ACTIONS}/artifacts/5435/zip"
CODEBERG_ZIP = f"{CODEBERG}/releases/download/run-825/Manager.zip"

BAKA_ARM = "BakaSU_v4.2.0-rc3_35304-arm64-v8a-release.apk"
BAKA_UNIVERSAL = "BakaSU_v4.2.0-rc3_35304-universal-release.apk"
KOWSU_APK = "KowSU_v3.3.0_32732-release.apk"
SUKISU_APK = "SukiSU_Nova_v3.0.0-r1_35134-release.apk"
FINASU_APK = "FinaSU_v2.0.6_33435-release.apk"
KSU_APK = "KernelSU_v3.3.2-7-g6f02d301_32774-release.apk"
NEXT_APK = "KernelSU_Next_v3.4.2-411-g27f6c02a_33766-release.apk"
NEXT_SPOOFED = NEXT_APK.replace("_33766", "-spoofed_33766")
OLD_APKS = [BAKA_ARM, KOWSU_APK, SUKISU_APK]
APKS = [*OLD_APKS, FINASU_APK, KSU_APK, NEXT_APK]
APK_IDS = {name: index for index, name in enumerate([BAKA_ARM, BAKA_UNIVERSAL, *APKS[1:]], 100)}
APK_CONTENT = "test APK"
OLD_TAG = "Managers_41_42_825"
TAG = f"{OLD_TAG}_43_44_45"
UPLOAD = f"release upload {TAG}"


def run_record(run_id, **fields):
    return {
        "id": run_id, "html_url": f"https://example.test/runs/{run_id}",
        "event": "push", "status": "completed", "conclusion": "success", **fields,
    }


def forgejo_run(run_id=825, **fields):
    return run_record(run_id, **{
        "status": "success", "workflow_id": "ci.yml", "prettyref": "main", **fields,
    })


def forgejo_artifact(**fields):
    return {
        "id": 5435, "run_id": 825, "name": "sukisu-manager", "expired": False,
        "size_in_bytes": 1234, **fields,
    }


def codeberg_release(run_id, **fields):
    return {
        "tag_name": f"run-{run_id}", "target_commitish": "main",
        "draft": False, "prerelease": True,
        "assets": [{"name": "Manager.zip", "size": 123}], **fields,
    }


def release_record(tag=TAG, *, draft=False, names=APKS):
    return {
        "id": 777, "tag_name": tag, "draft": draft,
        "html_url": f"https://github.com/{REPO}/releases/tag/{tag}",
        "assets": [
            {"id": APK_IDS[name], "name": name,
             "size": len(APK_CONTENT), "state": "uploaded"}
            for name in names
        ],
    }


def runs(*records):
    return [{"json": {"workflow_runs": records}}]


def sync_routes(*published):
    return {
        FIRST_PAGE: [{"json": list(published)}],
        BAKA_RUNS: runs(run_record(41)),
        KOWSU_RUNS: runs(run_record(42)),
        SUKISU_RUNS: runs(forgejo_run()),
        FINASU_RUNS: runs(run_record(43)),
        KSU_RUNS: runs(run_record(44)),
        NEXT_RUNS: runs(run_record(45)),
    }


def new_manager_apks():
    routes = {}
    for repo, run_id, apk in (
        (FINASU_REPO, 43, FINASU_APK), (KSU_REPO, 44, KSU_APK), (NEXT_REPO, 45, NEXT_APK),
    ):
        routes[f"{repo}/actions/runs/{run_id}/artifacts?per_page=100"] = [{"json": {"artifacts": [
            {"id": 1, "name": "manager-gradle", "expired": False},
            {"id": 2, "name": "manager-spoofed", "expired": False},
            {"id": 3, "name": "manager", "expired": True},
            {"id": 4, "name": "manager", "expired": False},
        ]}}]
        routes[f"{repo}/actions/artifacts/4/zip"] = [{"zip": {apk: APK_CONTENT}}]
    return routes


def published_apks(names):
    return {f"{RELEASES}/assets/{APK_IDS[name]}": [{"stdout": APK_CONTENT}] for name in names}


def upstream_apks():
    return {
        BAKA_ARTIFACTS: [{"pages": [
            {"artifacts": [{"id": 97, "name": "Manager-debug", "expired": False}]},
            {"artifacts": [{"id": 98, "name": "Manager-release", "expired": False}]},
        ]}],
        BAKA_ZIP: [{"zip": {
            f"apk output/{BAKA_ARM}": APK_CONTENT, BAKA_UNIVERSAL: APK_CONTENT,
            "Spoofed-Manager.apk": APK_CONTENT, "lkm.ko": "kernel module",
        }}],
        KOWSU_ARTIFACTS: [{"json": {"artifacts": [
            {"id": 99, "name": "manager", "expired": False},
        ]}}],
        KOWSU_ZIP: [{"zip": {KOWSU_APK: APK_CONTENT}}],
        SUKISU_ARTIFACTS: [{"json": [
            forgejo_artifact(id=5434, name="Manager-gradle"),
            forgejo_artifact(id=5433, expired=True),
            forgejo_artifact(id=5432, size_in_bytes=0),
            forgejo_artifact(id=5431, run_id=824),
            forgejo_artifact(),
        ]}],
        SUKISU_ZIP: [{"zip": {f"apk output/{SUKISU_APK}": APK_CONTENT}}],
        **new_manager_apks(),
    }


def new_release_routes():
    return {
        RELEASES: [{"json": release_record(draft=True, names=[])}],
        UPLOAD: [{}],
        RELEASE_ID: [{"json": release_record(draft=True)}, {"json": release_record()}],
    }


class SyncManagersTest(unittest.TestCase):
    def run_sync(self, routes):
        with tempfile.TemporaryDirectory(prefix="managers-test-") as directory:
            root = Path(directory)
            (root / "bin").mkdir()
            (root / "scratch").mkdir()
            for command in ("gh", "curl"):
                cli = root / "bin" / command
                shutil.copyfile(ROOT / "tests/fixtures/sync_cli.py", cli)
                cli.chmod(0o755)
            state_file = root / "state.json"
            state_file.write_text(json.dumps({"routes": routes, "calls": []}))
            summary = root / "summary.md"
            env = {
                "PATH": str(root / "bin") + os.pathsep + os.defpath,
                "TMPDIR": str(root / "scratch"),
                "MANAGER_SYNC_TEST_STATE": str(state_file),
                "GITHUB_STEP_SUMMARY": str(summary),
                "GITHUB_REPOSITORY": REPO,
            }
            result = subprocess.run(
                [os.environ.get("PYTHON", "python3"), str(ROOT / ".github/scripts/sync-managers.py")],
                cwd=root, env=env, text=True, capture_output=True, timeout=15,
            )
            self.assertNotIn("Unexpected sync request", result.stderr, result.stderr)
            self.assertEqual(list((root / "scratch").iterdir()), [])
            calls = json.loads(state_file.read_text())["calls"]
            return result, calls, summary.read_text() if summary.exists() else ""

    def test_all_six_managers_are_verified_in_one_latest_release(self):
        routes = sync_routes() | upstream_apks() | new_release_routes()
        routes[FINASU_RUNS] = runs(run_record(47, event="pull_request"), run_record(43))
        routes[NEXT_RUNS] = runs(run_record(46, event="pull_request_target"), run_record(45))
        routes[f"{KSU_REPO}/actions/artifacts/4/zip"][0]["zip"][NEXT_APK] = APK_CONTENT
        routes[f"{NEXT_REPO}/actions/artifacts/4/zip"][0]["zip"][NEXT_SPOOFED] = APK_CONTENT
        beijing = timezone(timedelta(hours=8))
        start = datetime.now(beijing)
        result, calls, summary = self.run_sync(routes)
        end = datetime.now(beijing)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        upload = next(call for call in calls if call[:2] == ["release", "upload"])
        self.assertEqual(upload[2], TAG)
        self.assertCountEqual([Path(path).name for path in upload[3:upload.index("--repo")]], APKS)
        create, verify, publish = calls[-4], calls[-2], calls[-1]
        title = next(arg for arg in create if arg.startswith("name="))
        self.assertIn(title, {
            f"name=管理器 APK 合集 · {moment:%Y-%m-%d %H:%M} 北京时间"
            for moment in (start, end)
        })
        self.assertIn("draft=true", create)
        self.assertEqual(verify, ["api", RELEASE_ID])
        self.assertIn("make_latest=true", publish)
        self.assertIn("draft=false", publish)
        self.assertIn(f"已发布 · [{TAG}]", summary)
        self.assertNotIn(NEXT_SPOOFED, summary)
        for name, run_id in (("FinaSU", 43), ("KernelSU CI", 44), ("KernelSU Next", 45)):
            self.assertIn(f"**{name}** · [构建 {run_id}](https://example.test/runs/{run_id})", summary)

    def test_three_manager_bundle_supplies_only_the_original_apks(self):
        routes = sync_routes(release_record(OLD_TAG, names=OLD_APKS))
        routes.update(published_apks(OLD_APKS) | new_manager_apks() | new_release_routes())
        result, calls, summary = self.run_sync(routes)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(f"已发布 · [{TAG}]", summary)
        self.assertIn("reusing published build 825", result.stdout)
        self.assertIn(UPLOAD, [" ".join(call[:3]) for call in calls])

    def test_next_update_reuses_the_other_five_apks(self):
        routes = sync_routes(release_record(f"{OLD_TAG}_43_44_40", names=APKS[:-1]))
        routes.update(published_apks(APKS[:-1]) | new_release_routes())
        routes.update({k: v for k, v in new_manager_apks().items() if k.startswith(NEXT_REPO)})
        result, _, summary = self.run_sync(routes)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("KernelSU CI: reusing published build 44", result.stdout)
        self.assertIn("KernelSU Next: using upstream build 45", result.stdout)
        self.assertIn(f"已发布 · [{TAG}]", summary)

    def test_spoofed_next_cannot_replace_the_regular_manager(self):
        routes = sync_routes() | upstream_apks()
        routes[f"{NEXT_REPO}/actions/artifacts/4/zip"] = [{"zip": {NEXT_SPOOFED: APK_CONTENT}}]
        result, calls, _ = self.run_sync(routes)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Unexpected APK count for KernelSU Next", result.stderr)
        self.assertFalse(any("POST" in call for call in calls))

    def test_one_update_reuses_apks_from_older_releases(self):
        legacy = [
            release_record("KowSU_42", names=[KOWSU_APK]),
            release_record("SukiSU_Forgejo_825", names=[SUKISU_APK]),
        ]
        upstream = upstream_apks()
        routes = sync_routes(*legacy) | new_release_routes() | new_manager_apks() | {
            BAKA_ARTIFACTS: upstream[BAKA_ARTIFACTS], BAKA_ZIP: upstream[BAKA_ZIP],
            SUKISU_RUNS: runs(forgejo_run(826), forgejo_run()),
            f"{SUKISU_ACTIONS}/runs/826/artifacts": [{"json": [forgejo_artifact(run_id=826)]}],
            SUKISU_ZIP: [{"status": 404}],
            f"{RELEASES}/assets/102": [{"stdout": APK_CONTENT}],
            f"{RELEASES}/assets/103": [{"stdout": APK_CONTENT}],
        }
        result, _, summary = self.run_sync(routes)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("no available manager archive", result.stdout)
        self.assertIn("reusing published build 825", result.stdout)
        self.assertIn("KowSU_42", summary)
        self.assertIn("SukiSU_Forgejo_825", summary)

    def test_unchanged_bundle_does_not_download_or_publish(self):
        routes = sync_routes(release_record(names=[*APKS, BAKA_UNIVERSAL]))
        routes[SUKISU_RUNS] = runs(forgejo_run(824))
        result, calls, summary = self.run_sync(routes)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(len(calls), 1 + len(APKS))
        self.assertIn("已同步", summary)
        self.assertNotIn(BAKA_UNIVERSAL, summary)

    def test_draft_is_resumed_by_uploading_only_the_missing_apk(self):
        routes = sync_routes(release_record(draft=True, names=APKS[:-1])) | upstream_apks()
        routes[UPLOAD] = [{}]
        routes[RELEASE_ID] = [{"json": release_record(draft=True)}, {"json": release_record()}]
        result, calls, summary = self.run_sync(routes)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        upload = next(call for call in calls if call[:2] == ["release", "upload"])
        self.assertEqual(upload.index("--repo"), 4)
        self.assertEqual(Path(upload[3]).name, NEXT_APK)
        self.assertIn("已补全", summary)

    def test_an_incomplete_upload_cannot_be_published(self):
        routes = sync_routes() | upstream_apks() | new_release_routes()
        uploaded = release_record(draft=True)
        uploaded["assets"][-1]["size"] = 1
        routes[RELEASE_ID] = [{"json": uploaded}]
        result, calls, _ = self.run_sync(routes)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("missing one or more expected APKs", result.stderr)
        self.assertFalse(any("PATCH" in call for call in calls))

    def test_missing_manager_prevents_creating_a_release(self):
        routes = sync_routes() | upstream_apks()
        routes[SUKISU_RUNS] = runs(
            forgejo_run(status="running"), forgejo_run(event="pull_request"),
            forgejo_run(status="failure"), forgejo_run(event="pull_request_target"),
            forgejo_run(workflow_id="other.yml"), forgejo_run(prettyref="dev"),
        )
        del routes[SUKISU_ZIP]
        result, calls, _ = self.run_sync(routes)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("No available manager APK for SukiSU Nova", result.stderr)
        self.assertFalse(any("POST" in call for call in calls))

    def test_forgejo_uses_run_id_and_artifact_id_for_the_universal_manager(self):
        routes = sync_routes(release_record("Managers_41_42_820_43_44_45"))
        routes.update(published_apks([name for name in APKS if name != SUKISU_APK]))
        routes.update(new_release_routes())
        run_url = f"{FORGEJO}/shirkneko/SukiSU/actions/runs/647"
        routes[SUKISU_RUNS] = runs(forgejo_run(index_in_repo=647, html_url=run_url))
        routes[SUKISU_ARTIFACTS] = upstream_apks()[SUKISU_ARTIFACTS]
        routes[SUKISU_ZIP] = [{"zip": {
            SUKISU_APK: APK_CONTENT,
            SUKISU_APK.replace("-release.apk", "-arm64-v8a-release.apk"): APK_CONTENT,
            SUKISU_APK.replace("-release.apk", "-x86_64-release.apk"): APK_CONTENT,
        }}]
        result, calls, summary = self.run_sync(routes)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(f"[构建 825]({run_url})", summary)
        self.assertIn(f"已发布 · [{TAG}]", summary)
        download = next(call for call in calls if call[-1] == SUKISU_ZIP)
        self.assertIn("--retry-all-errors", download)
        self.assertNotIn("codeberg.org", str(calls))

    def test_missing_or_expired_artifact_tries_an_older_usable_run(self):
        routes = sync_routes() | upstream_apks() | new_release_routes()
        routes[SUKISU_RUNS] = runs(forgejo_run(), forgejo_run(826), forgejo_run(827))
        routes[f"{SUKISU_ACTIONS}/runs/827/artifacts"] = [{"json": []}]
        routes[f"{SUKISU_ACTIONS}/runs/826/artifacts"] = [{"json": [
            forgejo_artifact(run_id=826, expired=True),
        ]}]
        result, _, summary = self.run_sync(routes)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("run 827 has no available", result.stdout)
        self.assertIn("run 826 has no available", result.stdout)
        self.assertIn(f"已发布 · [{TAG}]", summary)

    def test_forgejo_artifact_lookup_outage_checks_codeberg(self):
        routes = sync_routes() | upstream_apks() | new_release_routes()
        routes[SUKISU_ARTIFACTS] = [{"status": 504}]
        routes[CODEBERG_RELEASES] = [{"json": [codeberg_release(825)]}]
        routes[CODEBERG_ZIP] = routes.pop(SUKISU_ZIP)
        result, _, summary = self.run_sync(routes)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Forgejo artifact lookup returned HTTP 504", result.stdout)
        self.assertIn(f"[构建 825]({CODEBERG}/releases/tag/run-825)", summary)

    def test_archive_timeout_and_unavailable_mirror_keep_the_published_id(self):
        routes = sync_routes(release_record())
        routes[SUKISU_RUNS] = runs(forgejo_run(826))
        routes[f"{SUKISU_ACTIONS}/runs/826/artifacts"] = [{"json": [forgejo_artifact(run_id=826)]}]
        routes[SUKISU_ZIP] = [{"exit": 28}]
        routes[CODEBERG_RELEASES] = [{"status": 503}]
        result, calls, summary = self.run_sync(routes)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("curl exit 28", result.stdout)
        self.assertIn("reusing published build 825", result.stdout)
        self.assertIn(f"已同步 · [{TAG}]", summary)
        self.assertFalse(any("POST" in call for call in calls))

    def test_forgejo_404_uses_newest_codeberg_manager_by_run_number(self):
        routes = sync_routes(release_record("Managers_41_42_820_43_44_45"))
        routes.update(published_apks([name for name in APKS if name != SUKISU_APK]))
        routes.update(new_release_routes())
        routes[SUKISU_RUNS] = [{"status": 404}]
        routes[CODEBERG_RELEASES] = [{"json": [
            codeberg_release(99), codeberg_release(824), codeberg_release(825),
            codeberg_release(826, assets=[{"name": "Manager-gradle.zip", "size": 123}]),
            codeberg_release(827, assets=[{"name": "Manager.zip", "size": 0}]),
            codeberg_release(828, draft=True), codeberg_release(829, target_commitish="dev"),
            codeberg_release(830, tag_name="run-830-extra"),
        ]}]
        routes[CODEBERG_ZIP] = upstream_apks()[SUKISU_ZIP]
        result, _, summary = self.run_sync(routes)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("HTTP 404", result.stdout)
        self.assertIn("SukiSU Nova: using upstream build 825.", result.stdout)
        self.assertIn(f"[构建 825]({CODEBERG}/releases/tag/run-825)", summary)
        self.assertIn(f"已发布 · [{TAG}]", summary)

    def test_codeberg_fallback_does_not_downgrade_or_republish(self):
        routes = sync_routes(release_record())
        routes[SUKISU_RUNS] = [{"exit": 7}]
        routes[CODEBERG_RELEASES] = [{"json": [codeberg_release(824)]}]
        result, calls, summary = self.run_sync(routes)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("curl exit 7", result.stdout)
        self.assertIn(CODEBERG_RELEASES, [call[-1] for call in calls])
        self.assertIn("SukiSU Nova: reusing published build 825.", result.stdout)
        self.assertIn("已同步", summary)

    def test_both_lookups_unavailable_reuses_sukisu_in_a_new_bundle(self):
        upstream = upstream_apks()
        routes = sync_routes(release_record("Managers_41_40_825", names=OLD_APKS))
        routes.update(new_release_routes() | new_manager_apks() | {
            KOWSU_ARTIFACTS: upstream[KOWSU_ARTIFACTS],
            KOWSU_ZIP: upstream[KOWSU_ZIP],
            SUKISU_RUNS: [{"status": 500, "stdout": "Internal server error"}],
            CODEBERG_RELEASES: [{"status": 503}],
            f"{RELEASES}/assets/100": [{"stdout": APK_CONTENT}],
            f"{RELEASES}/assets/103": [{"stdout": APK_CONTENT}],
        })
        result, calls, summary = self.run_sync(routes)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Forgejo run lookup returned HTTP 500.", result.stdout)
        self.assertIn("Codeberg run lookup returned HTTP 503.", result.stdout)
        self.assertIn("SukiSU Nova: reusing published build 825.", result.stdout)
        self.assertIn("KowSU: using upstream build 42.", result.stdout)
        upload = next(call for call in calls if call[:2] == ["release", "upload"])
        self.assertCountEqual([Path(path).name for path in upload[3:upload.index("--repo")]], APKS)
        self.assertIn(f"已发布 · [{TAG}]", summary)

    def test_both_lookups_unavailable_without_a_published_sukisu_build_fails(self):
        routes = sync_routes(release_record(names=[apk for apk in APKS if apk != SUKISU_APK]))
        routes[SUKISU_RUNS] = [{"status": 404}]
        routes[CODEBERG_RELEASES] = [{"status": 503}]
        result, calls, _ = self.run_sync(routes)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Codeberg run lookup returned HTTP 503.", result.stderr)
        self.assertFalse(any("POST" in call for call in calls))

    def test_forgejo_forbidden_is_reported_even_with_a_published_build(self):
        routes = sync_routes(release_record())
        routes[SUKISU_RUNS] = [{"status": 403}]
        result, calls, _ = self.run_sync(routes)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Forgejo run lookup failed (HTTP 403).", result.stderr)
        self.assertFalse(any("POST" in call for call in calls))

    def test_incomplete_forgejo_zip_cannot_be_published(self):
        routes = sync_routes() | upstream_apks()
        routes[SUKISU_ZIP] = [{"stdout": "partial zip"}]
        result, calls, _ = self.run_sync(routes)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not a zip file", result.stderr)
        self.assertFalse(any("POST" in call for call in calls))

    def test_unexpected_apk_name_prevents_creating_a_release(self):
        routes = sync_routes() | upstream_apks()
        routes[SUKISU_ZIP] = [{"zip": {SUKISU_APK.replace(".apk", "-spoofed.apk"): APK_CONTENT}}]
        result, calls, _ = self.run_sync(routes)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Unexpected APK count for SukiSU Nova", result.stderr)
        self.assertFalse(any("POST" in call for call in calls))

    def test_api_errors_are_visible(self):
        routes = sync_routes() | upstream_apks()
        routes[SUKISU_ZIP] = [{"status": 429}]
        result, calls, _ = self.run_sync(routes)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("HTTP 429", result.stderr)
        self.assertFalse(any("POST" in call for call in calls))


if __name__ == "__main__":
    unittest.main()
