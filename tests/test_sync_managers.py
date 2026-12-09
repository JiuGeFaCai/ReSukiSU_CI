"""Exercise the real bundle workflow against local gh and curl fixtures."""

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
FORGEJO = "https://git.zako.shirkneko.top:20004"
CODEBERG = "https://codeberg.org/zako_nya/SukiSU-CI"

BAKA_RUNS = f"{BAKA_REPO}/actions/workflows/build-manager.yml/runs?branch=main&per_page=50"
KOWSU_RUNS = f"{KOWSU_REPO}/actions/workflows/189547700/runs?branch=master&per_page=10"
SUKISU_RUNS = (f"{FORGEJO}/api/v1/repos/shirkneko/SukiSU/actions/runs"
               "?workflow_id=ci.yml&ref=refs%2Fheads%2Fmain&limit=10&page=1")
BAKA_ARTIFACTS = f"{BAKA_REPO}/actions/runs/41/artifacts?per_page=100"
KOWSU_ARTIFACTS = f"{KOWSU_REPO}/actions/runs/42/artifacts?per_page=100"
BAKA_ZIP = f"{BAKA_REPO}/actions/artifacts/98/zip"
KOWSU_ZIP = f"{KOWSU_REPO}/actions/artifacts/99/zip"
SUKISU_ZIP = f"{CODEBERG}/releases/download/run-825/Manager.zip"

BAKA_ARM = "BakaSU_v4.2.0-rc3_35304-arm64-v8a-release.apk"
BAKA_UNIVERSAL = "BakaSU_v4.2.0-rc3_35304-universal-release.apk"
KOWSU_APK = "KowSU_v3.3.0_32732-release.apk"
SUKISU_APK = "SukiSU_Nova_v3.0.0-r1_35134-release.apk"
APKS = [BAKA_ARM, KOWSU_APK, SUKISU_APK]
APK_IDS = {BAKA_ARM: 100, BAKA_UNIVERSAL: 101, KOWSU_APK: 102, SUKISU_APK: 103}
APK_CONTENT = "test APK"
TAG = "Managers_41_42_825"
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
    }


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
        SUKISU_ZIP: [{"zip": {f"apk output/{SUKISU_APK}": APK_CONTENT}}],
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

    def test_all_three_managers_are_verified_in_one_latest_release(self):
        routes = sync_routes() | upstream_apks() | new_release_routes()
        result, calls, summary = self.run_sync(routes)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        upload = next(call for call in calls if call[:2] == ["release", "upload"])
        self.assertEqual(upload[2], TAG)
        self.assertCountEqual([Path(path).name for path in upload[3:upload.index("--repo")]], APKS)
        create, verify, publish = calls[-4], calls[-2], calls[-1]
        self.assertIn("draft=true", create)
        self.assertEqual(verify, ["api", RELEASE_ID])
        self.assertIn("make_latest=true", publish)
        self.assertIn("draft=false", publish)
        self.assertIn(f"已发布 · [{TAG}]", summary)

    def test_one_update_reuses_apks_from_older_releases(self):
        legacy = [
            release_record("KowSU_42", names=[KOWSU_APK]),
            release_record("SukiSU_Forgejo_825", names=[SUKISU_APK]),
        ]
        upstream = upstream_apks()
        routes = sync_routes(*legacy) | new_release_routes() | {
            BAKA_ARTIFACTS: upstream[BAKA_ARTIFACTS], BAKA_ZIP: upstream[BAKA_ZIP],
            SUKISU_RUNS: runs(forgejo_run(826), forgejo_run()),
            SUKISU_ZIP.replace("run-825", "run-826"): [{"status": 404}],
            f"{RELEASES}/assets/102": [{"stdout": APK_CONTENT}],
            f"{RELEASES}/assets/103": [{"stdout": APK_CONTENT}],
        }
        result, _, summary = self.run_sync(routes)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("no available Manager archive", result.stdout)
        self.assertIn("reusing published build 825", result.stdout)
        self.assertIn("KowSU_42", summary)
        self.assertIn("SukiSU_Forgejo_825", summary)

    def test_unchanged_bundle_does_not_download_or_publish(self):
        routes = sync_routes(release_record(names=[*APKS, BAKA_UNIVERSAL]))
        routes[SUKISU_RUNS] = runs(forgejo_run(824))
        result, calls, summary = self.run_sync(routes)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(len(calls), 4)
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
        self.assertEqual(Path(upload[3]).name, SUKISU_APK)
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
            forgejo_run(workflow_id="other.yml"), forgejo_run(prettyref="dev"),
        )
        del routes[SUKISU_ZIP]
        result, calls, _ = self.run_sync(routes)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("No available manager APK for SukiSU Nova", result.stderr)
        self.assertFalse(any("POST" in call for call in calls))

    def test_forgejo_server_error_reuses_sukisu_in_a_new_bundle(self):
        upstream = upstream_apks()
        routes = sync_routes(release_record("Managers_41_40_825")) | new_release_routes() | {
            KOWSU_ARTIFACTS: upstream[KOWSU_ARTIFACTS],
            KOWSU_ZIP: upstream[KOWSU_ZIP],
            SUKISU_RUNS: [{"status": 500, "stdout": "Internal server error"}],
            f"{RELEASES}/assets/100": [{"stdout": APK_CONTENT}],
            f"{RELEASES}/assets/103": [{"stdout": APK_CONTENT}],
        }
        result, calls, summary = self.run_sync(routes)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Forgejo run lookup returned HTTP 500.", result.stdout)
        self.assertIn("SukiSU Nova: reusing published build 825.", result.stdout)
        self.assertIn("KowSU: using upstream build 42.", result.stdout)
        upload = next(call for call in calls if call[:2] == ["release", "upload"])
        self.assertCountEqual([Path(path).name for path in upload[3:upload.index("--repo")]], APKS)
        self.assertIn(f"已发布 · [{TAG}]", summary)

    def test_forgejo_server_error_without_a_published_sukisu_build_fails(self):
        routes = sync_routes(release_record(names=APKS[:-1]))
        routes[SUKISU_RUNS] = [{"status": 500}]
        result, calls, _ = self.run_sync(routes)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Forgejo run lookup returned HTTP 500.", result.stderr)
        self.assertFalse(any("POST" in call for call in calls))

    def test_forgejo_client_error_is_reported_even_with_a_published_build(self):
        routes = sync_routes(release_record())
        routes[SUKISU_RUNS] = [{"status": 404}]
        result, calls, _ = self.run_sync(routes)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Forgejo run lookup failed (HTTP 404).", result.stderr)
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
