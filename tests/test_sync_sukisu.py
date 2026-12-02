"""Exercise SukiSU's Forgejo and Codeberg sync through the real script."""

import copy
import unittest

import test_sync_kowsu as kowsu


FORGEJO = "https://git.zako.shirkneko.top:20004"
CODEBERG = "https://codeberg.org/zako_nya/SukiSU-CI"
RUNS = (FORGEJO + "/api/v1/repos/shirkneko/SukiSU/actions/runs"
        "?workflow_id=ci.yml&ref=refs%2Fheads%2Fmain&limit=10&page=1")
TAG = "SukiSU_Forgejo_825"
RELEASE = f"repos/example/CI/releases/tags/{TAG}"
ZIP = CODEBERG + "/releases/download/run-825/Manager.zip"
APK = "SukiSU_Nova_v3.0.0-r1_35134-release.apk"


def run_record(run_id=825, index=582, **fields):
    return {
        "id": run_id,
        "index_in_repo": index,
        "html_url": f"{FORGEJO}/shirkneko/SukiSU/actions/runs/{index}",
        "commit_sha": "abc123",
        "title": "manager update",
        "workflow_id": "ci.yml",
        "prettyref": "main",
        "event": "push",
        "status": "success",
        **fields,
    }


def release_record(*, draft=False, assets=None):
    return {
        "tag_name": TAG,
        "draft": draft,
        "assets": assets if assets is not None else [
            {"name": APK, "state": "uploaded", "size": len(kowsu.APK_CONTENT)}
        ],
    }


def publish_routes():
    return {
        RUNS: [{"json": {"workflow_runs": [run_record()]}}],
        RELEASE: [copy.deepcopy(kowsu.NOT_FOUND), {"json": release_record()}],
        "graphql": [{"json": {"data": {"repository": {"release": None}}}}],
        ZIP: [{"zip": {APK: kowsu.APK_CONTENT}}],
        f"release create {TAG}": [{}],
    }


class SyncSukiSUTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        kowsu.SyncKowSUTest.setUpClass()

    def run_sync(self, routes):
        return kowsu.SyncKowSUTest.run_sync(
            self, routes, script=".github/scripts/sync-sukisu.sh",
            env_overrides={
                "FORGEJO_URL": FORGEJO,
                "CODEBERG_ARTIFACT_URL": CODEBERG,
                "TARGET_REPO": "shirkneko/SukiSU",
                "TARGET_BRANCH": "main",
                "TARGET_WORKFLOW_ID": "ci.yml",
            },
        )

    def test_full_manager_is_published_with_separate_tag_and_verified(self):
        result, calls, summary = self.run_sync(publish_routes())
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        create = next(call for call in calls if call[:2] == ["release", "create"])
        self.assertEqual(create[2], TAG)
        self.assertEqual(create[create.index("--repo") + 1], "example/CI")
        self.assertEqual(create[create.index("--title") + 1], "SukiSU Nova v3.0.0-r1_35134")
        self.assertIn("--latest=false", create)
        self.assertEqual(calls[-1], ["api", "--include", RELEASE])
        self.assertIn("SukiSU Nova sync: success", summary)
        self.assertIn("| 1 | 1 | 0 | 0 | 0 |", summary)

    def test_nested_apk_is_supported(self):
        routes = publish_routes()
        routes[ZIP] = [{"zip": {"apk output/release/" + APK: kowsu.APK_CONTENT}}]
        result, _, summary = self.run_sync(routes)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("| 1 | 1 | 0 | 0 | 0 |", summary)

    def test_existing_sukisu_release_is_skipped(self):
        routes = {
            RUNS: [{"json": {"workflow_runs": [run_record()]}}],
            RELEASE: [{"json": release_record()}],
        }
        result, calls, summary = self.run_sync(routes)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(calls), 2)
        self.assertIn("| 1 | 0 | 0 | 1 | 0 |", summary)

    def test_incomplete_sukisu_release_is_repaired(self):
        routes = publish_routes()
        routes[RELEASE][0] = {"json": release_record(assets=[])}
        del routes[f"release create {TAG}"]
        routes[f"release upload {TAG}"] = [{}]
        result, calls, summary = self.run_sync(routes)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        upload = next(call for call in calls if call[:2] == ["release", "upload"])
        self.assertIn("--clobber", upload)
        self.assertIn("| 1 | 0 | 1 | 0 | 0 |", summary)

    def test_pruned_archive_does_not_block_newer_build(self):
        routes = publish_routes()
        routes[RUNS][0]["json"]["workflow_runs"].append(run_record(819, 576))
        routes[RELEASE.replace("_825", "_819")] = [copy.deepcopy(kowsu.NOT_FOUND)]
        routes["graphql"].insert(0, copy.deepcopy(routes["graphql"][0]))
        routes[ZIP.replace("run-825", "run-819")] = [{"status": 404}]
        result, _, summary = self.run_sync(routes)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("no retained Manager archive for run 819", result.stdout)
        self.assertIn("| 2 | 1 | 0 | 0 | 1 |", summary)

    def test_codeberg_error_cannot_report_success(self):
        routes = publish_routes()
        routes[ZIP] = [{"status": 429}]
        result, calls, summary = self.run_sync(routes)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("HTTP 429", result.stderr)
        self.assertFalse(any(call[0] == "release" for call in calls))
        self.assertIn("SukiSU Nova sync: failure", summary)

    def test_api_failure_cannot_report_success(self):
        result, calls, summary = self.run_sync({RUNS: [kowsu.API_ERROR]})
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(len(calls), 1)
        self.assertIn("SukiSU Nova sync: failure", summary)

    def test_other_workflows_branches_prs_and_unfinished_builds_are_ignored(self):
        routes = {RUNS: [{"json": {"workflow_runs": [
            run_record(event="pull_request"),
            run_record(event="pull_request_target"),
            run_record(status="running"),
            run_record(workflow_id="release.yml"),
            run_record(prettyref="dev"),
        ]}}]}
        result, calls, summary = self.run_sync(routes)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(calls), 1)
        self.assertIn("| 0 | 0 | 0 | 0 | 0 |", summary)

    def test_wrong_or_spoofed_apk_names_are_not_published(self):
        for name in (kowsu.APK, "SukiSU_Nova_v3.0.0-r1_35134-release-spoofed.apk"):
            with self.subTest(name=name):
                routes = publish_routes()
                routes[ZIP] = [{"zip": {name: kowsu.APK_CONTENT}}]
                result, calls, _ = self.run_sync(routes)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(any(call[0] == "release" for call in calls))


if __name__ == "__main__":
    unittest.main()
