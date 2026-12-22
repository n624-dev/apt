"""Read the last successful Pages deployment, including earlier run attempts."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time


def remaining(deadline):
    seconds = deadline - time.monotonic()
    if seconds <= 0:
        sys.exit("Pages verification timed out")
    return seconds


def api(path, deadline):
    return json.loads(subprocess.check_output(["gh", "api", "repos/n624-dev/apt/" + path],
                                              timeout=min(30, remaining(deadline))))


def deployments(deadline):
    page = 1
    while True:
        batch = api(f"deployments?environment=github-pages&per_page=100&page={page}", deadline)
        yield from batch
        if len(batch) < 100:
            return
        page += 1


def live(deadline, suffix=""):
    result = subprocess.run(["curl", "-fsS", "--max-filesize", "4194304", "--max-time", "15",
                             "https://apt.n624.jp/latex-renderer/dists/stable/InRelease" + suffix],
                            stdout=subprocess.PIPE, timeout=remaining(deadline), check=False)
    if not result.returncode:
        return hashlib.sha256(result.stdout).hexdigest()


def previous(deadline=None):
    if deadline is None:
        deadline = time.monotonic() + 180
    pin = json.loads(Path(__file__).with_name("predecessor.json").read_text())
    failed = False
    for deployment in deployments(deadline):
        statuses = api(f"deployments/{deployment['id']}/statuses", deadline)
        if not statuses:
            raise ValueError("Missing Pages deployment status")
        status = statuses[0]
        # Review can confirm that Pages served a deployment recorded as failed.
        if status["state"] in ("success", "failure", "error") and deployment["id"] == pin["deployment"]:
            if (deployment["ref"] != "main" or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", pin["version"])
                    or not re.fullmatch("[a-f0-9]{64}", pin["sha256"])):
                raise ValueError("Check predecessor.json")
            version, digest = pin["version"], pin["sha256"]
            failed = failed or status["state"] != "success"
            break
        if status["state"] in ("failure", "error"):
            failed = True
            continue
        match = re.fullmatch(r"https://github.com/n624-dev/apt/actions/runs/(\d+)/job/(\d+)",
                             status["log_url"])
        if deployment["ref"] != "main" or not match:
            raise ValueError("Check Pages deployment history")
        run, job_id = match.groups()
        job = api("actions/jobs/" + job_id, deadline)
        if (status["state"] in ("queued", "pending", "in_progress", "waiting") and
                os.environ.get("GITHUB_JOB") == "publish" and run == os.environ["GITHUB_RUN_ID"] and
                str(job["run_attempt"]) == os.environ["GITHUB_RUN_ATTEMPT"]):
            continue
        if status["state"] != "success":
            raise ValueError("Check pending Pages deployment")
        if (job["workflow_name"], job["head_branch"], job["conclusion"], str(job["run_id"])) != (
                "publish-apt", "main", "success", run):
            raise ValueError("Check successful publish-apt job")
        attempt = api(f"actions/runs/{run}/attempts/{job['run_attempt']}", deadline)
        if (attempt["path"], attempt["event"], attempt["head_branch"]) != (
                ".github/workflows/publish-apt.yml", "workflow_dispatch", "main"):
            raise ValueError("Check publish-apt source")
        record = re.fullmatch(r"publish v([0-9]+\.[0-9]+\.[0-9]+) ([0-9a-f]{64})", job["name"])
        if not record:
            raise ValueError("Missing deployed version and InRelease digest")
        version, digest = record.groups()
        break
    else:
        raise ValueError("No successful Pages publication found")
    if failed and (live(deadline) != digest or live(deadline, f"?check={time.time_ns()}") != digest):
        sys.exit("Unclear Pages outcome. Check Pages acceptance and reconcile InRelease per README before retrying.")
    return version, digest


def check(version, digest, deadline):
    if digest != os.environ["PREVIOUS_HASH"] or version != os.environ["PREVIOUS_VERSION"]:
        sys.exit("Pages publication changed. Repeat preparation and signing.")
    for attempt in range(23):
        if live(deadline) == digest:
            if attempt and previous(deadline) != (version, digest):
                sys.exit("Pages publication changed during propagation")
            return
        if attempt < 22:
            time.sleep(min(30, remaining(deadline)))
    sys.exit("Wait for the last deployed InRelease")


if __name__ == "__main__":
    if sys.argv[1:] == ["check"]:
        deadline = time.monotonic() + 720
        check(*previous(deadline), deadline)
    else:
        version, digest = previous()
        print(f"version={version}\ndigest={digest}")
