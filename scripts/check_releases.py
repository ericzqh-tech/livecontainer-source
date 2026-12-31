#!/usr/bin/env python3
"""Poll configured public GitHub repositories for newly published releases.

Uses the authenticated Actions token when available. The state fingerprint also
tracks release assets, so assets uploaded after the release is published are
picked up on a later poll.
"""
import hashlib
import json
import os
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "release-state.json"
STATE_OUTPUT = Path(os.environ.get("RUNNER_TEMP", str(ROOT))) / "release-state.json"
REPOS = [
    "xmz28/CarWithin",
    "huami1314/GestaltX",
    "zxsos/HGhubX",
    "copymuse/iReloc",
    "huami1314/Facet",
    "huami1314/Awe",
    "34306/ForceDuoApp",
    "beinglida/SDKShift-for-Duo",
    "huami1314/WCLab",
]
TOKEN = os.environ.get("GITHUB_TOKEN")
HEADERS = {
    "User-Agent": "livecontainer-source-release-checker",
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
}
if TOKEN:
    HEADERS["Authorization"] = "Bearer " + TOKEN


def fetch_published_releases(repo):
    # Inspect the latest 100 releases so publishing an older draft is not missed.
    url = f"https://api.github.com/repos/{repo}/releases?per_page=100"
    request = urllib.request.Request(url, headers=HEADERS)
    last_error = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = json.loads(response.read().decode("utf-8"))
                remaining = response.headers.get("X-RateLimit-Remaining")
                if remaining is not None:
                    print(f"{repo}: API rate-limit remaining={remaining}")
            if not isinstance(payload, list):
                raise RuntimeError(f"Unexpected releases response for {repo}")
            releases = {}
            for release in payload:
                if release.get("draft") or release.get("id") is None:
                    continue
                assets = sorted(
                    (
                        {
                            "id": asset.get("id"),
                            "name": asset.get("name"),
                            "size": asset.get("size"),
                            "updated_at": asset.get("updated_at"),
                            "url": asset.get("browser_download_url"),
                        }
                        for asset in release.get("assets", [])
                    ),
                    key=lambda item: (str(item["name"]), str(item["id"])),
                )
                fingerprint_data = {
                    "id": release.get("id"),
                    "tag_name": release.get("tag_name"),
                    "published_at": release.get("published_at"),
                    "assets": assets,
                }
                canonical = json.dumps(
                    fingerprint_data, sort_keys=True, separators=(",", ":")
                ).encode("utf-8")
                releases[str(release["id"])] = hashlib.sha256(canonical).hexdigest()
            return releases
        except urllib.error.HTTPError as error:
            last_error = error
            retryable = error.code in (408, 429, 500, 502, 503, 504)
            if error.code == 403 and error.headers.get("X-RateLimit-Remaining") == "0":
                retryable = True
            if not retryable:
                raise
            retry_after = error.headers.get("Retry-After")
            delay = int(retry_after) if retry_after and retry_after.isdigit() else 2 ** attempt
        except (urllib.error.URLError, TimeoutError) as error:
            last_error = error
            delay = 2 ** attempt
        if attempt < 3:
            print(f"{repo}: temporary API failure; retrying in {delay}s")
            time.sleep(min(delay, 60))
    raise RuntimeError(f"Could not check {repo} after 4 attempts: {last_error}")


def main():
    previous = {}
    if STATE.exists():
        previous_data = json.loads(STATE.read_text(encoding="utf-8"))
        schema_version = previous_data.get("schema_version")
        if schema_version not in (1, 2) or not isinstance(previous_data.get("releases"), dict):
            raise RuntimeError("Invalid release-state.json; refusing to reset release history")
        if schema_version == 1:
            # Migrate the earlier single-latest-release fingerprint format.
            for repo, old_release in previous_data["releases"].items():
                if isinstance(old_release, dict) and old_release.get("id") is not None and old_release.get("fingerprint"):
                    previous[repo] = {str(old_release["id"]): old_release["fingerprint"]}
                else:
                    previous[repo] = {}
        else:
            previous = previous_data["releases"]

    current = {}
    changed_repos = []
    for repo in REPOS:
        releases = fetch_published_releases(repo)
        current[repo] = releases
        old = previous.get(repo)
        if isinstance(old, dict) and any(
            release_id not in old or old[release_id] != fingerprint
            for release_id, fingerprint in releases.items()
        ):
            changed_repos.append(repo)

    # First run establishes a baseline; it does not force a redundant full build.\n    # Track 100 recent published releases per repo, so publishing an older draft\n    # is detected even when it is not the newest release.
    state_payload = {"schema_version": 2, "releases": current}
    encoded = json.dumps(state_payload, ensure_ascii=False, indent=2) + "\n"
    old_encoded = STATE.read_text(encoding="utf-8") if STATE.exists() else None
    if encoded != old_encoded or not STATE_OUTPUT.exists():
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=STATE_OUTPUT.parent, delete=False
        ) as temporary:
            temporary.write(encoded)
            temp_path = Path(temporary.name)
        temp_path.replace(STATE_OUTPUT)

    changed = bool(changed_repos)
    print("New or updated published releases: " + (", ".join(changed_repos) if changed else "none"))
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as handle:
            handle.write(f"changed={'true' if changed else 'false'}\n")


if __name__ == "__main__":
    main()
