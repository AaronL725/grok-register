import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

import adspower_installer as installer


class AdsPowerInstallerTests(unittest.TestCase):
    def test_preview_reads_only_official_package_metadata(self):
        with patch.object(installer, "_prerequisites"), patch.object(
            installer, "_npm", return_value='"2.1.7"'
        ) as npm, patch.object(installer, "installed_version", return_value=None):
            result = installer.preview_latest()
        self.assertEqual(result, {"version": "2.1.7", "installed_version": None})
        self.assertIn("adspower-browser@latest", npm.call_args.args[0])

    def test_preview_rejects_unexpected_version(self):
        with patch.object(installer, "_prerequisites"), patch.object(
            installer, "_npm", return_value='"latest; rm -rf /"'
        ):
            with self.assertRaises(installer.InstallError):
                installer.preview_latest()

    def test_install_requires_matching_latest_version(self):
        with patch.object(installer, "preview_latest", return_value={"version": "2.1.7"}), patch.object(
            installer, "_npm"
        ) as npm:
            with self.assertRaises(installer.InstallError):
                installer.install_confirmed("2.1.6")
        npm.assert_not_called()

    def test_install_atomic_active_version_and_no_binary_execution(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def fake_npm(args, _timeout):
                prefix = Path(args[args.index("--prefix") + 1])
                pkgdir = prefix / "lib/node_modules/adspower-browser"
                pkgdir.mkdir(parents=True)
                (pkgdir / "package.json").write_text(json.dumps({
                    "name": "adspower-browser", "version": "2.1.7"
                }), encoding="utf-8")
                bindir = prefix / "bin"
                bindir.mkdir()
                (bindir / "adspower-browser").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
                return ""
            with patch.object(installer, "install_root", return_value=root), patch.object(
                installer, "preview_latest", return_value={"version": "2.1.7"}
            ), patch.object(installer, "_npm", side_effect=fake_npm):
                result = installer.install_confirmed("2.1.7")
                self.assertEqual(installer.installed_version(), "2.1.7")
                self.assertTrue(installer.managed_binary().is_file())
            self.assertEqual(result["version"], "2.1.7")
            self.assertTrue((root / "active").is_symlink())

    def test_node_proxy_ca_environment_is_preserved_without_extra_options(self):
        completed = Mock(returncode=0, stdout='"2.1.7"', stderr="")
        with patch("adspower_installer.subprocess.run", return_value=completed) as run, patch.dict(
            "os.environ", {
                "NODE_EXTRA_CA_CERTS": "/tmp/local-ca.pem",
                "NODE_USE_ENV_PROXY": "1",
                "NODE_OPTIONS": "--require /tmp/untrusted.js",
                "ADS_API_KEY": "never-disclose",
                "NPM_TOKEN": "private",
            }, clear=True
        ):
            installer._npm(["view", "adspower-browser@latest", "version"], 10)
        env = run.call_args.kwargs["env"]
        self.assertEqual(env["NODE_EXTRA_CA_CERTS"], "/tmp/local-ca.pem")
        self.assertEqual(env["NODE_USE_ENV_PROXY"], "1")
        for secret in ("NODE_OPTIONS", "ADS_API_KEY", "NPM_TOKEN"):
            self.assertNotIn(secret, env)

    def test_npm_errors_are_categorized_without_exposing_secrets(self):
        for stderr, code in [
            ("SELF_SIGNED_CERT_IN_CHAIN key=should-not-print", "npm_tls_certificate_error"),
            ("ENOTFOUND secret=should-not-print", "npm_network_error"),
            ("surprise error private secret", "npm_execution_failed"),
        ]:
            with self.subTest(code=code), patch("adspower_installer.subprocess.run", return_value=Mock(
                returncode=1, stdout="", stderr=stderr
            )):
                with self.assertRaises(installer.InstallError) as failure:
                    installer._npm(["view", "adspower-browser@latest"], 10)
                self.assertEqual(str(failure.exception), code)
                self.assertNotIn("should-not-print", str(failure.exception))

    def test_npm_never_receives_api_key(self):
        completed = Mock(returncode=0, stdout='"2.1.7"')
        with patch("adspower_installer.subprocess.run", return_value=completed) as run, patch.dict(
            "os.environ", {"ADS_API_KEY": "private-key", "GITHUB_TOKEN": "secret"}, clear=False
        ):
            installer._npm(["view", "adspower-browser@latest", "version"], 10)
        self.assertNotIn("ADS_API_KEY", run.call_args.kwargs["env"])
        self.assertNotIn("GITHUB_TOKEN", run.call_args.kwargs["env"])


if __name__ == "__main__":
    unittest.main()
