"""Mirror the newest available builds of all managers in one release."""

from dataclasses import dataclass
from datetime import datetime
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import urlencode
from zipfile import BadZipFile, ZipFile
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class Manager:
    name: str
    repo: str
    branch: str
    workflow: str
    artifact: str
    apk_pattern: str
    legacy_tag: str | None = None
    run_limit: int = 10
    forgejo: bool = False

    def matches_apk(self, name):
        return re.fullmatch(self.apk_pattern, name) is not None


# Release tags store run IDs in this order. Keep the original three slots first.
MANAGERS = (
    Manager(
        "BakaSU", "Baka-SU/BakaSU", "main", "build-manager.yml", "Manager-release",
        r"(?:BakaSU|ReSukiSU)[A-Za-z0-9_.+-]*_\d+-arm64-v8a-release\.apk",
        "ReSukiSU", run_limit=50,
    ),
    Manager(
        "KowSU", "KOWX712/KernelSU", "master", "189547700", "manager",
        r"KowSU[A-Za-z0-9_.+-]*_[A-Za-z0-9_.+-]+-release\.apk", "KowSU",
    ),
    Manager(
        "SukiSU Nova", "shirkneko/SukiSU", "main", "ci.yml", "sukisu-manager",
        r"SukiSU_Nova_v[0-9][A-Za-z0-9.+-]*_\d+-release\.apk",
        "SukiSU_Forgejo", forgejo=True,
    ),
    Manager(
        "FinaSU", "LyraVoid/FinaSU", "master", "build-manager.yml", "manager",
        r"FinaSU_v[0-9][A-Za-z0-9.+-]*_\d+-release\.apk",
    ),
    Manager(
        "KernelSU CI", "tiann/KernelSU", "main", "build-manager.yml", "manager",
        r"KernelSU_v[0-9][A-Za-z0-9.+-]*_\d+-release\.apk",
    ),
    Manager(
        "KernelSU Next", "KernelSU-Next/KernelSU-Next", "dev", "build-manager-ci.yml", "manager",
        r"KernelSU_Next_v[0-9][A-Za-z0-9.+-]*(?<!-spoofed)_\d+-release\.apk",
    ),
)
FORGEJO_URL = "https://git.nya.shirkneko.top:20003"
CODEBERG_ARCHIVE = "Manager.zip"
CODEBERG_REPO = "zako_nya/SukiSU-CI"
CODEBERG_URL = f"https://codeberg.org/{CODEBERG_REPO}"
BUNDLE_TAG = re.compile(r"Managers_(\d+)_(\d+)_(\d+)(?:_(\d+)_(\d+)_(\d+))?")
PAGE_SIZE = 100


class LookupUnavailable(ValueError):
    """The upstream listing or download is missing or temporarily unavailable."""


@dataclass(frozen=True)
class Apk:
    name: str
    size: int
    asset_id: int | None = None


@dataclass(frozen=True)
class Build:
    run_id: int
    source_url: str
    apks: list[Apk]


def output(*command):
    return subprocess.check_output(command, text=True).strip()


def github_json(endpoint, *args):
    return json.loads(output("gh", "api", endpoint, *args))


def previous_builds(releases_endpoint):
    """Read published APKs for fallback and track drafts for upload retries."""
    previous = {}
    bundles = {}
    page = 1
    while True:
        releases = github_json(f"{releases_endpoint}?per_page={PAGE_SIZE}&page={page}")
        if not isinstance(releases, list):
            raise ValueError("GitHub did not return a list of releases.")
        for release in releases:
            tag = release["tag_name"]
            bundle = BUNDLE_TAG.fullmatch(tag)
            if bundle:
                bundles[tag] = release
            if release["draft"]:
                continue

            for index, manager in enumerate(MANAGERS):
                if bundle:
                    if bundle[index + 1] is None:
                        continue  # The original bundles only covered three managers.
                    run_id = int(bundle[index + 1])
                else:
                    if manager.legacy_tag is None:
                        continue
                    legacy = re.fullmatch(rf"{manager.legacy_tag}_(\d+)", tag)
                    if not legacy:
                        continue
                    run_id = int(legacy[1])

                prior = previous.get(manager)
                if prior and prior.run_id >= run_id:
                    continue
                apks = [
                    Apk(asset["name"], asset["size"], asset["id"])
                    for asset in release["assets"]
                    if asset["state"] == "uploaded" and asset["size"] > 0
                    and manager.matches_apk(asset["name"])
                ]
                if len(apks) == 1:
                    previous[manager] = Build(run_id, release["html_url"], apks)

        if len(previous) == len(MANAGERS) or len(releases) < PAGE_SIZE:
            return previous, bundles
        page += 1


def lookup_json(service, url, kind="run"):
    lookup = f"{service} {kind} lookup"
    with tempfile.TemporaryDirectory(prefix="manager-sync-lookup-") as temp:
        # Writing to a file lets curl discard previous response bodies on retries.
        response_path = Path(temp) / "runs.json"
        try:
            status = output(
                "curl", "--silent", "--show-error", "--retry", "2",
                "--connect-timeout", "10", "--max-time", "60",
                "--output", str(response_path), "--write-out", "%{http_code}", url,
            )
        except subprocess.CalledProcessError as error:
            raise LookupUnavailable(
                f"{lookup} failed (curl exit {error.returncode})."
            ) from error
        if status == "404" or status.startswith("5"):
            raise LookupUnavailable(f"{lookup} returned HTTP {status}.")
        if status != "200":
            raise ValueError(f"{lookup} failed (HTTP {status}).")
        return json.loads(response_path.read_text(encoding="utf-8"))


def codeberg_runs(manager):
    endpoint = f"https://codeberg.org/api/v1/repos/{CODEBERG_REPO}/releases"
    releases = lookup_json("Codeberg", f"{endpoint}?limit={manager.run_limit}&page=1")
    if not isinstance(releases, list):
        raise ValueError("Codeberg did not return a list of releases.")
    runs = []
    for release in releases:
        tag = release["tag_name"]
        match = re.fullmatch(r"run-([1-9][0-9]*)", tag)
        if not match or release["draft"] or release["target_commitish"] != manager.branch:
            continue
        if any(
            asset["name"] == CODEBERG_ARCHIVE and asset["size"] > 0
            for asset in release["assets"]
        ):
            runs.append({"id": int(match[1]), "html_url": f"{CODEBERG_URL}/releases/tag/{tag}"})
    return runs


def upstream_runs(manager):
    if manager.forgejo:
        query = urlencode({
            "workflow_id": manager.workflow, "ref": f"refs/heads/{manager.branch}",
            "limit": manager.run_limit, "page": 1,
        })
        url = f"{FORGEJO_URL}/api/v1/repos/{manager.repo}/actions/runs?{query}"
        response = lookup_json("Forgejo", url)
        runs = [
            run for run in response["workflow_runs"]
            if run["workflow_id"] == manager.workflow and run["prettyref"] == manager.branch
            and run["status"] == "success"
        ]
    else:
        endpoint = f"repos/{manager.repo}/actions/workflows/{manager.workflow}/runs"
        response = github_json(f"{endpoint}?branch={manager.branch}&per_page={manager.run_limit}")
        runs = [run for run in response["workflow_runs"] if run["status"] == "completed"]

    return [run for run in runs if run["event"] not in ("pull_request", "pull_request_target")]


def download_zip(url, destination, run_id):
    try:
        status = output(
            "curl", "--silent", "--show-error", "--location", "--retry", "2",
            "--retry-all-errors", "--retry-max-time", "1800", "--proto", "=https",
            "--connect-timeout", "10", "--max-time", "1800",
            "--output", str(destination), "--write-out", "%{http_code}", url,
        )
    except subprocess.CalledProcessError as error:
        raise LookupUnavailable(
            f"Manager archive download for run {run_id} failed (curl exit {error.returncode})."
        ) from error
    if status in ("404", "410"):
        return False
    if status.startswith("5"):
        raise LookupUnavailable(f"Manager archive for run {run_id} returned HTTP {status}.")
    if status != "200":
        raise ValueError(f"Cannot download manager archive for run {run_id} (HTTP {status}).")
    return True


def download_forgejo_archive(manager, run_id, destination):
    # Forgejo uses the global run ID for the API, not the number in the web URL.
    api = f"{FORGEJO_URL}/api/v1/repos/{manager.repo}/actions"
    artifacts = lookup_json("Forgejo", f"{api}/runs/{run_id}/artifacts", "artifact")
    if not isinstance(artifacts, list):
        raise ValueError("Forgejo did not return a list of artifacts.")
    for artifact in artifacts:
        if (artifact["name"] != manager.artifact or artifact["expired"]
                or artifact["size_in_bytes"] <= 0 or artifact["run_id"] != run_id):
            continue
        url = f"{api}/artifacts/{int(artifact['id'])}/zip"
        if download_zip(url, destination, run_id):
            return True
    return False


def download_github_archive(manager, run_id, destination):
    repo = f"repos/{manager.repo}"
    artifact_name = json.dumps(manager.artifact)
    artifact_ids = output(
        "gh", "api", "--paginate", f"{repo}/actions/runs/{run_id}/artifacts?per_page=100",
        "--jq", f".artifacts[] | select(.name == {artifact_name} and (.expired | not)) | .id",
    ).splitlines()
    if not artifact_ids:
        return False
    with destination.open("wb") as archive:
        subprocess.run(
            ["gh", "api", f"{repo}/actions/artifacts/{int(artifact_ids[0])}/zip"],
            stdout=archive, check=True,
        )
    return True


def extract_apks(manager, archive_path, destination):
    with ZipFile(archive_path) as archive:
        apks = {}
        for member in archive.infolist():
            name = PurePosixPath(member.filename).name
            if member.is_dir() or member.file_size == 0 or not manager.matches_apk(name):
                continue
            if name in apks:
                raise ValueError(f"{manager.name} archive contains duplicate APK {name}.")
            apks[name] = member
        if len(apks) != 1:
            raise ValueError(f"Unexpected APK count for {manager.name}: {len(apks)}.")

        for name, member in sorted(apks.items()):
            with archive.open(member) as source, (destination / name).open("wb") as apk_file:
                shutil.copyfileobj(source, apk_file)
    return [Apk(name, member.file_size) for name, member in sorted(apks.items())]


def newer_build(manager, previous, directory, *, codeberg=False):
    archive = directory / "manager.zip"
    runs = codeberg_runs(manager) if codeberg else upstream_runs(manager)
    # Codeberg release dates can be unset, so always compare numeric run IDs.
    for run in sorted(runs, key=lambda run: int(run["id"]), reverse=True):
        run_id = int(run["id"])
        if previous and run_id <= previous.run_id:
            break
        if codeberg:
            url = f"{CODEBERG_URL}/releases/download/run-{run_id}/{CODEBERG_ARCHIVE}"
            available = download_zip(url, archive, run_id)
        elif manager.forgejo:
            available = download_forgejo_archive(manager, run_id, archive)
        else:
            available = download_github_archive(manager, run_id, archive)
        if available:
            apks = extract_apks(manager, archive, directory)
            archive.unlink()
            print(f"{manager.name}: using upstream build {run_id}.")
            return Build(run_id, run["html_url"], apks)
        print(f"::warning::{manager.name} run {run_id} has no available manager archive.")
    return None


def latest_build(manager, previous, directory):
    try:
        build = newer_build(manager, previous, directory)
    except LookupUnavailable as error:
        print(f"::warning::{error} {manager.name}: checking Codeberg releases.")
        try:
            build = newer_build(manager, previous, directory, codeberg=True)
        except LookupUnavailable as fallback_error:
            if not previous:
                raise
            print(f"::warning::{fallback_error} {manager.name}: reusing published build {previous.run_id}.")
            return previous
    if build:
        return build
    if previous:
        print(f"{manager.name}: reusing published build {previous.run_id}.")
        return previous
    raise ValueError(f"No available manager APK for {manager.name}.")


def missing_apks(release, apks):
    uploaded = {
        asset["name"]: asset["size"]
        for asset in release["assets"]
        if asset["state"] == "uploaded"
    }
    return {apk.name for apk in apks if uploaded.get(apk.name) != apk.size}


def publish_bundle(repo, releases_endpoint, tag, release, builds, directory, notes):
    apks = [apk for build in builds.values() for apk in build.apks]
    missing = missing_apks(release, apks) if release else {apk.name for apk in apks}
    if release and not release["draft"] and not missing:
        return "已同步", release

    upload_paths = []
    for manager, build in builds.items():
        for apk in build.apks:
            if apk.name not in missing:
                continue
            path = directory / manager.name / apk.name
            if apk.asset_id is not None:
                with path.open("wb") as apk_file:
                    subprocess.run(
                        ["gh", "api", "-H", "Accept: application/octet-stream",
                         f"{releases_endpoint}/assets/{apk.asset_id}"],
                        stdout=apk_file, check=True,
                    )
            if path.stat().st_size != apk.size:
                raise ValueError(f"APK size does not match for {apk.name}.")
            upload_paths.append(str(path))

    repairing = release is not None
    if release is None:
        date = datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d %H:%M 北京时间")
        release = github_json(
            releases_endpoint, "--method", "POST", "-f", f"tag_name={tag}",
            "-f", f"name=管理器 APK 合集 · {date}", "-f", f"body={notes}", "-F", "draft=true",
        )
        if not release["draft"]:
            raise ValueError(f"GitHub did not create {tag} as a draft.")

    endpoint = f"{releases_endpoint}/{release['id']}"
    if upload_paths:
        subprocess.run(
            ["gh", "release", "upload", tag, *upload_paths, "--repo", repo, "--clobber"],
            check=True,
        )
        release = github_json(endpoint)
    if missing_apks(release, apks):
        raise ValueError(f"Release {tag} is missing one or more expected APKs.")

    if release["draft"]:
        release = github_json(
            endpoint, "--method", "PATCH", "-F", "draft=false", "-f", "make_latest=true",
        )
        if release["draft"] or missing_apks(release, apks):
            raise ValueError(f"GitHub did not publish {tag} with all expected APKs.")

    return "已补全" if repairing else "已发布", release


def main():
    repo = os.environ["GITHUB_REPOSITORY"]
    releases_endpoint = f"repos/{repo}/releases"
    previous, bundles = previous_builds(releases_endpoint)
    with tempfile.TemporaryDirectory(prefix="manager-sync-") as temp:
        directory = Path(temp)
        builds = {}
        for manager in MANAGERS:
            stage = directory / manager.name
            stage.mkdir()
            builds[manager] = latest_build(manager, previous.get(manager), stage)

        tag = "Managers_" + "_".join(str(build.run_id) for build in builds.values())
        notes = ""
        for manager, build in builds.items():
            notes += f"- **{manager.name}** · [构建 {build.run_id}]({build.source_url})\n"
            notes += "".join(f"  - `{apk.name}`\n" for apk in build.apks)
        result, release = publish_bundle(
            repo, releases_endpoint, tag, bundles.get(tag), builds, directory, notes,
        )
        summary = f"### {result} · [{tag}]({release['html_url']})\n\n{notes}"
        print(summary)
        if summary_path := os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(summary_path, "a", encoding="utf-8") as file:
                file.write(summary)


if __name__ == "__main__":
    try:
        main()
    except (BadZipFile, KeyError, OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"::error::Manager sync failed: {error}", file=sys.stderr)
        sys.exit(1)
