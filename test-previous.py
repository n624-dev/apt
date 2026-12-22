import hashlib
import os
import json
from pathlib import Path
from unittest.mock import Mock, patch
import unittest

import previous


PIN = json.loads(Path(__file__).with_name("predecessor.json").read_text())
DEADLINE = previous.time.monotonic() + 720


class Publication(unittest.TestCase):
    @patch("previous.api")
    def test_deployed_before_failed_evidence(self, api):
        # An unsuccessful retry leaves the successful deployment in effect.
        api.side_effect = [
            [{"id": 3, "ref": "main"}, {"id": 2}, {"id": 1, "ref": "main"}],
            [{"state": "in_progress", "log_url": "https://github.com/n624-dev/apt/actions/runs/42/job/3"}],
            dict(run_attempt=3),
            [{"state": "failure"}],
            [{"state": "success", "log_url": "https://github.com/n624-dev/apt/actions/runs/42/job/1"}],
            dict(name="publish v1.7.10 " + "a"*64, run_id=42, run_attempt=1,
                 workflow_name="publish-apt", head_branch="main", conclusion="success"),
            dict(path=".github/workflows/publish-apt.yml", event="workflow_dispatch",
                 head_branch="main", conclusion="failure"),
        ]
        with patch("previous.live", return_value="a"*64), patch.dict(os.environ, GITHUB_JOB="publish", GITHUB_RUN_ID="42", GITHUB_RUN_ATTEMPT="3"):
            self.assertEqual(previous.previous(DEADLINE), ("1.7.10", "a"*64))

    @patch("previous.api")
    def test_pending_earlier_attempt(self, api):
        api.side_effect = [
            [{"id": 2, "ref": "main"}],
            [{"state": "in_progress", "log_url": "https://github.com/n624-dev/apt/actions/runs/42/job/2"}],
            dict(run_attempt=2),
        ]
        with patch.dict(os.environ, GITHUB_JOB="publish", GITHUB_RUN_ID="42", GITHUB_RUN_ATTEMPT="3"):
            self.assertRaises(ValueError, previous.previous, DEADLINE)

    @patch("previous.api")
    def test_only_known_bootstrap(self, api):
        job = dict(name="publish", run_id=46023193957, run_attempt=1,
                   workflow_name="publish-apt", head_branch="main", conclusion="success")
        attempt = dict(path=".github/workflows/publish-apt.yml", event="workflow_dispatch", head_branch="main")
        for number in (PIN["deployment"], PIN["deployment"] + 1):
            url = f"https://github.com/n624-dev/apt/actions/runs/46023193957/job/{number}"
            api.side_effect = [[{"id": number, "ref": "main"}], [dict(state="success", log_url=url)], job, attempt]
            if number == PIN["deployment"]:
                self.assertEqual(previous.previous(DEADLINE), (PIN["version"], PIN["sha256"]))
                self.assertEqual(api.call_count, 2)
            else:
                self.assertRaises(ValueError, previous.previous, DEADLINE)

    @patch("previous.api")
    def test_failed_page_before_bootstrap(self, api):
        api.side_effect = [[{"id": i} for i in range(100)], *[[{"state": "error"}]]*100,
                           [{"id": PIN["deployment"], "ref": "main"}], [{"state": "success"}]]
        with patch("previous.live", side_effect=[
                PIN["sha256"], "b"*64]):
            self.assertRaisesRegex(SystemExit, "reconcile", previous.previous, DEADLINE)
        self.assertIn("&page=2", api.call_args_list[-2].args[0])

    @patch("previous.api")
    def test_reviewed_active_deployment_recorded_as_failed(self, api):
        for digest, accepted in ((PIN["sha256"], True), ("b"*64, False)):
            api.side_effect = [[{"id": PIN["deployment"], "ref": "main"}], [{"state": "failure"}]]
            with patch("previous.live", return_value=digest):
                if accepted:
                    self.assertEqual(previous.previous(DEADLINE), (PIN["version"], PIN["sha256"]))
                else:
                    self.assertRaisesRegex(SystemExit, "reconcile", previous.previous, DEADLINE)

    @patch("previous.subprocess.run")
    def test_remaining_budget(self, curl):
        with patch("previous.time.monotonic", side_effect=[8, 10]):
            previous.live(10)
            self.assertEqual(curl.call_args.kwargs["timeout"], 2)
            self.assertRaises(SystemExit, previous.live, 10)
            self.assertEqual(curl.call_count, 1)

    @patch("previous.time.sleep")
    @patch("previous.subprocess.run")
    def test_propagation(self, curl, sleep):
        digest = hashlib.sha256(b"current").hexdigest()
        stale = Mock(returncode=0, stdout=b"previous")
        with patch.dict(os.environ, PREVIOUS_VERSION="1.7.10", PREVIOUS_HASH=digest):
            self.assertRaises(SystemExit, previous.check, "1.7.8", digest, DEADLINE)
            self.assertRaises(SystemExit, previous.check, "1.7.10", "f"*64, DEADLINE)
            curl.return_value = stale
            self.assertRaises(SystemExit, previous.check, "1.7.10", digest, DEADLINE)
            self.assertEqual(sleep.call_count, 22)
            curl.side_effect = [stale, Mock(returncode=0, stdout=b"current")]
            with patch("previous.previous", return_value=("1.7.10", digest)):
                previous.check("1.7.10", digest, DEADLINE)


unittest.main()
