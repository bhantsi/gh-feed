import io
import re
import unittest
from contextlib import redirect_stdout

from gh_feed import app

ANSI = re.compile(r"\033\[[0-9;]*m")


def render(events, filter_types=None):
    buf = io.StringIO()
    with redirect_stdout(buf):
        app.display_activity(events, filter_types)
    return ANSI.sub("", buf.getvalue())


def event(event_type, payload, repo="owner/repo"):
    return {"type": event_type, "repo": {"name": repo}, "payload": payload}


class TestPushEvent(unittest.TestCase):
    def test_current_api_payload_without_commits(self):
        # Shape GitHub's events API returns today: no "commits"/"size".
        payload = {"repository_id": 1, "push_id": 2, "ref": "refs/heads/main",
                   "head": "abc", "before": "def"}
        out = render([event("PushEvent", payload)])
        self.assertIn("- Pushed to main in owner/repo", out)

    def test_legacy_payload_with_commits(self):
        out = render([event("PushEvent", {"commits": [{}, {}]})])
        self.assertIn("- Pushed 2 commits to owner/repo", out)

    def test_single_commit_is_singular(self):
        out = render([event("PushEvent", {"commits": [{}]})])
        self.assertIn("- Pushed 1 commit to owner/repo", out)

    def test_empty_payload(self):
        out = render([event("PushEvent", {})])
        self.assertIn("- Pushed to owner/repo", out)


class TestOtherEventsTolerateMissingFields(unittest.TestCase):
    def test_every_handled_type_with_empty_payload(self):
        types = ["IssuesEvent", "WatchEvent", "CreateEvent", "ForkEvent",
                 "PullRequestEvent", "PullRequestReviewCommentEvent",
                 "DeleteEvent", "ReleaseEvent", "PullRequestReviewEvent"]
        events = [event(t, {}) for t in types]
        # Must not raise; display stops after 7 events.
        activity = render(events).split("Summary:")[0]
        lines = [l for l in activity.splitlines() if l.startswith("- ")]
        self.assertEqual(len(lines), 7)

    def test_missing_payload_key(self):
        out = render([{"type": "IssuesEvent", "repo": {"name": "o/r"}}])
        self.assertIn("- Updated an issue in o/r", out)

    def test_release_falls_back_to_tag_name(self):
        payload = {"action": "published", "release": {"name": None, "tag_name": "v1.0"}}
        out = render([event("ReleaseEvent", payload)])
        self.assertIn("- Published release 'v1.0' in owner/repo", out)

    def test_normal_payloads_unchanged(self):
        out = render([
            event("IssuesEvent", {"action": "opened"}),
            event("ForkEvent", {"forkee": {"full_name": "me/repo"}}),
            event("DeleteEvent", {"ref_type": "branch", "ref": "old"}),
        ])
        self.assertIn("- Opened an issue in owner/repo", out)
        self.assertIn("- Forked owner/repo to me/repo", out)
        self.assertIn("- Deleted branch 'old' in owner/repo", out)


class TestVersion(unittest.TestCase):
    def test_version_matches_pyproject(self):
        import os
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, "pyproject.toml")) as f:
            m = re.search(r'^version\s*=\s*"([^"]+)"', f.read(), re.M)
        self.assertEqual(app.__version__, m.group(1))


if __name__ == "__main__":
    unittest.main()
