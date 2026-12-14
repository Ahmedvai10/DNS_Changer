DNS CHANGER - Python Windows EXE
=================================

Files:
- dns_changer.py   Main application
- build.bat        Builds a single EXE using PyInstaller
- requirements.txt Dependency note

How to build:
1. Install Python 3.10+ on Windows.
2. Make sure "Add Python to PATH" is enabled.
3. Open this folder.
4. Double-click build.bat.
5. The finished EXE will be:
   dist\DNS-Changer.exe

The application automatically requests Administrator permission because
Windows DNS configuration requires elevated privileges.

Built-in presets:
- Cloudflare: 1.1.1.1 / 1.0.0.1
- Google: 8.8.8.8 / 8.8.4.4
- Quad9: 9.9.9.9 / 149.112.112.112
- AdGuard: 94.140.14.14 / 94.140.15.15
- OpenDNS: 208.67.222.222 / 208.67.220.220
- Custom

Reset returns the selected adapter to DHCP/automatic DNS.
