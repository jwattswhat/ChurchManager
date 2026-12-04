"""Installed entry point for the guarded fictional beta dataset utility."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

from configuration_paths import configuration_path, ensure_configuration
from credential_store import read_credential
from install_beta_test_dataset import BetaDatasetError, TARGET, install, load_manifest
from installed_package_check import package_check


LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


def prepare_test_configuration(path=None):
    """Validate the dedicated test connection without touching production."""
    path = ensure_configuration(path or configuration_path())
    config = json.loads(path.read_text(encoding="utf-8-sig"))
    testing = config.get("testing") or {}
    host = str(testing.get("host") or "").casefold()
    database = str(testing.get("database") or "")
    target = "ChurchManager/Test"
    if (
        config.get("security", {}).get("testing_enabled") is not True
        or host not in LOCAL_HOSTS
        or database.casefold() != TARGET.casefold()
        or testing.get("credential_target") != target
    ):
        raise BetaDatasetError(
            "Run Set Up ChurchManager Beta Test before installing the fictional data. "
            "The dataset requires the dedicated local ChurchDBTest connection."
        )
    username, _password = read_credential(target)
    if not username or username != testing.get("user"):
        raise BetaDatasetError(
            "The test credential does not match the ChurchDBTest configuration. "
            "Run Set Up ChurchManager Beta Test."
        )
    return path


def _resource_path(*parts):
    """Return one source-tree or packaged beta resource path."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base.joinpath(*parts)


def prepare_runtime_root(configuration):
    """Create the private working area used by packaged fixture services."""
    runtime = configuration.parent / "BetaDatasetRuntime"
    (runtime / "TestData").mkdir(parents=True, exist_ok=True)
    (runtime / "Documents").mkdir(parents=True, exist_ok=True)
    (runtime / "BackupDB").mkdir(parents=True, exist_ok=True)
    shutil.copy2(configuration, runtime / "churchmanager.json")
    for source_parts, destination in (
        (("TestData", "Reformation-Lutheran-Church-Test-Logo.png"),
         runtime / "TestData" / "Reformation-Lutheran-Church-Test-Logo.png"),
        (("Documents", "Sample Congregational Document.txt"),
         runtime / "Documents" / "Sample Congregational Document.txt"),
    ):
        source = _resource_path(*source_parts)
        if not source.is_file():
            raise BetaDatasetError(f"Packaged beta resource is missing: {source.name}")
        shutil.copy2(source, destination)
    return runtime


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package-check")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--confirm", default="")
    args = parser.parse_args(argv)
    if args.package_check:
        return package_check(args.package_check)
    manifest = load_manifest()
    if not args.apply or args.confirm != TARGET:
        raise BetaDatasetError("Beta installation requires --apply --confirm ChurchDBTest.")
    configuration = prepare_test_configuration()
    runtime = prepare_runtime_root(configuration)
    previous = os.environ.get("CHURCHMANAGER_BETA_RUNTIME_ROOT")
    os.environ["CHURCHMANAGER_BETA_RUNTIME_ROOT"] = str(runtime)
    try:
        install(manifest)
    finally:
        if previous is None:
            os.environ.pop("CHURCHMANAGER_BETA_RUNTIME_ROOT", None)
        else:
            os.environ["CHURCHMANAGER_BETA_RUNTIME_ROOT"] = previous
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
