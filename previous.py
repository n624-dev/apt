"""Read the last successful Pages deployment, including earlier run attempts."""
import hashlib
import json
import os
import re
import subprocess
import sys
import time


def api(path):
    return json.loads(subprocess.check_output(["gh", "api", "repos/n624-dev/apt/" + path]))


def previous():
    for deployment in api("deployments?environment=github-pages&per_page=100"):
        statuses = api(f"deployments/{deployment['id']}/statuses")
        if not statuses:
            raise ValueError("Missing Pages deployment status")
        status = statuses[0]
        if status["state"] in ("failure", "error"):
            continue
        match = re.fullmatch(r"https://github.com/n624-dev/apt/actions/runs/(\d+)/job/(\d+)",
                             status["log_url"])
        if deployment["ref"] != "main" or not match:
            raise ValueError("Check Pages deployment history")
        run, job_id = match.groups()
        job = api("actions/jobs/" + job_id)
        if (status["state"] in ("queued", "pending", "in_progress", "waiting") and
                os.environ.get("GITHUB_JOB") == "publish" and run == os.environ["GITHUB_RUN_ID"] and
                str(job["run_attempt"]) == os.environ["GITHUB_RUN_ATTEMPT"]):
            continue
        if status["state"] != "success":
            raise ValueError("Check pending Pages deployment")
        if (job["workflow_name"], job["head_branch"], job["conclusion"], str(job["run_id"])) != (
                "publish-apt", "main", "success", run):
            raise ValueError("Check successful publish-apt job")
        attempt = api(f"actions/runs/{run}/attempts/{job['run_attempt']}")
        if (attempt["path"], attempt["event"], attempt["head_branch"]) != (
                ".github/workflows/publish-apt.yml", "workflow_dispatch", "main"):
            raise ValueError("Check publish-apt source")
        if (run, job_id) == ("46023193957", "140588744448"):
            return "1.7.2", "415822c60c31b18edde61a2228e56646d3fa0389be21d18214209620b488fcfd"
        record = re.fullmatch(r"publish v([0-9]+\.[0-9]+\.[0-9]+) ([0-9a-f]{64})", job["name"])
        if not record:
            raise ValueError("Missing deployed version and InRelease digest")
        return record.groups()
    raise ValueError("No successful Pages publication found")


def check(version, digest):
    if digest != os.environ["PREVIOUS_HASH"] or version != os.environ["PREVIOUS_VERSION"]:
        sys.exit("Pages publication changed. Repeat preparation and signing.")
    for attempt in range(23):
        result = subprocess.run(["curl", "-fsS", "--max-filesize", "4194304", "--max-time", "15",
                                 "https://apt.n624.jp/latex-renderer/dists/stable/InRelease"],
                                stdout=subprocess.PIPE, check=False)
        if not result.returncode and hashlib.sha256(result.stdout).hexdigest() == digest:
            if attempt and previous() != (version, digest):
                sys.exit("Pages publication changed during propagation")
            return
        if attempt < 22:
            time.sleep(30)
    sys.exit("Wait for the last deployed InRelease")


if __name__ == "__main__":
    version, digest = previous()
    if sys.argv[1:] == ["check"]:
        check(version, digest)
    else:
        print(f"version={version}\ndigest={digest}")
