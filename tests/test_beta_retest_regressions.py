"""Regression checks for the fresh Windows beta installer findings."""

from pathlib import Path
import importlib.util
import json
import sys
from tempfile import TemporaryDirectory
from types import ModuleType
import unittest
from unittest.mock import patch

import installation_readiness as readiness
from install_beta_test_dataset import load_manifest


ROOT = Path(__file__).resolve().parents[1]


class AzureBetaRetestTests(unittest.TestCase):
    def test_registered_service_locates_tools_without_path(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp) / "nondefault" / "MariaDB" / "bin"
            folder.mkdir(parents=True)
            (folder / "mariadb.exe").touch()
            (folder / "mariadb-dump.exe").touch()
            with patch.object(readiness.shutil, "which", return_value=None), patch.object(
                readiness, "service_tool_directories", return_value=(folder,),
            ):
                self.assertEqual(readiness.find_mariadb_tool("mariadb.exe"), folder / "mariadb.exe")
                self.assertEqual(readiness.require_mariadb_dump_directory(), folder)

    def test_missing_dump_is_a_specific_pre_reset_error(self):
        with patch.object(readiness, "find_mariadb_tool", return_value=None):
            with self.assertRaisesRegex(FileNotFoundError, "MariaDB backup tool not found"):
                readiness.require_mariadb_dump_directory()

    def test_membership_precedes_connected_fixtures(self):
        stages = [stage["service"] for stage in load_manifest()["stages"]]
        self.assertLess(stages.index("reset_test_activity"), stages.index("seed_beta_membership"))
        self.assertLess(stages.index("seed_beta_membership"), stages.index("seed_nonaccounting_test_data"))

    def test_startup_diagnostic_has_code_and_category_but_not_raw_error(self):
        # Supply only the unrelated frozen entry point dependencies. The diagnostic
        # logic and its JSON write are the real implementation.
        mode = ModuleType("churchmanager_mode")
        mode.load_config = lambda: {}
        packaging = ModuleType("installed_package_check")
        packaging.package_check = lambda *_: 0
        spec = importlib.util.spec_from_file_location("launcher_for_diagnostic_test", ROOT / "installed_launcher.py")
        launcher = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"churchmanager_mode": mode, "installed_package_check": packaging}):
            spec.loader.exec_module(launcher)
        adapter = RuntimeError("TLS certificate failed; password=DO_NOT_INCLUDE")
        adapter.errno = 2026
        adapter.sqlstate = "HY000"
        startup = RuntimeError("The database connection could not be established.")
        startup.__cause__ = adapter
        with TemporaryDirectory() as temp, patch.object(launcher, "writable_directory", return_value=Path(temp)):
            path = launcher.save_test_startup_diagnostic(startup)
            payload = path.read_text()
        self.assertNotIn("DO_NOT_INCLUDE", payload)
        self.assertNotIn("certificate failed", payload)
        self.assertEqual(json.loads(payload)["exceptions"][1], {
            "type": "RuntimeError", "error_code": 2026, "sqlstate": "HY000", "category": "tls",
        })
        self.assertNotIn("not installed yet", launcher.database_startup_message(startup))
        try:
            raise FileNotFoundError(2, "Do not log this path", r"C:\private\DO_NOT_INCLUDE")
        except FileNotFoundError as missing:
            startup.__cause__ = missing
        with TemporaryDirectory() as temp, patch.object(launcher, "writable_directory", return_value=Path(temp)):
            payload = launcher.save_test_startup_diagnostic(startup).read_text()
        self.assertNotIn("DO_NOT_INCLUDE", payload)
        entry = json.loads(payload)["exceptions"][1]
        self.assertEqual(entry["error_code"], 2)
        self.assertEqual(entry["frames"][-1][1], self._testMethodName)
        self.assertIsInstance(entry["frames"][-1][2], int)


if __name__ == "__main__":
    unittest.main()
