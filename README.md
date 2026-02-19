# macbook-diag-suite

A collection of hardware diagnostic and system health tools for Apple devices.

## Tools

### MacBook Diagnostics (`macbook_diag.py`)

Comprehensive macOS hardware testing suite. Runs display, keyboard, trackpad, webcam, microphone, and speaker tests via interactive HTML pages, plus system info checks.

```bash
python3 macbook_diag.py
```

### iOS Diagnostics (`iphone_diag.py`)

Full-featured diagnostic, cleanup, and management tool for **iPhone & iPad** over USB.

```bash
python3 iphone_diag.py
```

**Diagnostics:**
- Device info (model, device class, iOS/iPadOS version, serial, UDID)
- Battery status with visual indicator
- Storage breakdown and usage bar
- Device date & time check
- List all installed apps (user + system)
- Provisioning profile listing
- Developer Mode status check

**Capture:**
- Take device screenshots (saved as PNG)
- Live system log streaming (syslog)
- Pull crash logs to Mac
- Full device backup

**Tools:**
- GPS location spoofing (6 presets + custom coordinates)
- Device rename
- Pairing management (pair/unpair/validate)

**Cleanup:**
- Clear crash logs and temp data from device
- Remove all provisioning profiles

**Device Control:**
- Restart, shutdown, sleep
- Enter recovery mode

**Reports:**
- Export full diagnostic snapshot as JSON

See [IPHONE_DIAG_GUIDE.md](IPHONE_DIAG_GUIDE.md) for the full walkthrough.

## Dependencies

### System (Homebrew)

```bash
# Required for iOS diagnostics
brew install libimobiledevice

# Required for app listing feature
brew install ideviceinstaller
```

### Python (optional, for colored output)

```bash
pip3 install pystyle
```

Both tools work without `pystyle` - output will just be uncolored.

## Quick Start

```bash
# Clone the repo
git clone https://github.com/CamoRageaholic1/macbook-diag-suite.git
cd macbook-diag-suite

# Install dependencies
brew install libimobiledevice ideviceinstaller

# Run MacBook diagnostics
python3 macbook_diag.py

# Connect iPhone or iPad via USB, then:
python3 iphone_diag.py
```

## Project Structure

```
macbook-diag-suite/
├── macbook_diag.py          # MacBook diagnostic suite
├── iphone_diag.py           # iOS diagnostic & cleanup tool (iPhone + iPad)
├── html_tests/              # Browser-based hardware test pages
│   ├── display_tester.html
│   ├── keyboard_tester.html
│   ├── trackpad_tester.html
│   ├── webcam_tester.html
│   ├── microphone_tester.html
│   └── speaker_tester.html
├── reports/                 # Generated output (gitignored)
│   ├── crash_logs/          # Pulled crash logs
│   ├── screenshots/         # Device screenshots
│   ├── syslogs/             # System log captures
│   ├── backups/             # Full device backups
│   └── ios_diag_*.json      # Diagnostic reports
├── IPHONE_DIAG_GUIDE.md     # Step-by-step iOS tool guide
└── README.md
```

## iOS Tool - Important Notes

- Works with both **iPhone** and **iPad** (auto-detected)
- Device must be **unlocked** and **trusted** with your Mac
- iOS 16+ requires **Developer Mode** enabled for some features (screenshots, syslog)
- iOS restricts what can be accessed over USB - the tool cannot clear Safari cache, app data, or access personal data
- See the [guide](IPHONE_DIAG_GUIDE.md) for troubleshooting connection issues
