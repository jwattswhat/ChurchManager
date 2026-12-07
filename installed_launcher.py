"""Installed ChurchManager entry point with guarded first-run setup."""

from __future__ import annotations

import argparse
import json
import re
from churchmanager_mode import load_config
from configuration_paths import ensure_configuration, writable_directory
from installed_package_check import package_check


def error_chain(error):
    """Return each nested exception once without rendering its message."""
    chain = []
    current = error
    while current is not None and current not in chain:
        chain.append(current)
        current = current.__cause__ or current.__context__
    return chain


def save_test_startup_diagnostic(error):
    """Save only structured driver metadata, never raw exception text or secrets."""
    failures = []
    for item in error_chain(error):
        row = {"type": type(item).__name__}
        number = getattr(item, "errno", None)
        state = getattr(item, "sqlstate", None)
        if type(number) is int:
            row["error_code"] = number
        if isinstance(state, str) and re.fullmatch(r"[0-9A-Z]{5}", state):
            row["sqlstate"] = state
        message = str(item).casefold()
        if any(piece in message for piece in ("certificate", "ssl", "tls")):
            row["category"] = "tls"
        trace = item.__traceback__
        frames = []
        while trace is not None:
            frame = trace.tb_frame
            module = frame.f_globals.get("__name__", "")
            function = frame.f_code.co_name
            if re.fullmatch(r"[a-zA-Z0-9_.]{1,100}", module) and re.fullmatch(
                r"[a-zA-Z0-9_<>]{1,80}", function
            ):
                frames.append([module, function, trace.tb_lineno])
            trace = trace.tb_next
        if frames:
            row["frames"] = frames[-8:]
        failures.append(row)
    try:
        path = writable_directory("Diagnostics") / "Beta-Startup.json"
        path.write_text(json.dumps({"exceptions": failures}, indent=2) + "\n", encoding="utf-8")
    except OSError:
        return None
    return path


def database_startup_message(error):
    """Explain startup failures without inferring server state from client tools."""
    details = "\n".join(str(item) for item in error_chain(error)).casefold()
    if (
        "test mode is not configured with a test database host" in details
        or "test mode is not configured with a test database" in details
    ):
        return (
            "ChurchManager Beta Test has not been set up on this computer.\n\n"
            "Run Set Up ChurchManager Beta Test from the beta-test package, "
            "then try again."
        )
    database_failure = any(marker in details for marker in (
        "database connection could not be established",
        "can't connect to mysql server",
        "connection refused",
        "winerror 10061",
        "access denied for user",
        "auth_gssapi_client",
    ))
    if not database_failure:
        return None
    if "auth_gssapi_client" in details or "access denied for user" in details:
        return (
            "ChurchManager could not sign in to MariaDB. The saved database "
            "account or password does not match this MariaDB installation.\n\n"
            "Run ChurchManager Installation again to configure the local database."
        )
    if any(marker in details for marker in (
        "can't connect to mysql server", "connection refused", "winerror 10061",
    )):
        return (
            "ChurchManager could not reach MariaDB. Check that the server "
            "is running and that the configured address and port are correct."
        )
    return (
        "ChurchManager could not connect to the MariaDB database. Check the "
        "server and the database connection settings, then try again."
    )


def show_database_startup_message(message):
    """Display one nontechnical installed-startup database message."""

    import wx

    owns_application = wx.App.Get() is None
    application = wx.App(False) if owns_application else wx.App.Get()
    dialog = wx.Dialog(None, title="ChurchManager Database Connection")
    outer = wx.BoxSizer(wx.VERTICAL)
    text = wx.StaticText(dialog, label=message)
    text.Wrap(460)
    outer.Add(text, 0, wx.ALL | wx.EXPAND, 16)
    button = wx.Button(dialog, wx.ID_OK, "OK")
    outer.Add(button, 0, wx.ALIGN_RIGHT | wx.LEFT | wx.RIGHT | wx.BOTTOM, 16)
    dialog.SetSizerAndFit(outer)
    dialog.SetMinSize((520, dialog.GetSize().height))
    dialog.CentreOnScreen()
    dialog.ShowModal()
    dialog.Destroy()
    if owns_application:
        application.Destroy()


def setup_required(config=None):
    """Return whether the installed production connection is not configured."""

    config = config or load_config()
    values = config.get("database_settings", {})
    return not (
        config.get("security", {}).get("production_enabled")
        and str(values.get("user") or "").strip()
        and str(values.get("database") or "").strip()
    )


def main(argv=None):
    """Run protected setup when needed, then open ordinary ChurchManager."""

    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--setup", action="store_true")
    parser.add_argument("--package-check")
    known, remaining = parser.parse_known_args(argv)
    if known.package_check:
        return package_check(known.package_check)
    ensure_configuration()
    test_mode = "--test" in remaining
    if known.setup or (setup_required() and not test_mode):
        from installed_setup import main as run_setup
        run_setup()
    if setup_required() and not test_mode:
        return 0
    from cm import main as run_churchmanager
    try:
        return run_churchmanager(remaining)
    except Exception as error:
        message = database_startup_message(error)
        if message is None:
            raise
        if test_mode:
            save_test_startup_diagnostic(error)
        show_database_startup_message(message)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
