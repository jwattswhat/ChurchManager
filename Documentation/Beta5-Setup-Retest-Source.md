# Source for the Beta 5 Windows setup retest
This tag contains the ChurchManager source and build scripts used for the installer in the setup retest. The ZIP combines the MSI with the beta launchers, the fictional-data manifest, and a short README.
- Bundled JSForm source: https://github.com/jwattswhat/JSForm/tree/57b418af9df25b9c9f5d8a6fc0a1473e5f058894
- Build entry point: build_windows_release.py. Use standard x64 CPython 3.12.16, install requirements-runtime.txt and requirements-build.txt, and put the pinned JSForm checkout beside ChurchManager and on PYTHONPATH.
- The Windows packaging run used .NET SDK 8.0.424, WiX 5.0.2, and the official Microsoft Visual C++ runtime. The packaging script expects .NET and WiX in .tools.
- Installer SHA-256: d77631881702bcd24a54361bc450a0f5c4636f8e9c01822eeabe6d4ba8881c02.
- Tested ZIP SHA-256: 0d2aa39d02a2c222aa9af85ca66979e3447448fa9b1724e6ca0b26b20d65dcdb.
