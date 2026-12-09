"""Regression checks for manually triggered acceptance entrypoints.

These tests intentionally never access a vendor account or run a browser.
They catch import-path failures from invoking scripts by filename, which were
missed by ordinary tests importing the modules directly.
"""
import os
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "adspower-live-acceptance.yml"


class LiveEntrypointTests(unittest.TestCase):
    def test_live_entrypoints_work_as_modules_without_secrets(self):
        env = dict(os.environ)
        for name in (
            "ADS_API_KEY", "ADS_ACCEPTANCE_PROFILE_ID", "ADS_ACCEPTANCE_RUN_CONTAINER",
            "ADS_ACCEPTANCE_RUN_PROJECT_SESSIONS", "PYTHONPATH",
        ):
            env.pop(name, None)
        for module, expected in (
            ("scripts.adspower_managed_sessions_ci",
             "Project managed sessions: NOT RUN (explicit opt-in required)"),
            ("scripts.adspower_container_live",
             "Container live acceptance: NOT RUN (explicit opt-in required)"),
        ):
            with self.subTest(module=module):
                p = subprocess.run(
                    [sys.executable, "-m", module], cwd=ROOT, env=env,
                    text=True, capture_output=True, check=False, timeout=12,
                )
                self.assertEqual(p.returncode, 0, p.stderr[-1500:])
                self.assertIn(expected, p.stdout)
                self.assertNotIn("Traceback", p.stderr)

    def test_live_report_separates_browser_success_from_upstream_authentication(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn('echo "| Selected browser and owned-page CDP | PASS |"', workflow)
        self.assertIn('echo "| Durable project-managed profile lifecycle | PASS |"', workflow)
        self.assertIn('echo "| Official CLI, Chrome kernel, owned-page CDP and managed sessions | PASS |"', workflow)
        self.assertIn('echo "| Owned loopback signup sandbox | PASS |"', workflow)
        self.assertIn('echo "| Vendor raw HTTP per-request Key enforcement | FAIL', workflow)
        self.assertIn("if python scripts/adspower_live_ci.py verify; then", workflow)
        self.assertNotIn("continue-on-error: true", workflow)
        self.assertIn('>> "$GITHUB_STEP_SUMMARY"', workflow)

    def test_automatic_owned_sandbox_runs_only_on_trusted_main_push(self):
        workflow = (ROOT / ".github" / "workflows" /
                    "adspower-owned-sandbox-auto.yml").read_text(encoding="utf-8")
        self.assertIn("  push:", workflow)
        self.assertIn("    branches: [main]", workflow)
        self.assertNotIn("pull_request", workflow)
        self.assertIn("github.event_name == 'push' && github.ref == 'refs/heads/main'", workflow)
        self.assertIn("environment: adspower-acceptance", workflow)
        self.assertIn("group: adspower-live-readonly", workflow)
        self.assertIn("cancel-in-progress: false", workflow)
        self.assertIn("secrets.ADS_ACCEPTANCE_PROFILE_ID", workflow)
        self.assertIn("vars.ADS_ACCEPTANCE_KERNEL_VERSION || '157'", workflow)
        self.assertIn("python -m scripts.adspower_container_live", workflow)
        self.assertNotIn("continue-on-error: true", workflow)
        self.assertNotIn("registration_parallel.py", workflow)
        self.assertIn("Not run (separate manual test)", workflow)

    def test_managed_docker_compose_does_not_publish_unauthenticated_vendor_api(self):
        compose = (ROOT / "compose.adspower-managed.yaml").read_text(encoding="utf-8")
        self.assertIn("network_mode: host", compose)
        self.assertIn("ports: !reset []", compose)
        self.assertIn('"127.0.0.1"', compose)
        self.assertNotIn('"0.0.0.0"', compose)
        self.assertNotIn("50325:50325", compose)
        self.assertNotIn("docker.sock", compose)

    def test_manual_workflow_uses_import_safe_module_invocation(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("python -m scripts.adspower_managed_sessions_ci", workflow)
        self.assertIn("python -m scripts.adspower_container_live", workflow)
        self.assertNotIn("python scripts/adspower_managed_sessions_ci.py", workflow)
        self.assertNotIn("python scripts/adspower_container_live.py", workflow)
        # Both jobs use the same existing profile secret: ensure they cannot
        # run concurrently. A failed HTTP negative-control must not skip the
        # second, separately opted-in container job.
        self.assertIn("needs: live-readonly", workflow)
        self.assertIn("!cancelled() && inputs.authorized && inputs.run_container_smoke", workflow)


if __name__ == "__main__":
    unittest.main()
