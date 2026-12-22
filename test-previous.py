import hashlib
import os
from unittest.mock import Mock, patch
import unittest

import previous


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
        with patch.dict(os.environ, GITHUB_JOB="publish", GITHUB_RUN_ID="42", GITHUB_RUN_ATTEMPT="3"):
            self.assertEqual(previous.previous(), ("1.7.10", "a"*64))

    @patch("previous.api")
    def test_pending_earlier_attempt(self, api):
        api.side_effect = [
            [{"id": 2, "ref": "main"}],
            [{"state": "in_progress", "log_url": "https://github.com/n624-dev/apt/actions/runs/42/job/2"}],
            dict(run_attempt=2),
        ]
        with patch.dict(os.environ, GITHUB_JOB="publish", GITHUB_RUN_ID="42", GITHUB_RUN_ATTEMPT="3"):
            self.assertRaises(ValueError, previous.previous)

    @patch("previous.api")
    def test_only_known_bootstrap(self, api):
        job = dict(name="publish", run_id=46023193957, run_attempt=1,
                   workflow_name="publish-apt", head_branch="main", conclusion="success")
        attempt = dict(path=".github/workflows/publish-apt.yml", event="workflow_dispatch", head_branch="main")
        for number in (140588744448, 140588744449):
            url = f"https://github.com/n624-dev/apt/actions/runs/46023193957/job/{number}"
            api.side_effect = [[{"id": 1, "ref": "main"}], [dict(state="success", log_url=url)], job, attempt]
            if number == 140588744448:
                self.assertEqual(previous.previous()[0], "1.7.2")
            else:
                self.assertRaises(ValueError, previous.previous)

    @patch("previous.time.sleep")
    @patch("previous.subprocess.run")
    def test_propagation(self, curl, sleep):
        digest = hashlib.sha256(b"current").hexdigest()
        stale = Mock(returncode=0, stdout=b"previous")
        with patch.dict(os.environ, PREVIOUS_VERSION="1.7.10", PREVIOUS_HASH=digest):
            self.assertRaises(SystemExit, previous.check, "1.7.8", digest)
            self.assertRaises(SystemExit, previous.check, "1.7.10", "f"*64)
            curl.return_value = stale
            self.assertRaises(SystemExit, previous.check, "1.7.10", digest)
            self.assertEqual(sleep.call_count, 22)
            curl.side_effect = [stale, Mock(returncode=0, stdout=b"current")]
            with patch("previous.previous", return_value=("1.7.10", digest)):
                previous.check("1.7.10", digest)


unittest.main()
