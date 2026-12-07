"""Tests for installed entry points and executable build specifications."""

import unittest
import json
import tempfile
from types import SimpleNamespace
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

import installed_launcher
import installed_package_check
import installed_setup
from build_windows_release import msi_version


ROOT = Path(__file__).resolve().parents[1]


class InstalledLauncherTests(unittest.TestCase):
    """Verify first-run routing and required packaged resources."""

    def test_setup_is_required_until_production_is_enabled_and_named(self):
        self.assertTrue(installed_launcher.setup_required({}))
        self.assertFalse(installed_launcher.setup_required({
            "security": {"production_enabled": True},
            "database_settings": {"user": "cm_churchdb", "database": "ChurchDB"},
        }))

    def test_normal_shutdown_releases_single_instance_guard(self):
        source = (ROOT / "cm.py").read_text(encoding="utf-8")
        close_handler = source[
            source.index("    def on_main_close(event):") : source.index(
                "    cmfrm.FRAME.Bind(wx.EVT_CLOSE", source.index("    def on_main_close(event):")
            )
        ]
        self.assertIn("single_instance.release()", close_handler)
        shutdown = source[source.index("    app.MainLoop()") :]
        release = shutdown.index("    single_instance.release()")
        restart = shutdown.index("    if restart:")
        self.assertLess(release, restart)
        self.assertNotIn(
            "    if restart:\n        single_instance.release()", shutdown
        )

    @patch("installed_launcher.ensure_configuration")
    @patch("installed_launcher.load_config")
    def test_incomplete_setup_does_not_launch_application(self, load, ensure):
        load.return_value = {"security": {"production_enabled": False}}
        with patch("installed_setup.main", return_value=0) as setup:
            self.assertEqual(installed_launcher.main([]), 0)
        ensure.assert_called_once()
        setup.assert_called_once()

    @patch("installed_launcher.ensure_configuration")
    @patch("installed_launcher.setup_required", return_value=True)
    def test_explicit_test_mode_bypasses_production_setup(self, required, ensure):
        fake_cm = SimpleNamespace(main=lambda arguments: arguments)
        with patch.dict("sys.modules", {"cm": fake_cm}), \
             patch("installed_setup.main") as setup:
            self.assertEqual(installed_launcher.main(["--test"]), ["--test"])
        setup.assert_not_called()

    def test_unspecified_database_failure_does_not_claim_server_missing(self):
        error = RuntimeError("The database connection could not be established.")
        with patch("shutil.which", side_effect=AssertionError("Must not look for CLI tools")):
            message = installed_launcher.database_startup_message(error)
        self.assertIn("could not connect to the MariaDB database", message)
        self.assertNotIn("not installed", message)
        self.assertNotIn("Traceback", message)

    def test_missing_test_configuration_has_actionable_message(self):
        error = RuntimeError(
            "Test mode is not configured with a test database host."
        )
        message = installed_launcher.database_startup_message(error)
        self.assertIn("Beta Test has not been set up", message)
        self.assertIn("Set Up ChurchManager Beta Test", message)

    def test_authentication_failure_is_reported_without_client_tools(self):
        cause = RuntimeError("Authentication plugin 'auth_gssapi_client' is not supported")
        error = RuntimeError("The database connection could not be established.")
        error.__cause__ = cause
        message = installed_launcher.database_startup_message(error)
        self.assertIn("could not sign in to MariaDB", message)
        self.assertNotIn("not installed yet", message)

    @patch("installed_launcher.ensure_configuration")
    @patch("installed_launcher.setup_required", return_value=False)
    def test_beta_launch_distinguishes_sign_in_connection_and_unknown_failures(self, _required, _ensure):
        cases = (
            ("Access denied for user 'test-user'", "could not sign in to MariaDB"),
            ("Connection refused", "could not reach MariaDB"),
            (None, "could not connect to the MariaDB database"),
        )
        for cause, expected in cases:
            with self.subTest(cause=cause):
                error = RuntimeError("The database connection could not be established.")
                if cause:
                    error.__cause__ = RuntimeError(cause)
                fake_cm = SimpleNamespace(main=lambda _arguments: (_ for _ in ()).throw(error))
                with patch.dict("sys.modules", {"cm": fake_cm}), \
                     patch("shutil.which", return_value=None) as find_tool, \
                     patch("installed_launcher.show_database_startup_message") as show:
                    self.assertEqual(installed_launcher.main(["--test"]), 1)
                find_tool.assert_not_called()
                show.assert_called_once()
                message = show.call_args.args[0]
                self.assertIn(expected, message)
                self.assertNotIn("not installed", message)
                self.assertNotIn("test-user", message)

    @patch("installed_launcher.ensure_configuration")
    @patch("installed_launcher.setup_required", return_value=False)
    def test_unexpected_programming_error_still_escapes(self, _required, _ensure):
        error = ValueError("unexpected")
        fake_cm = SimpleNamespace(main=lambda _arguments: (_ for _ in ()).throw(error))
        with patch.dict("sys.modules", {"cm": fake_cm}):
            with self.assertRaisesRegex(ValueError, "unexpected"):
                installed_launcher.main([])

    def test_specs_include_framework_forms_baseline_catalogs_and_guide(self):
        for filename in ("ChurchManager.spec", "ChurchManagerSetup.spec", "ChurchManagerBundle.spec"):
            source = (ROOT / "packaging" / filename).read_text(encoding="utf-8")
            for required in (
                "JSForm/Forms", '"Menus"', "JSForm/assets", "installation", "migrations", "packages",
                "visual_reports/definitions", "accounting/report_definitions",
                "ChurchManager.UserGuide.pdf", 'console=False',
            ):
                self.assertIn(required, source)

    def test_specs_explicitly_bundle_readiness_checked_pdf_runtime(self):
        for filename in ("ChurchManager.spec", "ChurchManagerSetup.spec", "ChurchManagerBundle.spec"):
            source = (ROOT / "packaging" / filename).read_text(encoding="utf-8")
            self.assertIn('collect_submodules("pypdf")', source)

    def test_specs_bundle_mysql_connector_localization_data(self):
        for filename in ("ChurchManager.spec", "ChurchManagerSetup.spec", "ChurchManagerBundle.spec"):
            source = (ROOT / "packaging" / filename).read_text(encoding="utf-8")
            self.assertIn('collect_submodules("mysql.connector.locales")', source)
            self.assertIn('collect_submodules("mysql.connector.plugins")', source)

    def test_bundle_and_msi_define_both_installed_entry_points(self):
        bundle = (ROOT / "packaging" / "ChurchManagerBundle.spec").read_text(encoding="utf-8")
        self.assertIn('name="ChurchManager"', bundle)
        self.assertIn('name="ChurchManagerSetup"', bundle)
        installer = ROOT / "packaging" / "ChurchManager.wxs"
        ET.parse(installer)
        source = installer.read_text(encoding="utf-8")
        self.assertIn("ChurchManager.exe", source)
        self.assertIn("ChurchManagerSetup.exe", source)
        self.assertIn("MajorUpgrade", source)
        self.assertIn('AllowSameVersionUpgrades="yes"', source)
        self.assertNotIn("AppData", source)
        self.assertNotIn("Backup", source)

    def test_package_check_reports_missing_resources_without_database_access(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "package-check.json"
            self.assertEqual(installed_package_check.package_check(
                output, module_file=Path(temporary) / "app.py"
            ), 2)
            evidence = json.loads(output.read_text(encoding="utf-8"))
            self.assertFalse(evidence["passed"])
            self.assertIn("forms", evidence["missing"])
            self.assertIn("main_menu", evidence["missing"])
            self.assertIn("jsform_icon", evidence["missing"])
            self.assertEqual(evidence["missing_components"], [])

    def test_package_check_catches_tls_initialization_without_exposing_paths(self):
        with tempfile.TemporaryDirectory() as temporary, patch(
            "installed_package_check.ssl.create_default_context",
            side_effect=FileNotFoundError(2, "internal runtime location", "private.pem"),
        ):
            output = Path(temporary) / "package-check.json"
            self.assertEqual(installed_package_check.package_check(
                output, module_file=Path(temporary) / "app.py"
            ), 2)
            report = output.read_text(encoding="utf-8")
            evidence = json.loads(report)
            self.assertIn("tls:default-context", evidence["missing"])
            self.assertEqual(evidence["tls_default_context"], {
                "passed": False, "error": "FileNotFoundError",
            })
            self.assertNotIn("private.pem", report)

    def test_setup_package_check_uses_the_same_noninteractive_proof(self):
        with patch("installed_setup.package_check", return_value=0) as check:
            result = installed_setup.main(["--package-check", "proof.json"])
        self.assertEqual(result, 0)
        check.assert_called_once_with("proof.json")

    @patch("installed_setup.ensure_configuration")
    @patch("installed_setup.show_setup_wizard", return_value=True)
    def test_setup_test_switch_requests_isolated_test_installation(self, wizard, _ensure):
        self.assertEqual(installed_setup.main(["--test"]), 0)
        wizard.assert_called_once_with(apply=True, test_mode=True)

    def test_release_suffix_is_removed_from_numeric_msi_version(self):
        self.assertEqual(msi_version("0.2.0-dev"), "0.2.0")
        self.assertEqual(msi_version("0.2.0-beta.1"), "0.2.0")
        with self.assertRaises(ValueError):
            msi_version("0.2-dev")


if __name__ == "__main__":
    unittest.main()
