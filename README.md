# ChurchManager

![ChurchManager - Local-first church administration for Windows](assets/brand/ChurchManager-logo-horizontal.svg)

**Local-first church administration for Windows.**

ChurchManager is a Windows desktop application for the administrative, worship,
membership, attendance, reporting, and fund-accounting work of a congregation.
It is written in Python, uses wxPython, stores data in MariaDB, and uses the
separately licensed JSForm framework for JSON-defined screens and reports.

## Project status

The authoritative development version is in
[`churchmanager_version.py`](churchmanager_version.py). ChurchManager is under
active beta testing. There is no production release. The [Windows beta test kit](https://jwattswhat.github.io/ChurchManager/#availability) is for a dedicated test machine using fictional data only. Follow the included README and use the beta setup and launch scripts, which target the separate `ChurchDBTest` database. Do not use live congregation data or install over a live ChurchManager installation.

This repository is a self-contained ChurchManager application. Runtime files,
configuration, database structures, tests, and launchers must remain within its
documented application and JSForm boundaries.

## Capabilities

- Congregations, families, people, contacts, private-directory controls, and duplicate review
- Worship services, orders of service, propers, hymns, sermons, and checklists
- Participant roles, scheduling, required positions, and notifications
- Attendance events, members, Communion, visitors, and follow-up reports
- Prayers and announcements with natural-language weekly schedules
- Congregational documents, non-financial journal entries, assets, projects,
  scheduling, events, and external-calendar publication
- Groups, meeting attendance, pastoral follow-ups, and protected restricted notes
- Confidential giving, envelopes, statements, imports, corrections, and acknowledgments
- User accounts, roles, permissions, auditing, and support diagnostics
- Fund accounting, bank import and reconciliation, budgets, and year-end close
- Visual screen and report customization built on JSForm
- Protected database backup and restore

## Development setup

ChurchManager uses a project-owned `.runtime-venv` and a local MariaDB test
database. Install the packages in [`requirements-runtime.txt`](requirements-runtime.txt)
into a fresh environment. Database structure is advanced by the ordered,
checksum-protected migrations in [`migrations`](migrations/README.md).

Start the development application with `ChurchManager-Test.pyw`. It uses
`pythonw.exe`, so the login and application open without a console window.
`ChurchManager-Test.bat` remains available when a developer specifically needs
to see terminal diagnostics.

Never put passwords on a command line or in configuration committed to Git.
ChurchManager passes the configured Windows Credential Manager target to JSForm,
which retrieves the database secret only when opening the connection. Runtime
settings and child-process arguments remain password-free.

## Tests

Run the safe application suite from this directory:

```powershell
python run_churchmanager_tests.py
```

The default suite does not connect to a database, open the GUI, send messages,
or write operational data. See [`tests/README.md`](tests/README.md) for optional
read-only database checks and manual verification boundaries.

## Documentation map

- [User Guide source](Documentation/ChurchManager.UserGuide.md) - the application
  opens the maintained PDF edition from **Help - User Guide** on the main menu.
- [Installation, upgrade, and beta release specification](Documentation/ChurchManager.InstallationRelease.Specification.md)
- [Application guide](Documentation/ChurchManager.Application.md)
- [Architecture](Documentation/ARCHITECTURE.md)
- [Development guide](Documentation/DEVELOPMENT.md)
- [Database inventory](Documentation/DATABASE_STRUCTURE_INVENTORY.md)
- [Screen inventory](Documentation/SCREEN_INVENTORY.md)
- [LimeReports retirement](Documentation/ChurchManager.LimeReports.Retirement.md)
- [Migrations](migrations/README.md)
- [Versioning](Documentation/VERSIONING.md)
- [Public website specification](Documentation/ChurchManager.Website.Specification.md)
- [Parochial school subsystem specification](Documentation/ChurchManager.ParochialSchool.Specification.md)
- [Member web portal specification](Documentation/ChurchManager.MemberPortal.Specification.md)
- [Visual identity specification](Documentation/ChurchManager.VisualIdentity.Specification.md)
- [Contributing](CONTRIBUTING.md)
- [Security](SECURITY.md)
- [Support](SUPPORT.md)
- [Specifications](Documentation/)

## Privacy

ChurchManager can contain personal contact information, attendance, pastoral
notes, financial records, credentials, and generated directories. Use fictional
or explicitly isolated data for development. Dumps, reports, support packages,
and logs must be treated as confidential until reviewed and redacted.

## License

Copyright (C) 2026 Rev. Jonathan C. Watt.

ChurchManager is licensed under the GNU General Public License v3.0 or later.
See [`LICENSE`](LICENSE). JSForm remains a separate LGPL-3.0-or-later dependency.
