# iOS Diagnostic & Cleanup Tool v2.0 - Step-by-Step Guide

Works with **iPhone** and **iPad** over USB.

## Prerequisites

### 1. Install Dependencies

```bash
# Core library (required)
brew install libimobiledevice

# App listing support (required for "List Installed Apps")
brew install ideviceinstaller
```

Verify installation:

```bash
ideviceinfo --version
ideviceinstaller --version
```

### 2. Connect Your iPhone or iPad

1. Plug your device into your Mac via **USB** (Lightning or USB-C cable)
2. **Unlock** the device
3. If prompted on the device, tap **"Trust This Computer"** and enter your passcode
4. If prompted on your Mac, click **"Trust"** in Finder

### 3. Verify the Connection

Run this in Terminal to confirm your Mac sees the device:

```bash
idevice_id -l
```

You should see a long alphanumeric string (your device's UDID). If nothing appears, check:
- Is the device unlocked?
- Did you tap "Trust"?
- Try a different USB cable or port

---

## Running the Tool

```bash
cd ~/macbook-diag-suite
python3 iphone_diag.py
```

The tool auto-detects whether an iPhone or iPad is connected and adjusts labels accordingly (iOS vs iPadOS, etc.).

---

## Menu Options Explained

### DIAGNOSTICS

#### 1. Full Diagnostics

Pulls and displays everything at once:
- Device name, model, device class (iPhone/iPad), OS version, serial number, UDID
- Battery level and charging status
- Storage breakdown (total, available, system, data)
- Installed provisioning profiles

#### 2. Battery Status

Shows current battery percentage with a visual bar and charging state. Also displays any extra battery metadata the device reports (cycle count, temperature, etc. when available).

#### 3. Storage Info

Breaks down storage into:
- **Total Storage** - full device capacity
- **Data Partition** - user-accessible space
- **Available Storage** - free space remaining
- **System Partition** - space used by iOS/iPadOS itself
- Shows a usage bar for quick visual reference

#### 4. Device Date & Time

Reads the device's current date/time and shows it alongside your Mac's time. Useful for checking if the device clock is out of sync.

#### 5. List Installed Apps

Lists all apps on the device, split into:
- **User Apps** - apps you installed from the App Store or sideloaded
- **System Apps** - built-in Apple apps

Shows bundle ID and app name for each. Requires `ideviceinstaller`.

#### 6. List Provisioning Profiles

Shows all installed provisioning profiles (used by developers for app signing). Displays name, UUID, and expiration date.

#### 7. Developer Mode Status

Checks whether Developer Mode is enabled on the device. On iOS 16+, Developer Mode is required for some features (screenshots, syslog, sideloading). The tool can attempt to enable it remotely, but you may need to confirm on the device and restart.

---

### CAPTURE

#### 8. Take Screenshot

Captures a screenshot from the device screen and saves it as a PNG to:

```
macbook-diag-suite/reports/screenshots/
```

The screenshot automatically opens in Preview. The device must be unlocked, and on iOS 17+ Developer Mode may need to be enabled.

#### 9. Live System Log (syslog)

Streams real-time system logs from the device for a configurable duration (5-300 seconds). Logs are saved to:

```
macbook-diag-suite/reports/syslogs/
```

The first 20 lines are displayed live in the terminal; the rest are saved to the file. Great for debugging:
- App crashes in real-time
- Network connection issues
- Bluetooth problems
- Background task behavior

Press Ctrl+C to stop early.

#### 10. Pull Crash Logs to Mac

Downloads all crash reports and diagnostic logs from your device to:

```
macbook-diag-suite/reports/crash_logs/
```

Logs are **copied** (not deleted from the device). Useful for post-mortem crash analysis.

#### 11. Backup Device

Creates a **full local backup** of the device to:

```
macbook-diag-suite/reports/backups/
```

This is equivalent to an iTunes/Finder backup. Can take several minutes depending on how much data is on the device. Do NOT disconnect during backup.

---

### TOOLS

#### 12. Spoof GPS Location

Sets a simulated GPS location on the device. Includes 6 preset cities:
- New York, London, Tokyo, Sydney, Paris, San Francisco

Or enter custom latitude/longitude coordinates. Select "Reset to real location" to restore actual GPS.

Useful for:
- Testing location-based apps
- Verifying geofencing behavior
- Testing regional content delivery

#### 13. Change Device Name

View the current device name and optionally rename it. This changes the name that appears in Finder, AirDrop, iCloud, and other services.

#### 14. Pairing Management

Manage the trust relationship between your Mac and the iOS device:
- **Validate** - check if the current pairing is still valid
- **Pair** - establish a new trust relationship
- **Unpair** - remove the trust (you'll need to re-pair next time)

---

### CLEANUP

#### 15. Clear Crash Logs from Device

Pulls crash logs from the device and **deletes them** afterward. Frees up storage and clears old diagnostic data.

**What gets removed:**
- App crash reports (.ips files)
- System diagnostic logs
- Panic reports
- JetsamEvent logs (memory pressure events)

**What does NOT get removed (iOS restriction):**
- Safari cache (clear via Settings > Safari > Clear History)
- App caches (clear per-app via Settings > General > iPhone/iPad Storage)
- Photos, messages, or any user data

#### 16. Remove All Provisioning Profiles

Removes all installed provisioning profiles from the device.

**Safe to do if:** you are not actively developing/sideloading apps. If you are, profiles can be re-installed from Xcode.

---

### REPORTS

#### 17. Save Diagnostic Report (JSON)

Exports a full diagnostic snapshot to a JSON file at:

```
macbook-diag-suite/reports/ios_diag_<DeviceName>_<timestamp>.json
```

Includes device info, battery data, and storage breakdown. Useful for record-keeping or comparing device state over time.

---

### DEVICE CONTROL

#### 18. Restart Device

Sends a restart command. The device will reboot. You'll need to unlock it and potentially re-trust afterward.

#### 19. Shutdown Device

Sends a shutdown command. The device will power off completely. You'll need to manually press the power button to turn it back on.

#### 20. Sleep Device

Puts the device to sleep (locks the screen). Equivalent to pressing the power button once.

#### 21. Enter Recovery Mode

**USE WITH CAUTION.** Puts the device into recovery mode (shows the connect-to-computer screen). This is typically only needed for:
- Firmware troubleshooting
- DFU restore scenarios
- Fixing boot loops

You will need Finder or iTunes to exit recovery mode or restore the device. Requires typing `RECOVERY` to confirm.

---

## Troubleshooting

### "No iOS device detected"

| Problem | Fix |
|---------|-----|
| Device is locked | Unlock it and try again |
| Never trusted this Mac | Unplug, replug, tap "Trust" on the device |
| Bad cable | Try a different USB cable |
| Bad port | Try a different USB port on your Mac |
| Pairing expired | Use menu option 14 (Pairing Management) or run `idevicepair pair` |

### "Could not read device info"

- Make sure the device is **unlocked** while the tool runs
- Try `idevicepair pair` to re-establish trust
- On iOS 16+, enable **Developer Mode** (Settings > Privacy & Security > Developer Mode) for full feature access

### Screenshot fails

- Device must be **unlocked** with the screen on
- iOS 17+ may require **Developer Mode** enabled
- Try taking a screenshot manually first to verify the device isn't in a restricted state

### App list is empty

- Make sure `ideviceinstaller` is installed: `brew install ideviceinstaller`
- Some managed/supervised devices may restrict app enumeration

### Syslog shows no output

- Device must be unlocked
- Try a shorter duration first (5-10 seconds)
- Generate some activity on the device while the log is streaming

### Backup takes very long

- This is normal for devices with lots of data (photos, apps)
- A 64GB device can take 15-30+ minutes
- Do NOT disconnect during backup

### Location spoof doesn't work

- Requires Developer Mode on iOS 16+
- Some apps have their own location validation that may override the spoof
- Use "Reset to real location" if the spoof gets stuck

### "Command not found"

```bash
# Install everything
brew install libimobiledevice ideviceinstaller
```

---

## What Can't This Tool Do?

Due to iOS sandboxing, this tool **cannot**:

- Clear Safari browsing data (do it in Settings > Safari)
- Delete app caches individually (do it in Settings > General > iPhone/iPad Storage > [App])
- Access photos, messages, or contacts
- Uninstall apps (use `ideviceinstaller -U <bundleid>` manually if needed)
- Modify system settings
- Read or write to app sandboxes
- Access Keychain data

These limitations are by design - iOS restricts USB access to protect user data.

---

## Files Created

| Path | Description |
|------|-------------|
| `reports/` | Root directory for all output |
| `reports/crash_logs/` | Pulled crash logs from the device |
| `reports/screenshots/` | Screenshots captured from the device |
| `reports/syslogs/` | System log captures |
| `reports/backups/` | Full device backups |
| `reports/ios_diag_*.json` | JSON diagnostic reports |
