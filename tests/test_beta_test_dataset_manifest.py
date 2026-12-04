"""Contract checks for the optional fictional beta dataset package."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from churchmanager_version import __version__
from install_beta_test_dataset import BetaDatasetError, load_manifest, stage_commands
from installed_beta_dataset import prepare_test_configuration
from prepare_beta_release_kits import prepare


ROOT = Path(__file__).resolve().parents[1]


class BetaTestDatasetManifestTests(unittest.TestCase):
    def test_manifest_is_guarded_and_covers_every_required_subsystem(self):
        manifest = json.loads(
            (ROOT / "TestData" / "BetaDataset" / "manifest.json").read_text(encoding="utf-8")
        )
        self.assertEqual(manifest["dataset_id"], "churchmanager-beta-test-data")
        self.assertEqual(manifest["target_database"], "ChurchDBTest")
        self.assertEqual(manifest["release_version"], __version__)
        self.assertGreaterEqual(manifest["minimum_schema_migration"], 120)
        self.assertTrue(manifest["safety"]["local_only"])
        self.assertEqual(manifest["safety"]["production_database_forbidden"], "ChurchDB")
        self.assertTrue(manifest["safety"]["backup_before_destructive_reset"])
        self.assertTrue({"people_and_families", "worship_and_attendance", "accounting",
                         "giving", "assets", "projects_and_calendar",
                         "documents_and_journal", "reports_and_designers"}.issubset(manifest["coverage"]))

    def test_every_stage_has_a_maintained_service(self):
        manifest = json.loads(
            (ROOT / "TestData" / "BetaDataset" / "manifest.json").read_text(encoding="utf-8")
        )
        for stage in manifest["stages"]:
            self.assertTrue((ROOT / f"{stage['service']}.py").is_file(), stage)

    def test_coordinator_builds_only_explicit_local_stage_commands(self):
        manifest = load_manifest()
        commands = stage_commands(manifest, python="python", root=ROOT)
        self.assertEqual(len(commands), len(manifest["stages"]))
        self.assertTrue(all("--apply" in command or "--seed" in command for command in commands))
        self.assertIn("--skip-login-users", next(command for command in commands if "seed_nonaccounting" in command[1]))

    def test_release_mismatch_is_rejected(self):
        value = json.loads((ROOT / "TestData" / "BetaDataset" / "manifest.json").read_text())
        value["release_version"] = "0.0.0-wrong"
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "manifest.json"
            path.write_text(json.dumps(value))
            with self.assertRaises(BetaDatasetError):
                load_manifest(path)

    def test_release_kit_sets_up_test_connection_before_launch(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "dist").mkdir()
            (root / "dist" / f"ChurchManager-{__version__}.msi").write_bytes(b"msi")
            manifest = load_manifest()
            with mock.patch(
                "prepare_beta_release_kits.load_manifest", return_value=manifest,
            ):
                release, _evidence = prepare(root)
            beta = release / "Beta-Test-With-Fictional-Data"
            setup = (beta / "Set Up ChurchManager Beta Test.cmd").read_text()
            start = (beta / "Start ChurchManager Beta Test.cmd").read_text()
            readme = (beta / "README.txt").read_text()
            self.assertIn("ChurchManagerSetup.exe\" --test", setup)
            self.assertIn("ChurchManager.exe\" --test", start)
            self.assertLess(readme.index("Set Up ChurchManager"), readme.index("Install Fictional"))

    def test_installed_beta_data_uses_test_credential_and_leaves_production_alone(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "churchmanager.json"
            config = {
                "database_settings": {
                    "host": "127.0.0.1", "database": "Production",
                    "credential_target": "ChurchManager/Production",
                },
                "security": {"production_enabled": True, "testing_enabled": True},
                "testing": {
                    "host": "127.0.0.1", "database": "ChurchDBTest",
                    "user": "cm_churchdbtest", "credential_target": "ChurchManager/Test",
                },
            }
            path.write_text(json.dumps(config), encoding="utf-8")
            before = path.read_bytes()
            with mock.patch(
                "installed_beta_dataset.read_credential",
                return_value=("cm_churchdbtest", "synthetic"),
            ) as read:
                self.assertEqual(prepare_test_configuration(path), path)
                read.assert_called_once_with("ChurchManager/Test")
            self.assertEqual(path.read_bytes(), before)

    def test_installed_beta_data_never_falls_back_to_production_configuration(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "churchmanager.json"
            path.write_text(json.dumps({
                "database_settings": {"host": "127.0.0.1", "database": "ChurchDBTest"},
                "security": {"production_enabled": True},
            }), encoding="utf-8")
            with mock.patch("installed_beta_dataset.read_credential") as read:
                with self.assertRaisesRegex(BetaDatasetError, "Run Set Up ChurchManager Beta Test"):
                    prepare_test_configuration(path)
                read.assert_not_called()
