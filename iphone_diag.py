#!/usr/bin/env python3
"""
iOS Diagnostic & Cleanup Tool v2.0
Comprehensive diagnostics, cleanup, and management for iPhone & iPad over USB.
Uses libimobiledevice + ideviceinstaller.
"""

import os
import sys
import json
import signal
import subprocess
import tempfile
import threading
from datetime import datetime

# ---------- UI deps (shared with macbook_diag.py) ----------
try:
    from pystyle import Colors, Colorate
except ImportError:
    class _C:
        pass
    Colors = _C()
    for k in (
        "white", "red", "green", "blue", "yellow", "cyan",
        "purple", "orange", "reset",
    ):
        setattr(Colors, k, "")

    class _Col:
        @staticmethod
        def Vertical(color, text, *_):
            return text
    Colorate = _Col()


# ---------- Constants ----------
VERSION = "2.0"
ROOT = os.path.abspath(os.path.dirname(__file__))
REPORT_DIR = os.path.join(ROOT, "reports")
CRASH_DUMP_DIR = os.path.join(REPORT_DIR, "crash_logs")
SCREENSHOT_DIR = os.path.join(REPORT_DIR, "screenshots")
BACKUP_DIR = os.path.join(REPORT_DIR, "backups")
SYSLOG_DIR = os.path.join(REPORT_DIR, "syslogs")

DIAG_KEYS = {
    "DeviceName":       "Device Name",
    "ProductType":      "Model Identifier",
    "DeviceClass":      "Device Class",
    "ProductVersion":   "iOS/iPadOS Version",
    "BuildVersion":     "Build",
    "SerialNumber":     "Serial Number",
    "UniqueDeviceID":   "UDID",
    "HardwareModel":    "Hardware Model",
    "CPUArchitecture":  "CPU Architecture",
    "WiFiAddress":      "Wi-Fi MAC",
    "BluetoothAddress": "Bluetooth MAC",
    "ModelNumber":      "Model Number",
    "RegionInfo":       "Region",
    "TimeZone":         "Time Zone",
    "ActivationState":  "Activation State",
    "PasswordProtected": "Passcode Set",
}

BATTERY_KEYS = {
    "BatteryCurrentCapacity": "Battery Level",
    "BatteryIsCharging":      "Charging",
}

DISK_KEYS = {
    "TotalDiskCapacity":       "Total Storage",
    "TotalDataCapacity":       "Data Partition",
    "TotalDataAvailable":      "Available Storage",
    "TotalSystemCapacity":     "System Partition",
    "TotalSystemAvailable":    "System Available",
    "AmountDataReserved":      "Reserved",
}


# ---------- Helpers ----------

def run(cmd: list[str], timeout: int = 15) -> tuple[int, str]:
    """Run a subprocess, return (returncode, stdout+stderr)."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout + r.stderr).strip()
    except FileNotFoundError:
        return 127, f"Command not found: {cmd[0]}"
    except subprocess.TimeoutExpired:
        return 1, "Command timed out"


def run_stream(cmd: list[str], callback, timeout: int = 30):
    """Run a subprocess and stream stdout lines to callback. Returns returncode."""
    try:
        proc = subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        deadline = threading.Timer(timeout, proc.kill)
        deadline.start()
        try:
            for line in proc.stdout:
                callback(line.rstrip())
        finally:
            deadline.cancel()
        proc.wait()
        return proc.returncode
    except FileNotFoundError:
        return 127


def cmd_exists(name: str) -> bool:
    """Check if a CLI command is available."""
    rc, _ = run(["which", name])
    return rc == 0


def fmt_bytes(n) -> str:
    """Format bytes to human-readable."""
    try:
        n = float(n)
    except (ValueError, TypeError):
        return str(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(n) < 1024:
            return f"{n:.2f} {unit}"
        n /= 1024
    return f"{n:.2f} PB"


def header(text: str) -> None:
    width = 56
    print()
    print(f"{'=' * width}")
    print(f"  {text}")
    print(f"{'=' * width}")


def ok(msg: str) -> None:
    print(f"  [+] {msg}")


def warn(msg: str) -> None:
    print(f"  [!] {msg}")


def info(msg: str) -> None:
    print(f"  [-] {msg}")


def fail(msg: str) -> None:
    print(f"  [X] {msg}")


def confirm(prompt: str) -> bool:
    return input(f"  {prompt} (y/n): ").strip().lower() == "y"


# ---------- Device detection ----------

def check_device() -> bool:
    """Return True if an iOS device is connected and paired."""
    rc, out = run(["idevice_id", "-l"])
    if rc != 0 or not out.strip():
        return False
    return True


def get_device_info() -> dict:
    """Pull all device info keys as a dict."""
    rc, out = run(["ideviceinfo"])
    if rc != 0:
        return {}
    result = {}
    for line in out.splitlines():
        if ":" in line:
            key, _, val = line.partition(":")
            result[key.strip()] = val.strip()
    return result


def detect_device_type(device_info: dict) -> str:
    """Return 'iPhone', 'iPad', or 'iOS Device' based on device info."""
    device_class = device_info.get("DeviceClass", "").lower()
    product_type = device_info.get("ProductType", "").lower()
    if "ipad" in device_class or "ipad" in product_type:
        return "iPad"
    if "iphone" in device_class or "iphone" in product_type:
        return "iPhone"
    return "iOS Device"


def get_os_label(device_info: dict) -> str:
    """Return 'iOS' or 'iPadOS' based on device type."""
    return "iPadOS" if detect_device_type(device_info) == "iPad" else "iOS"


# ---------- Info queries ----------

def query_domain(domain: str) -> dict:
    """Query a specific lockdown domain and return as dict."""
    rc, out = run(["ideviceinfo", "-q", domain])
    if rc != 0 or not out.strip():
        return {}
    result = {}
    for line in out.splitlines():
        if ":" in line:
            k, _, v = line.partition(":")
            result[k.strip()] = v.strip()
    return result


def get_battery_info(device_info: dict) -> dict:
    bat = query_domain("com.apple.mobile.battery")
    if bat:
        return bat
    return {k: device_info.get(k, "N/A") for k in BATTERY_KEYS}


def get_disk_info(device_info: dict) -> dict:
    disk = query_domain("com.apple.disk_usage")
    if disk:
        return disk
    return {k: device_info.get(k, "N/A") for k in DISK_KEYS}


# ---------- Display functions ----------

def show_device_info(device_info: dict) -> None:
    dev_type = detect_device_type(device_info)
    header(f"{dev_type.upper()} INFORMATION")
    for key, label in DIAG_KEYS.items():
        val = device_info.get(key, "N/A")
        if key == "ProductVersion":
            label = f"{get_os_label(device_info)} Version"
        info(f"{label:.<30} {val}")


def show_battery(device_info: dict) -> None:
    header("BATTERY STATUS")
    bat = get_battery_info(device_info)

    level = bat.get("BatteryCurrentCapacity", "N/A")
    charging = bat.get("BatteryIsCharging", "N/A")

    if level != "N/A":
        try:
            pct = int(level)
            bar_len = 20
            filled = int(pct / 100 * bar_len)
            bar = "#" * filled + "-" * (bar_len - filled)
            info(f"Battery Level.............. {pct}% [{bar}]")
        except ValueError:
            info(f"Battery Level.............. {level}")
    else:
        info(f"Battery Level.............. {level}")

    charge_str = "Yes" if str(charging).lower() in ("true", "1") else "No"
    info(f"Charging................... {charge_str}")

    for k, v in bat.items():
        if k not in ("BatteryCurrentCapacity", "BatteryIsCharging"):
            label = k.replace("Battery", "").replace("_", " ").strip()
            if label:
                info(f"{label:.<30} {v}")


def show_storage(device_info: dict) -> None:
    header("STORAGE")
    disk = get_disk_info(device_info)

    for key, label in DISK_KEYS.items():
        val = disk.get(key, "N/A")
        if val != "N/A":
            val = fmt_bytes(val)
        info(f"{label:.<30} {val}")

    total = disk.get("TotalDiskCapacity", "0")
    avail = disk.get("TotalDataAvailable", "0")
    try:
        t = int(total)
        a = int(avail)
        if t > 0:
            used_pct = int((t - a) / t * 100)
            bar_len = 30
            filled = int(used_pct / 100 * bar_len)
            bar = "#" * filled + "-" * (bar_len - filled)
            info(f"Usage...................... {used_pct}% [{bar}]")
    except (ValueError, TypeError):
        pass


def show_provisioning_profiles(device_info: dict) -> list[str]:
    header("PROVISIONING PROFILES")
    rc, out = run(["ideviceprovision", "list"], timeout=30)
    if rc != 0:
        warn("Could not list provisioning profiles")
        return []
    profiles = []
    current = {}
    for line in out.splitlines():
        line = line.strip()
        if line.startswith("UUID:"):
            current["uuid"] = line.split(":", 1)[1].strip()
        elif line.startswith("Name:"):
            current["name"] = line.split(":", 1)[1].strip()
        elif line.startswith("ExpirationDate:"):
            current["expires"] = line.split(":", 1)[1].strip()
            profiles.append(current)
            current = {}
    if not profiles:
        info("No provisioning profiles found")
    else:
        for i, p in enumerate(profiles, 1):
            info(f"{i}. {p.get('name', 'Unknown')} (expires: {p.get('expires', '?')})")
    return [p.get("uuid", "") for p in profiles]


# ---------- Screenshot ----------

def take_screenshot() -> str | None:
    """Capture a screenshot from the device. Returns file path or None."""
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(SCREENSHOT_DIR, f"screenshot_{timestamp}.png")
    rc, out = run(["idevicescreenshot", path], timeout=15)
    if rc == 0 and os.path.isfile(path):
        return path
    return None


# ---------- Syslog ----------

def stream_syslog(duration: int = 30) -> str | None:
    """Stream system log for `duration` seconds, save to file. Returns path."""
    os.makedirs(SYSLOG_DIR, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(SYSLOG_DIR, f"syslog_{timestamp}.log")

    info(f"Streaming syslog for {duration} seconds (Ctrl+C to stop early)...")
    info(f"Output: {path}")
    print()

    try:
        proc = subprocess.Popen(
            ["idevicesyslog"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
    except FileNotFoundError:
        fail("idevicesyslog not found")
        return None

    lines_captured = 0
    try:
        with open(path, "w") as f:
            deadline = threading.Timer(duration, proc.terminate)
            deadline.start()
            try:
                for line in proc.stdout:
                    f.write(line)
                    lines_captured += 1
                    # show a sample of lines to terminal
                    if lines_captured <= 20:
                        print(f"    {line.rstrip()}")
                    elif lines_captured == 21:
                        info("(showing first 20 lines, rest saved to file...)")
            except KeyboardInterrupt:
                proc.terminate()
            finally:
                deadline.cancel()
        proc.wait()
    except Exception as e:
        fail(f"Syslog error: {e}")
        return None

    if lines_captured > 0:
        return path
    return None


# ---------- App listing ----------

def list_installed_apps() -> None:
    """List all installed apps on the device."""
    header("INSTALLED APPS")

    if not cmd_exists("ideviceinstaller"):
        fail("ideviceinstaller not found. Install with: brew install ideviceinstaller")
        return

    info("Fetching app list (this may take a moment)...")

    # User apps
    rc_user, out_user = run(["ideviceinstaller", "-l", "-o", "list_user"], timeout=60)
    # System apps
    rc_sys, out_sys = run(["ideviceinstaller", "-l", "-o", "list_system"], timeout=60)

    user_apps = []
    system_apps = []

    if rc_user == 0 and out_user:
        for line in out_user.splitlines():
            line = line.strip()
            if line and not line.startswith("Total:") and not line.startswith("CFBundleIdentifier"):
                user_apps.append(line)

    if rc_sys == 0 and out_sys:
        for line in out_sys.splitlines():
            line = line.strip()
            if line and not line.startswith("Total:") and not line.startswith("CFBundleIdentifier"):
                system_apps.append(line)

    if user_apps:
        print()
        info(f"User Apps ({len(user_apps)}):")
        for app in sorted(user_apps):
            parts = app.split(",", 1)
            bundle_id = parts[0].strip() if parts else app
            name = parts[1].strip().strip('"') if len(parts) > 1 else ""
            if name:
                print(f"    {name:.<40} {bundle_id}")
            else:
                print(f"    {bundle_id}")

    if system_apps:
        print()
        info(f"System Apps ({len(system_apps)}):")
        for app in sorted(system_apps):
            parts = app.split(",", 1)
            bundle_id = parts[0].strip() if parts else app
            name = parts[1].strip().strip('"') if len(parts) > 1 else ""
            if name:
                print(f"    {name:.<40} {bundle_id}")
            else:
                print(f"    {bundle_id}")

    if not user_apps and not system_apps:
        warn("Could not retrieve app list")

    total = len(user_apps) + len(system_apps)
    if total > 0:
        print()
        ok(f"Total: {len(user_apps)} user + {len(system_apps)} system = {total} apps")


# ---------- Backup ----------

def backup_device(device_info: dict) -> str | None:
    """Trigger a full local backup. Returns backup path or None."""
    os.makedirs(BACKUP_DIR, exist_ok=True)
    dev_name = device_info.get("DeviceName", "device").replace(" ", "_")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = os.path.join(BACKUP_DIR, f"{dev_name}_{timestamp}")
    os.makedirs(backup_path, exist_ok=True)

    info("Starting device backup (this can take several minutes)...")
    info(f"Backup location: {backup_path}")
    info("Do NOT disconnect the device during backup.")
    print()

    rc, out = run(
        ["idevicebackup2", "backup", "--full", backup_path],
        timeout=1800,  # 30 minute timeout for large backups
    )

    if rc == 0:
        return backup_path
    else:
        fail(f"Backup failed: {out[:200]}")
        return None


# ---------- Date & Time ----------

def show_device_date() -> None:
    """Display the device's current date and time."""
    header("DEVICE DATE & TIME")
    rc, out = run(["idevicedate"])
    if rc == 0 and out:
        info(f"Device time: {out}")
        info(f"Mac time:    {datetime.now().strftime('%a %b %d %H:%M:%S %Z %Y')}")
    else:
        fail("Could not read device date")


# ---------- GPS Location Spoofing ----------

def spoof_location() -> None:
    """Set a fake GPS location on the device."""
    header("GPS LOCATION SPOOFING")
    warn("This sets a simulated location on the device.")
    warn("Useful for testing location-based apps.")
    print()

    presets = {
        "1": ("New York, USA",       "40.7128",   "-74.0060"),
        "2": ("London, UK",          "51.5074",   "-0.1278"),
        "3": ("Tokyo, Japan",        "35.6762",   "139.6503"),
        "4": ("Sydney, Australia",   "-33.8688",  "151.2093"),
        "5": ("Paris, France",       "48.8566",   "2.3522"),
        "6": ("San Francisco, USA",  "37.7749",   "-122.4194"),
    }

    info("Preset locations:")
    for k, (name, lat, lon) in presets.items():
        info(f"  {k}. {name} ({lat}, {lon})")
    info(f"  7. Custom coordinates")
    info(f"  8. Reset to real location")
    print()

    choice = input("  Select: ").strip()

    if choice == "8":
        rc, out = run(["idevicesetlocation", "reset"])
        if rc == 0:
            ok("Location reset to real GPS")
        else:
            fail(f"Failed to reset location: {out}")
        return

    if choice == "7":
        lat = input("  Latitude:  ").strip()
        lon = input("  Longitude: ").strip()
    elif choice in presets:
        name, lat, lon = presets[choice]
        info(f"Setting location to: {name}")
    else:
        warn("Invalid choice")
        return

    try:
        float(lat)
        float(lon)
    except ValueError:
        fail("Invalid coordinates")
        return

    rc, out = run(["idevicesetlocation", "--", lat, lon])
    if rc == 0:
        ok(f"Location set to: {lat}, {lon}")
        info("Open Maps on the device to verify")
    else:
        fail(f"Failed to set location: {out}")


# ---------- Developer Mode ----------

def check_developer_mode() -> None:
    """Check and manage Developer Mode status."""
    header("DEVELOPER MODE")
    rc, out = run(["idevicedevmodectl", "list"])
    if rc == 0:
        info(f"Status: {out}")
    else:
        # Try just checking via ideviceinfo
        rc2, out2 = run(["ideviceinfo", "-k", "DeveloperModeStatus"])
        if rc2 == 0 and out2:
            status = "Enabled" if out2.lower() == "true" else "Disabled"
            info(f"Developer Mode: {status}")
        else:
            info("Developer Mode: Could not determine status")

    print()
    info("To enable Developer Mode:")
    info("  1. On device: Settings > Privacy & Security > Developer Mode")
    info("  2. Toggle ON and restart the device")
    info("  3. After reboot, confirm when prompted")

    print()
    info("Or attempt to enable from Mac:")
    if confirm("Try to enable Developer Mode via USB?"):
        rc, out = run(["idevicedevmodectl", "enable"], timeout=30)
        if rc == 0:
            ok("Developer Mode enable request sent")
            info("Check the device - you may need to confirm and restart")
        else:
            warn(f"Could not enable remotely: {out[:150]}")
            info("Enable manually via Settings on the device")


# ---------- Pairing Management ----------

def manage_pairing() -> None:
    """Pair, unpair, or validate device trust."""
    header("PAIRING MANAGEMENT")

    info("1. Validate current pairing")
    info("2. Pair with this Mac")
    info("3. Unpair from this Mac")
    print()

    choice = input("  Select: ").strip()

    if choice == "1":
        rc, out = run(["idevicepair", "validate"])
        if rc == 0:
            ok(f"Pairing status: {out}")
        else:
            warn(f"Pairing issue: {out}")

    elif choice == "2":
        info("Make sure the device is unlocked...")
        info("You may need to tap 'Trust' on the device")
        rc, out = run(["idevicepair", "pair"], timeout=30)
        if rc == 0:
            ok(f"Pairing result: {out}")
        else:
            fail(f"Pairing failed: {out}")

    elif choice == "3":
        if confirm("Unpair this device from your Mac?"):
            rc, out = run(["idevicepair", "unpair"])
            if rc == 0:
                ok(f"Unpair result: {out}")
                info("You will need to re-pair and trust next time")
            else:
                fail(f"Unpair failed: {out}")
    else:
        warn("Invalid choice")


# ---------- Device Name ----------

def manage_device_name(device_info: dict) -> None:
    """Read or change the device name."""
    header("DEVICE NAME")
    rc, current = run(["idevicename"])
    if rc == 0:
        info(f"Current name: {current}")
    else:
        info(f"Current name: {device_info.get('DeviceName', 'Unknown')}")

    print()
    info("1. Keep current name")
    info("2. Change device name")
    print()

    choice = input("  Select: ").strip()
    if choice == "2":
        new_name = input("  New device name: ").strip()
        if not new_name:
            warn("Empty name, cancelled")
            return
        if confirm(f"Rename device to '{new_name}'?"):
            rc, out = run(["idevicename", new_name])
            if rc == 0:
                ok(f"Device renamed to: {new_name}")
            else:
                fail(f"Rename failed: {out}")


# ---------- Recovery Mode ----------

def enter_recovery_mode() -> None:
    """Put the device into recovery mode (dangerous!)."""
    header("RECOVERY MODE")
    warn("WARNING: This puts the device into recovery mode!")
    warn("The device will show the recovery screen (connect-to-computer icon).")
    warn("You will need iTunes/Finder to restore or exit recovery mode.")
    warn("This is typically only needed for firmware troubleshooting.")
    print()

    answer = input("  Type 'RECOVERY' to confirm (anything else to cancel): ").strip()
    if answer != "RECOVERY":
        info("Cancelled")
        return

    info("Sending recovery mode command...")
    rc, out = run(["ideviceenterrecovery", "--"], timeout=15)
    # ideviceenterrecovery needs the UDID
    if rc != 0:
        # try with UDID
        rc2, udid = run(["idevice_id", "-l"])
        if rc2 == 0 and udid.strip():
            first_udid = udid.strip().splitlines()[0]
            rc, out = run(["ideviceenterrecovery", first_udid], timeout=15)

    if rc == 0:
        ok("Device is entering recovery mode")
        info("Use Finder or iTunes to restore or exit recovery")
    else:
        fail(f"Failed: {out}")


# ---------- Shutdown ----------

def shutdown_device() -> bool:
    """Send shutdown command to device."""
    rc, _ = run(["idevicediagnostics", "shutdown"], timeout=30)
    return rc == 0


def sleep_device() -> bool:
    """Send sleep command to device."""
    rc, _ = run(["idevicediagnostics", "sleep"], timeout=30)
    return rc == 0


# ---------- Cleanup functions ----------

def pull_crash_logs() -> int:
    os.makedirs(CRASH_DUMP_DIR, exist_ok=True)
    rc, out = run(["idevicecrashreport", "-e", CRASH_DUMP_DIR], timeout=120)
    if rc != 0:
        return -1
    count = 0
    for root, dirs, files in os.walk(CRASH_DUMP_DIR):
        count += len(files)
    return count


def clear_crash_logs() -> bool:
    with tempfile.TemporaryDirectory() as tmp:
        rc, out = run(["idevicecrashreport", "-e", tmp], timeout=120)
        return rc == 0


def remove_provisioning_profiles(uuids: list[str]) -> int:
    removed = 0
    for uuid in uuids:
        if not uuid:
            continue
        rc, _ = run(["ideviceprovision", "remove", uuid])
        if rc == 0:
            removed += 1
    return removed


def restart_device() -> bool:
    rc, _ = run(["idevicediagnostics", "restart"], timeout=30)
    return rc == 0


# ---------- Report generation ----------

def save_report(device_info: dict) -> str:
    os.makedirs(REPORT_DIR, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dev_type = detect_device_type(device_info)
    name = device_info.get("DeviceName", dev_type).replace(" ", "_")
    path = os.path.join(REPORT_DIR, f"ios_diag_{name}_{timestamp}.json")

    report = {
        "generated": datetime.now().isoformat(),
        "tool_version": VERSION,
        "device_type": dev_type,
        "device": {DIAG_KEYS.get(k, k): v for k, v in device_info.items()
                    if k in DIAG_KEYS},
        "battery": get_battery_info(device_info),
        "storage": get_disk_info(device_info),
    }

    with open(path, "w") as f:
        json.dump(report, f, indent=2)
    return path


# ---------- Menu ----------

def print_banner() -> None:
    banner = r"""
  _ ___  ____    ____  _
 (_)__ \/ ___|  |  _ \(_) __ _  __ _
 | | / /\___ \  | | | | |/ _` |/ _` |
 | |/ /  ___) | | |_| | | (_| | (_| |
 |_|__| |____/  |____/|_|\__,_|\__, |
                                |___/
    """
    try:
        print(Colorate.Vertical(Colors.cyan, banner))
    except Exception:
        print(banner)
    print(f"  iOS Diagnostic & Cleanup Tool v{VERSION}")
    print(f"  iPhone & iPad | Part of macbook-diag-suite")
    print()


def menu() -> None:
    print_banner()

    if not check_device():
        fail("No iOS device detected. Make sure it is:")
        info("  1. Connected via USB (Lightning or USB-C)")
        info("  2. Unlocked")
        info("  3. Trusted (tap 'Trust This Computer' on the device)")
        print()
        info("Then run this script again.")
        sys.exit(1)

    device_info = get_device_info()
    if not device_info:
        fail("Could not read device info. Is the device unlocked and trusted?")
        sys.exit(1)

    dev_type = detect_device_type(device_info)
    dev_name = device_info.get("DeviceName", dev_type)
    os_label = get_os_label(device_info)
    os_ver = device_info.get("ProductVersion", "?")
    ok(f"{dev_type} detected!")
    ok(f"Connected to: {dev_name} ({os_label} {os_ver})")
    print()

    while True:
        print("  ┌──────────────────────────────────────────┐")
        print("  │            MAIN MENU                     │")
        print("  ├──────────────────────────────────────────┤")
        print("  │  DIAGNOSTICS                             │")
        print("  │   1.  Full Diagnostics                   │")
        print("  │   2.  Battery Status                     │")
        print("  │   3.  Storage Info                       │")
        print("  │   4.  Device Date & Time                 │")
        print("  │   5.  List Installed Apps                │")
        print("  │   6.  List Provisioning Profiles         │")
        print("  │   7.  Developer Mode Status              │")
        print("  │                                          │")
        print("  │  CAPTURE                                 │")
        print("  │   8.  Take Screenshot                    │")
        print("  │   9.  Live System Log (syslog)           │")
        print("  │  10.  Pull Crash Logs to Mac             │")
        print("  │  11.  Backup Device                      │")
        print("  │                                          │")
        print("  │  TOOLS                                   │")
        print("  │  12.  Spoof GPS Location                 │")
        print("  │  13.  Change Device Name                 │")
        print("  │  14.  Pairing Management                 │")
        print("  │                                          │")
        print("  │  CLEANUP                                 │")
        print("  │  15.  Clear Crash Logs from Device       │")
        print("  │  16.  Remove All Provisioning Profiles   │")
        print("  │                                          │")
        print("  │  REPORTS                                 │")
        print("  │  17.  Save Diagnostic Report (JSON)      │")
        print("  │                                          │")
        print("  │  DEVICE CONTROL                          │")
        print("  │  18.  Restart Device                     │")
        print("  │  19.  Shutdown Device                    │")
        print("  │  20.  Sleep Device                       │")
        print("  │  21.  Enter Recovery Mode                │")
        print("  │                                          │")
        print("  │   0.  Exit                               │")
        print("  └──────────────────────────────────────────┘")
        print()

        choice = input("  Select an option: ").strip()

        # -- DIAGNOSTICS --
        if choice == "1":
            show_device_info(device_info)
            show_battery(device_info)
            show_storage(device_info)
            show_provisioning_profiles(device_info)

        elif choice == "2":
            show_battery(device_info)

        elif choice == "3":
            show_storage(device_info)

        elif choice == "4":
            show_device_date()

        elif choice == "5":
            list_installed_apps()

        elif choice == "6":
            show_provisioning_profiles(device_info)

        elif choice == "7":
            check_developer_mode()

        # -- CAPTURE --
        elif choice == "8":
            header("SCREENSHOT")
            info("Capturing screenshot from device...")
            path = take_screenshot()
            if path:
                ok(f"Screenshot saved: {path}")
                info("Opening in Preview...")
                subprocess.Popen(["open", path])
            else:
                fail("Failed to take screenshot")
                info("Make sure the device is unlocked and Developer Mode may be required on iOS 17+")

        elif choice == "9":
            header("LIVE SYSTEM LOG")
            info("This streams real-time logs from the device.")
            info("Useful for debugging app crashes, network issues, etc.")
            print()
            try:
                dur = int(input("  Duration in seconds (default 30): ").strip() or "30")
            except ValueError:
                dur = 30
            dur = max(5, min(dur, 300))
            path = stream_syslog(duration=dur)
            if path:
                ok(f"Syslog saved: {path}")
                ok(f"File size: {fmt_bytes(os.path.getsize(path))}")
            else:
                fail("No syslog data captured")

        elif choice == "10":
            header("PULL CRASH LOGS")
            info("Pulling crash logs from device...")
            count = pull_crash_logs()
            if count < 0:
                fail("Failed to pull crash logs")
            elif count == 0:
                info("No crash logs on device")
            else:
                ok(f"Pulled {count} crash log(s) to: {CRASH_DUMP_DIR}")

        elif choice == "11":
            header("DEVICE BACKUP")
            warn("This creates a FULL local backup of the device.")
            warn("This can take a long time and use significant disk space.")
            info(f"Backup will be saved to: {BACKUP_DIR}")
            print()
            if confirm("Start full backup?"):
                path = backup_device(device_info)
                if path:
                    ok(f"Backup completed: {path}")
                else:
                    fail("Backup failed")
            else:
                info("Cancelled")

        # -- TOOLS --
        elif choice == "12":
            spoof_location()

        elif choice == "13":
            manage_device_name(device_info)

        elif choice == "14":
            manage_pairing()

        # -- CLEANUP --
        elif choice == "15":
            header("CLEANUP: CLEAR CRASH LOGS")
            if confirm("Clear all crash logs from device?"):
                info("Clearing crash logs...")
                if clear_crash_logs():
                    ok("Crash logs cleared from device")
                else:
                    fail("Failed to clear crash logs")
            else:
                info("Cancelled")

        elif choice == "16":
            header("CLEANUP: REMOVE PROVISIONING PROFILES")
            uuids = []
            rc, out = run(["ideviceprovision", "list"], timeout=30)
            if rc == 0:
                for line in out.splitlines():
                    if line.strip().startswith("UUID:"):
                        uuids.append(line.split(":", 1)[1].strip())
            if not uuids:
                info("No provisioning profiles to remove")
            else:
                info(f"Found {len(uuids)} profile(s)")
                if confirm("Remove all provisioning profiles?"):
                    removed = remove_provisioning_profiles(uuids)
                    ok(f"Removed {removed}/{len(uuids)} profile(s)")
                else:
                    info("Cancelled")

        # -- REPORTS --
        elif choice == "17":
            header("SAVE REPORT")
            path = save_report(device_info)
            ok(f"Report saved to: {path}")

        # -- DEVICE CONTROL --
        elif choice == "18":
            header("RESTART DEVICE")
            if confirm(f"Restart the connected {dev_type}?"):
                info("Sending restart command...")
                if restart_device():
                    ok("Restart command sent. Device will reboot shortly.")
                else:
                    fail("Failed to send restart command")
            else:
                info("Cancelled")

        elif choice == "19":
            header("SHUTDOWN DEVICE")
            if confirm(f"Shut down the connected {dev_type}?"):
                info("Sending shutdown command...")
                if shutdown_device():
                    ok("Shutdown command sent.")
                else:
                    fail("Failed to send shutdown command")
            else:
                info("Cancelled")

        elif choice == "20":
            header("SLEEP DEVICE")
            info("Sending sleep command...")
            if sleep_device():
                ok("Device is going to sleep")
            else:
                fail("Failed to send sleep command")

        elif choice == "21":
            enter_recovery_mode()

        elif choice == "0":
            print()
            info("Goodbye!")
            sys.exit(0)

        else:
            warn("Invalid choice")

        print()


if __name__ == "__main__":
    menu()
