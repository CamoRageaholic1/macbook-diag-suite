#!/usr/bin/env python3
# pyright: reportMissingImports=false, reportGeneralTypeIssues=false, reportAttributeAccessIssue=false
"""
MacBook Diagnostic Suite v1.0
A comprehensive macOS hardware testing and system diagnostic tool.
"""

import os
import sys
import re
import json
import time
import glob
import shutil
import plistlib
import webbrowser
import subprocess
import platform
from pathlib import Path
from typing import Optional, List, Dict

# ---------- UI deps ----------
try:
    from pystyle import Colors, Colorate  # type: ignore[reportMissingImports]
except ImportError:
    class _C:
        pass
    Colors = _C()
    for k in (
        "white", "black", "red", "green", "blue", "yellow", "purple",
        "cyan", "orange", "pink", "turquoise", "light_gray", "dark_gray",
        "gray", "light_red", "light_green", "light_blue", "dark_red",
        "dark_green", "dark_blue", "reset",
    ):
        setattr(Colors, k, "")
    class _Col:
        @staticmethod
        def Vertical(color, text, *_):
            return text
    Colorate = _Col()

# ---------- Constants ----------
ROOT = os.path.abspath(os.path.dirname(__file__))
HTML_DIR = os.path.join(ROOT, "html_tests")
THEME_JSON = os.path.join(ROOT, "theme.json")
STATE_JSON = os.path.join(ROOT, "state.json")
VERSION = "1.0"

SINGLE_COLORS = [
    "white", "black", "red", "green", "blue", "yellow", "purple",
    "cyan", "orange", "pink", "turquoise", "light_gray", "dark_gray",
    "gray", "light_red", "light_green", "light_blue", "dark_red",
    "dark_green", "dark_blue",
]

# ---------- ANSI helpers (always available, independent of pystyle) ----------
class _ANSI:
    RESET  = "\033[0m"
    BOLD   = "\033[1m"
    DIM    = "\033[2m"
    RED    = "\033[91m"
    GREEN  = "\033[92m"
    YELLOW = "\033[93m"
    BLUE   = "\033[94m"
    CYAN   = "\033[96m"
    WHITE  = "\033[97m"

A = _ANSI()

# ---------- Utility functions ----------
def clear_screen():
    subprocess.run(["clear"])

def run_cmd(cmd: list, timeout: int = 30) -> str:
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return result.stdout
    except Exception:
        return ""

def run_shell(cmd: str, timeout: int = 30) -> str:
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
        return result.stdout
    except Exception:
        return ""

def have(cmd: str) -> bool:
    return shutil.which(cmd) is not None

def open_html(filename: str):
    path = os.path.join(HTML_DIR, filename)
    if os.path.exists(path):
        webbrowser.open(f"file://{path}")
        print(f"\n{A.GREEN}  Opened {filename} in your browser.{A.RESET}")
    else:
        print(f"\n{A.RED}  [!] File not found: {path}{A.RESET}")

def parse_ioreg(output: str, key: str) -> str:
    # Match "Key" = value patterns in ioreg output
    # Values can be integers, strings in quotes, Yes/No, or other types
    match = re.search(rf'"{key}"\s*=\s*(".*?"|Yes|No|\d+)', output)
    if match:
        val = match.group(1).strip().strip('"')
        return val
    return ""

def parse_profiler(output: str, key: str) -> str:
    match = re.search(rf'{key}:\s*(.+)', output)
    return match.group(1).strip() if match else ""

def fmt_bytes(n: float) -> str:
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if abs(n) < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} PB"

def print_section(title: str):
    w = 60
    print(f"\n{A.CYAN}{A.BOLD}{'═' * w}")
    print(f"  {title}")
    print(f"{'═' * w}{A.RESET}")

def print_row(label: str, value: str, lw: int = 28):
    print(f"  {A.WHITE}{label:<{lw}}{A.RESET} {value}")

def print_status(label: str, value: str, good: bool, lw: int = 28):
    color = A.GREEN if good else A.RED
    sym = "✓" if good else "✗"
    print(f"  {A.WHITE}{label:<{lw}}{A.RESET} {color}[{sym}] {value}{A.RESET}")

def print_divider():
    print(f"  {A.DIM}{'─' * 56}{A.RESET}")

def press_enter():
    input(f"\n{A.DIM}  Press Enter to return to menu...{A.RESET}")

# ---------- Theme management ----------
def load_theme() -> str:
    try:
        with open(THEME_JSON, "r") as f:
            return json.load(f).get("theme", "cyan")
    except (FileNotFoundError, json.JSONDecodeError):
        return "cyan"

def save_theme(theme: str):
    with open(THEME_JSON, "w") as f:
        json.dump({"theme": theme}, f)

# ---------- State management ----------
def save_state(results: dict):
    from datetime import datetime
    data = {
        "last_run": datetime.now().isoformat(),
        "results": results,
    }
    with open(STATE_JSON, "w") as f:
        json.dump(data, f, indent=2)

# ═══════════════════════════════════════════════════════════════
# TERMINAL DIAGNOSTICS
# ═══════════════════════════════════════════════════════════════

def diag_battery():
    print_section("Battery Health Report")
    ioreg = run_cmd(["ioreg", "-rn", "AppleSmartBattery"])
    profiler = run_cmd(["system_profiler", "SPPowerDataType"])

    if not ioreg:
        print(f"  {A.RED}[!] Could not read battery data.{A.RESET}")
        return {"status": "error"}

    # Parse values
    current = int(parse_ioreg(ioreg, "CurrentCapacity") or "0")
    max_cap = int(parse_ioreg(ioreg, "MaxCapacity") or "100")
    design = int(parse_ioreg(ioreg, "DesignCapacity") or "0")
    nominal = int(parse_ioreg(ioreg, "NominalChargeCapacity") or "0")
    cycles = int(parse_ioreg(ioreg, "CycleCount") or "0")
    charging = parse_ioreg(ioreg, "IsCharging")
    external = parse_ioreg(ioreg, "ExternalConnected")
    fully = parse_ioreg(ioreg, "FullyCharged")
    temp_raw = int(parse_ioreg(ioreg, "Temperature") or "0")
    voltage_raw = int(parse_ioreg(ioreg, "AppleRawBatteryVoltage") or "0")
    time_remain = int(parse_ioreg(ioreg, "TimeRemaining") or "0")
    amperage_raw = parse_ioreg(ioreg, "InstantAmperage")

    temp_c = temp_raw / 100
    temp_f = temp_c * 9 / 5 + 32
    voltage = voltage_raw / 1000
    health_pct = round(max_cap) if max_cap <= 100 else round((nominal / design) * 100) if design else 0
    charge_pct = current

    # Amperage handling (unsigned 64-bit overflow)
    try:
        amp = int(amperage_raw)
        if amp > 2**63:
            amp = amp - 2**64
    except (ValueError, TypeError):
        amp = 0

    # Status
    if charging == "Yes":
        status = "Charging"
    elif fully == "Yes":
        status = "Fully Charged"
    else:
        status = "Discharging"

    # Time remaining
    if time_remain > 0 and status == "Discharging":
        hours = time_remain // 60
        mins = time_remain % 60
        time_str = f"{hours}:{mins:02d}"
    else:
        time_str = "N/A"

    # Condition from system_profiler
    condition = parse_profiler(profiler, "Condition") or "Unknown"

    print_row("Status", status)
    print_row("Charge Level", f"{charge_pct}%")
    print_row("Time Remaining", time_str)
    print_row("Plugged In", "Yes" if external == "Yes" else "No")
    print_row("Fully Charged", "Yes" if fully == "Yes" else "No")
    print_divider()
    print_status("Health Condition", condition, condition == "Normal")
    print_status("Maximum Capacity", f"{health_pct}%", health_pct >= 80)
    if cycles > 0:
        cycle_good = cycles < 800
        print_status("Cycle Count", f"{cycles} / 1000", cycle_good)
    print_divider()
    if design > 0:
        print_row("Design Capacity", f"{design} mAh")
    if nominal > 0:
        ratio = round((nominal / design) * 100, 1) if design else 0
        print_row("Current Max Capacity", f"{nominal} mAh ({ratio}% of design)")
    print_row("Voltage", f"{voltage:.3f} V")
    print_row("Amperage", f"{amp} mA")
    if temp_c > 0:
        temp_good = temp_c < 35
        print_status("Temperature", f"{temp_c:.1f}°C / {temp_f:.1f}°F", temp_good)

    return {"status": "ok", "capacity": health_pct, "cycles": cycles, "condition": condition}


def diag_disk():
    print_section("Disk Health Check")
    diskutil = run_cmd(["diskutil", "info", "disk0"])
    df_out = run_shell("df -h /")
    profiler = run_cmd(["system_profiler", "SPStorageDataType"])

    # Parse diskutil
    smart = parse_profiler(diskutil, "SMART Status") or "Unknown"
    model = parse_profiler(diskutil, "Device / Media Name") or "Unknown"
    disk_size = parse_profiler(diskutil, "Disk Size") or "Unknown"
    solid = parse_profiler(diskutil, "Solid State") or "Unknown"
    protocol = parse_profiler(diskutil, "Protocol") or "Unknown"

    print_row("Drive Model", model)
    print_row("Type", f"{'SSD' if solid == 'Yes' else 'HDD'} (Internal)")
    print_row("Protocol", protocol)
    print_status("SMART Status", smart, "Verified" in smart)
    print_divider()

    # Parse df for root
    lines = df_out.strip().split("\n")
    if len(lines) >= 2:
        parts = lines[1].split()
        if len(parts) >= 5:
            print_row("Total Capacity", parts[1])
            print_row("Used", f"{parts[2]} ({parts[4]})")
            print_row("Available", parts[3])

    # File system from profiler
    fs = parse_profiler(profiler, "File System") or "Unknown"
    print_row("File System", fs)
    print_divider()

    # Directory sizes
    print(f"  {A.WHITE}Directory Sizes:{A.RESET}")
    dirs = ["~/Library/Caches", "~/Downloads", "~/Desktop", "~/Documents"]
    for d in dirs:
        expanded = os.path.expanduser(d)
        if os.path.isdir(expanded):
            size = run_shell(f"du -sh '{expanded}' 2>/dev/null", timeout=10).strip()
            if size:
                sz = size.split("\t")[0] if "\t" in size else size.split()[0]
                print_row(f"  {d}", sz)

    free_pct_str = "0"
    if len(lines) >= 2:
        parts = lines[1].split()
        if len(parts) >= 5:
            free_pct_str = parts[4].replace("%", "")
    free_pct = 100 - int(free_pct_str) if free_pct_str.isdigit() else 0

    return {"status": "ok", "smart": smart, "free_pct": free_pct}


def _get_wifi_name() -> str:
    """Get WiFi network name, trying multiple methods for macOS compatibility."""
    # Method 1: networksetup (works on older macOS)
    wifi = run_shell("networksetup -getairportnetwork en0 2>/dev/null").strip()
    if ": " in wifi:
        name = wifi.split(": ", 1)[1]
        if name and "not associated" not in name.lower():
            return name
    # Method 2: system_profiler (reliable on macOS 15+)
    airport = run_cmd(["system_profiler", "SPAirPortDataType"], timeout=10)
    match = re.search(r'Current Network Information:\s*\n\s*(.+?):', airport)
    if match:
        return match.group(1).strip()
    return "Not connected"


def _dns_resolve_ms(host: str = "google.com") -> Optional[float]:
    """Measure DNS resolution time in milliseconds using Python sockets."""
    import socket
    try:
        t = time.time()
        socket.getaddrinfo(host, 80)
        return (time.time() - t) * 1000
    except Exception:
        return None


def _get_active_interfaces() -> List[Dict]:
    """Parse ifconfig to find all active network interfaces with IP, speed, and MAC."""
    ifconfig = run_cmd(["ifconfig", "-a"], timeout=10)
    # Build a map of hardware port names → device names from networksetup
    ports = run_cmd(["networksetup", "-listallhardwareports"])
    port_map: Dict[str, str] = {}  # device → friendly name
    current_port = ""
    for line in ports.split("\n"):
        if "Hardware Port:" in line:
            current_port = line.split("Hardware Port: ")[1].strip()
        elif "Device:" in line:
            dev = line.split("Device: ")[1].strip()
            port_map[dev] = current_port

    interfaces: List[Dict] = []
    current_iface = ""
    iface_data: Dict = {}

    for line in ifconfig.split("\n"):
        # New interface header
        iface_match = re.match(r'^(\w+):\s+flags=', line)
        if iface_match:
            # Save previous if it was active with an IP
            if current_iface and iface_data.get("ip") and iface_data.get("active"):
                interfaces.append(iface_data)
            current_iface = iface_match.group(1)
            iface_data = {
                "device": current_iface,
                "name": port_map.get(current_iface, current_iface),
                "ip": "",
                "mac": "",
                "media": "",
                "active": False,
            }
        elif current_iface:
            line_s = line.strip()
            if line_s.startswith("inet "):
                ip_match = re.search(r'inet ([\d.]+)', line_s)
                mask_match = re.search(r'netmask (0x[0-9a-f]+)', line_s)
                if ip_match:
                    ip = ip_match.group(1)
                    # Skip loopback
                    if not ip.startswith("127."):
                        iface_data["ip"] = ip
                        if mask_match:
                            iface_data["netmask"] = mask_match.group(1)
            elif line_s.startswith("ether "):
                iface_data["mac"] = line_s.split("ether ")[1].split()[0]
            elif line_s.startswith("media:"):
                iface_data["media"] = line_s.split("media: ")[1] if "media: " in line_s else ""
            elif line_s.startswith("status: active"):
                iface_data["active"] = True

    # Don't forget the last interface
    if current_iface and iface_data.get("ip") and iface_data.get("active"):
        interfaces.append(iface_data)

    return interfaces


def _parse_link_speed(media: str) -> str:
    """Extract human-readable link speed from ifconfig media string."""
    if not media:
        return "Unknown"
    if "10Gbase" in media:
        return "10 Gbps"
    if "5000Base" in media or "5Gbase" in media:
        return "5 Gbps"
    if "2500Base" in media:
        return "2.5 Gbps"
    if "1000base" in media.lower():
        return "1 Gbps"
    if "100base" in media.lower():
        return "100 Mbps"
    if "10base" in media.lower():
        return "10 Mbps"
    if "autoselect" in media.lower() and "none" not in media.lower():
        # WiFi or auto-negotiated without explicit speed
        return "Auto"
    return media[:30]


def diag_network():
    print_section("Network Diagnostics")

    # ── Active Interfaces ──
    print(f"  {A.DIM}Scanning interfaces...{A.RESET}", end="\r")
    ifaces = _get_active_interfaces()
    wifi_name = _get_wifi_name()

    # Public IP
    print(f"  {A.DIM}Fetching public IP...{A.RESET}", end="\r")
    public_ip = run_shell("curl -s --max-time 5 ifconfig.me 2>/dev/null").strip() or "Unavailable"

    # Default gateway interface
    default_iface = run_shell("route get default 2>/dev/null | awk '/interface:/{print $2}'").strip()

    print(f"  {A.WHITE}Active Connections:{A.RESET}\n")
    print(f"  {A.DIM}{'Interface':<16} {'Name':<28} {'IP Address':<18} {'Link Speed':<14} {'Role'}{A.RESET}")
    print(f"  {A.DIM}{'─' * 16} {'─' * 28} {'─' * 18} {'─' * 14} {'─' * 10}{A.RESET}")

    active_count = 0
    for iface in ifaces:
        dev = iface["device"]
        name = iface["name"][:27]
        ip = iface["ip"]
        speed = _parse_link_speed(iface.get("media", ""))

        # Determine role
        is_wifi = dev == "en0" and wifi_name != "Not connected"
        is_default = dev == default_iface
        role_parts = []
        if is_default:
            role_parts.append("Default")
        if is_wifi:
            role_parts.append("WiFi")
        else:
            role_parts.append("Wired")
        role = ", ".join(role_parts)

        color = A.GREEN if is_default else A.WHITE
        print(f"  {color}{dev:<16} {name:<28} {ip:<18} {speed:<14} {role}{A.RESET}")

        # Show WiFi network name under the WiFi interface
        if is_wifi:
            print(f"  {A.DIM}{'':16} └── Network: {wifi_name}{A.RESET}")

        active_count += 1

    if active_count == 0:
        print(f"  {A.RED}  No active interfaces found.{A.RESET}")

    print()
    print_row("Public IP", public_ip)
    print_status("Active Connections", str(active_count), active_count > 0)
    print_divider()

    # ── Latency tests ──
    print(f"  {A.DIM}Running latency tests...{A.RESET}", end="\r")
    avg_latency = 0.0
    for label, host in [("Google DNS (8.8.8.8)", "8.8.8.8"), ("Cloudflare (1.1.1.1)", "1.1.1.1")]:
        ping_out = run_cmd(["ping", "-c", "5", "-W", "2", host], timeout=15)
        match = re.search(r'min/avg/max/\w+ = ([\d.]+)/([\d.]+)/([\d.]+)/([\d.]+)', ping_out)
        if match:
            mn, avg, mx, _ = match.groups()
            print_row(f"Latency ({label})", "")
            print_row(f"  Min / Avg / Max", f"{mn} / {avg} / {mx} ms")
            avg_latency = float(avg)
        else:
            print_row(f"Latency ({label})", f"{A.RED}Timeout{A.RESET}")

    # DNS resolution (measured in-process, avoids shell escaping issues)
    dns_ms = _dns_resolve_ms("google.com")
    if dns_ms is not None:
        print_row("DNS Resolution", f"{dns_ms:.1f} ms")
    print_divider()

    # ── Download speed estimate ──
    print(f"  {A.DIM}Testing download speed...{A.RESET}", end="\r")
    speed_raw = run_shell(
        "curl -s -o /dev/null -w '%{speed_download}' --max-time 10 http://speedtest.tele2.net/1MB.zip 2>/dev/null",
        timeout=15
    ).strip()
    try:
        speed_bps = float(speed_raw)
        speed_mbps = (speed_bps * 8) / 1_000_000
        print_row("Download Speed", f"~{speed_mbps:.1f} Mbps (rough estimate)")
    except (ValueError, TypeError):
        print_row("Download Speed", "Could not measure")

    return {"status": "ok", "avg_latency": avg_latency, "wifi": wifi_name, "active_interfaces": active_count}


def diag_sysinfo():
    print_section("System Information Dashboard")
    hw = run_cmd(["system_profiler", "SPHardwareDataType"])
    disp = run_cmd(["system_profiler", "SPDisplaysDataType"])
    uptime_out = run_cmd(["uptime"]).strip()

    model = parse_profiler(hw, "Model Name") or "Unknown"
    model_id = parse_profiler(hw, "Model Identifier") or ""
    model_num = parse_profiler(hw, "Model Number") or ""
    serial = parse_profiler(hw, "Serial Number") or ""
    chip = parse_profiler(hw, "Chip") or parse_profiler(hw, "Processor Name") or "Unknown"
    cores_total = parse_profiler(hw, "Total Number of Cores") or ""
    gpu_cores = parse_profiler(hw, "Total Number of GPU Cores") or ""
    memory = parse_profiler(hw, "Memory") or ""

    # macOS version
    os_ver = run_cmd(["sw_vers", "-productVersion"]).strip()
    os_build = run_cmd(["sw_vers", "-buildVersion"]).strip()

    # Load averages from uptime
    load_match = re.search(r'load averages?:\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)', uptime_out)
    load_str = f"{load_match.group(1)}, {load_match.group(2)}, {load_match.group(3)}" if load_match else "N/A"

    # Uptime
    up_match = re.search(r'up\s+(.+?),\s+\d+\s+user', uptime_out)
    uptime_str = up_match.group(1).strip() if up_match else "Unknown"

    print_row("Model", f"{model} ({model_id})")
    if model_num:
        print_row("Model Number", model_num)
    if serial:
        print_row("Serial Number", serial)
    print_divider()
    print_row("Chip", chip)
    if cores_total:
        print_row("CPU Cores", cores_total)
    if gpu_cores:
        print_row("GPU Cores", gpu_cores)
    if memory:
        print_row("Memory", memory)
    print_divider()
    print_row("macOS Version", f"{os_ver} (Build {os_build})")
    print_row("Uptime", uptime_str)
    print_row("Load Averages", load_str)
    print_divider()

    # Display info
    display_type = parse_profiler(disp, "Display Type") or ""
    resolution = parse_profiler(disp, "Resolution") or ""
    metal = parse_profiler(disp, "Metal Support") or ""

    if display_type or resolution:
        print_row("Display", display_type)
        if resolution:
            print_row("Resolution", resolution)
    if metal:
        print_row("Metal Support", metal)

    return {"chip": chip, "memory": memory, "os": os_ver}


def diag_memcpu():
    print_section("Memory & CPU Monitor")

    # Memory
    mem_total = int(run_cmd(["sysctl", "-n", "hw.memsize"]).strip() or "0")
    vm = run_cmd(["vm_stat"])

    page_size = 16384  # Apple Silicon default
    ps_match = re.search(r'page size of (\d+) bytes', vm)
    if ps_match:
        page_size = int(ps_match.group(1))

    def get_pages(key):
        m = re.search(rf'{key}:\s+([\d]+)', vm)
        return int(m.group(1)) if m else 0

    free = get_pages("Pages free") * page_size
    active = get_pages("Pages active") * page_size
    inactive = get_pages("Pages inactive") * page_size
    speculative = get_pages("Pages speculative") * page_size
    wired = get_pages("Pages wired down") * page_size
    compressed = get_pages("Pages stored in compressor") * page_size
    swapins = get_pages("Swapins")
    swapouts = get_pages("Swapouts")

    used = active + inactive + speculative + wired
    total_gb = mem_total / (1024**3)
    used_gb = used / (1024**3)
    free_gb = free / (1024**3)
    wired_gb = wired / (1024**3)
    comp_mb = compressed / (1024**2)
    used_pct = (used / mem_total * 100) if mem_total else 0

    print_row("Physical Memory", f"{total_gb:.1f} GB")
    print_status("Used", f"{used_gb:.1f} GB ({used_pct:.1f}%)", used_pct < 90)
    print_row("Free", f"{free_gb:.1f} GB")
    print_row("Wired", f"{wired_gb:.1f} GB")
    print_row("Compressed", f"{comp_mb:.0f} MB")
    print_row("Swap In / Out", f"{swapins} / {swapouts}")
    print_divider()

    # CPU from top
    top_out = run_cmd(["top", "-l", "1", "-n", "0"], timeout=10)
    cpu_match = re.search(r'CPU usage:\s+([\d.]+)%\s+user,\s+([\d.]+)%\s+sys,\s+([\d.]+)%\s+idle', top_out)
    if cpu_match:
        user_cpu, sys_cpu, idle_cpu = cpu_match.groups()
        print_row("CPU — User", f"{user_cpu}%")
        print_row("CPU — System", f"{sys_cpu}%")
        print_row("CPU — Idle", f"{idle_cpu}%")

    # Load averages
    uptime_out = run_cmd(["uptime"]).strip()
    load_match = re.search(r'load averages?:\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)', uptime_out)
    if load_match:
        print_row("Load Average", f"{load_match.group(1)} / {load_match.group(2)} / {load_match.group(3)}")
    print_divider()

    # Top processes
    print(f"  {A.WHITE}Top Processes by CPU:{A.RESET}")
    ps_out = run_shell("ps aux --sort=-%cpu 2>/dev/null || ps aux -r 2>/dev/null", timeout=5)
    lines = ps_out.strip().split("\n")
    if len(lines) > 1:
        print(f"  {A.DIM}{'PID':<8} {'NAME':<25} {'CPU%':<8} {'MEM%':<8}{A.RESET}")
        for line in lines[1:11]:
            parts = line.split()
            if len(parts) >= 11:
                pid = parts[1]
                cpu = parts[2]
                mem = parts[3]
                name = os.path.basename(parts[10])[:24]
                print(f"  {pid:<8} {name:<25} {cpu:<8} {mem:<8}")

    return {"status": "ok", "used_pct": round(used_pct, 1), "free_gb": round(free_gb, 1)}


def diag_startup():
    print_section("Startup Item Auditor")

    KNOWN_VENDORS = [
        "com.apple.", "com.microsoft.", "com.google.", "com.docker.",
        "com.malwarebytes.", "net.mullvad.", "org.openvpn.", "io.island.",
        "ai.perplexity.", "com.objective-see.", "com.1password.",
        "com.displaylink.", "com.logitech.", "com.adobe.",
    ]

    total = 0
    flagged = 0

    dirs_to_scan = [
        ("User LaunchAgents", os.path.expanduser("~/Library/LaunchAgents")),
        ("System LaunchAgents", "/Library/LaunchAgents"),
        ("System LaunchDaemons", "/Library/LaunchDaemons"),
    ]

    for section_name, dir_path in dirs_to_scan:
        print(f"\n  {A.CYAN}{A.BOLD}{section_name}{A.RESET} ({dir_path}/)")
        if not os.path.isdir(dir_path):
            print(f"  {A.DIM}  Directory not found{A.RESET}")
            continue

        plists = sorted(glob.glob(os.path.join(dir_path, "*.plist")))
        if not plists:
            print(f"  {A.DIM}  No items found{A.RESET}")
            continue

        for plist_path in plists:
            total += 1
            filename = os.path.basename(plist_path)
            is_known = any(filename.startswith(v) for v in KNOWN_VENDORS)

            # Try to parse plist
            label = ""
            run_at_load = False
            try:
                with open(plist_path, "rb") as f:
                    data = plistlib.load(f)
                    label = data.get("Label", "")
                    run_at_load = data.get("RunAtLoad", False)
            except Exception:
                pass

            if is_known:
                print(f"  {A.GREEN}  [✓] {filename}{A.RESET}")
            else:
                flagged += 1
                print(f"  {A.YELLOW}  [?] {filename}{A.RESET}")
                print(f"  {A.DIM}       Unknown vendor — review manually{A.RESET}")

            if label:
                print(f"  {A.DIM}       Label: {label}  |  RunAtLoad: {'Yes' if run_at_load else 'No'}{A.RESET}")

    print_divider()
    flag_color = A.GREEN if flagged == 0 else A.YELLOW
    print(f"  {A.WHITE}Summary:{A.RESET} {total} items found, {flag_color}{flagged} flagged for review{A.RESET}")

    return {"total": total, "flagged": flagged}


def diag_cache():
    print_section("Cache Analysis")

    cache_dir = os.path.expanduser("~/Library/Caches")
    if not os.path.isdir(cache_dir):
        print(f"  {A.RED}[!] Cache directory not found{A.RESET}")
        return

    # Total size
    total_size = run_shell(f"du -sh '{cache_dir}' 2>/dev/null", timeout=15).strip()
    total_sz = total_size.split("\t")[0] if "\t" in total_size else total_size.split()[0] if total_size else "Unknown"
    print_row("User Caches Total", total_sz)
    print_divider()

    # Per-directory breakdown (top 15)
    print(f"  {A.WHITE}Top Cache Directories:{A.RESET}")
    breakdown = run_shell(f"du -sh '{cache_dir}'/* 2>/dev/null | sort -hr | head -15", timeout=20)
    for line in breakdown.strip().split("\n"):
        if "\t" in line:
            sz, path = line.split("\t", 1)
            dirname = os.path.basename(path)
            print_row(f"  {dirname[:35]}", sz.strip())

    print_divider()
    print(f"  {A.WHITE}Options:{A.RESET}")
    print(f"  {A.CYAN}  [1]{A.RESET} Clear user caches (~/Library/Caches/)")
    print(f"  {A.CYAN}  [2]{A.RESET} Flush DNS cache (requires sudo)")
    print(f"  {A.CYAN}  [3]{A.RESET} Skip / return to menu")
    print()

    choice = input(f"  {A.DIM}  Select option: {A.RESET}").strip()
    if choice == "1":
        confirm = input(f"  {A.YELLOW}  Type 'yes' to confirm clearing user caches: {A.RESET}").strip()
        if confirm.lower() == "yes":
            run_shell(f"rm -rf '{cache_dir}'/*")
            print(f"  {A.GREEN}  User caches cleared.{A.RESET}")
        else:
            print(f"  {A.DIM}  Cancelled.{A.RESET}")
    elif choice == "2":
        print(f"  {A.YELLOW}  Running: sudo dscacheutil -flushcache{A.RESET}")
        os.system("sudo dscacheutil -flushcache && sudo killall -HUP mDNSResponder 2>/dev/null")
        print(f"  {A.GREEN}  DNS cache flushed.{A.RESET}")
    else:
        print(f"  {A.DIM}  Skipped.{A.RESET}")


def diag_logs():
    print_section("Log Viewer & Crash Reports")

    # Recent errors
    print(f"  {A.WHITE}Recent System Errors (last 1 hour):{A.RESET}")
    errors = run_shell(
        "log show --predicate 'eventMessage contains \"error\"' --last 1h --style compact 2>/dev/null | head -15",
        timeout=30
    )
    if errors.strip():
        for line in errors.strip().split("\n")[:15]:
            # Truncate long lines
            print(f"  {A.DIM}  {line[:100]}{A.RESET}")
    else:
        print(f"  {A.GREEN}  No errors found in the last hour.{A.RESET}")

    print_divider()

    # Crash reports
    print(f"  {A.WHITE}Recent Crash Reports:{A.RESET}")
    crash_dirs = [
        os.path.expanduser("~/Library/Logs/DiagnosticReports"),
        "/Library/Logs/DiagnosticReports",
    ]
    crash_files = []
    for d in crash_dirs:
        if os.path.isdir(d):
            for f in sorted(os.listdir(d), reverse=True)[:10]:
                full = os.path.join(d, f)
                if os.path.isfile(full):
                    mtime = os.path.getmtime(full)
                    crash_files.append((f, d, mtime))

    crash_files.sort(key=lambda x: x[2], reverse=True)
    if crash_files:
        for i, (fname, dpath, mtime) in enumerate(crash_files[:10], 1):
            from datetime import datetime
            dt = datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M")
            short_dir = "~" if dpath.startswith(os.path.expanduser("~")) else dpath
            print(f"  {A.CYAN}  [{i:2d}]{A.RESET} {fname[:45]:<46} {A.DIM}{dt}{A.RESET}")

        print()
        view = input(f"  {A.DIM}  Enter number to view a report (or Enter to skip): {A.RESET}").strip()
        if view.isdigit() and 1 <= int(view) <= len(crash_files):
            idx = int(view) - 1
            fname, dpath, _ = crash_files[idx]
            full_path = os.path.join(dpath, fname)
            print(f"\n  {A.CYAN}{'─' * 56}{A.RESET}")
            try:
                with open(full_path, "r", errors="replace") as f:
                    content = f.read(3000)
                for line in content.split("\n")[:40]:
                    print(f"  {A.DIM}{line[:100]}{A.RESET}")
                if len(content) >= 3000:
                    print(f"  {A.YELLOW}  ... (truncated){A.RESET}")
            except Exception as e:
                print(f"  {A.RED}  Could not read: {e}{A.RESET}")
    else:
        print(f"  {A.GREEN}  No crash reports found.{A.RESET}")

    return {"crash_count": len(crash_files)}


def ensure_homebrew() -> bool:
    """Check if Homebrew is installed, offer to install if not. Returns True if available."""
    if have("brew"):
        return True
    print(f"  {A.YELLOW}Homebrew is required for this tool but is not installed.{A.RESET}")
    install = input(f"  Do you want to install it now? (y/n): ").strip().lower()
    if install != "y":
        print(f"  {A.DIM}  Skipped. Install manually: https://brew.sh{A.RESET}")
        return False
    print(f"\n  {A.CYAN}Installing Homebrew... (this may take a few minutes){A.RESET}")
    print(f"  {A.DIM}  You may be prompted for your password.{A.RESET}\n")
    ret = os.system('/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"')
    if ret != 0:
        print(f"\n  {A.RED}[!] Homebrew install failed.{A.RESET}")
        print(f"  {A.DIM}  Install manually: https://brew.sh{A.RESET}")
        return False
    # Add Homebrew to PATH for this session (Apple Silicon default path)
    brew_paths = ["/opt/homebrew/bin/brew", "/usr/local/bin/brew"]
    for bp in brew_paths:
        if os.path.exists(bp):
            shellenv = subprocess.run([bp, "shellenv"], capture_output=True, text=True)
            if shellenv.returncode == 0:
                for line in shellenv.stdout.split("\n"):
                    if line.startswith("export PATH="):
                        path_val = line.split("=", 1)[1].strip().strip('"').strip("'")
                        os.environ["PATH"] = path_val + ":" + os.environ.get("PATH", "")
            break
    if have("brew"):
        print(f"\n  {A.GREEN}  Homebrew installed successfully!{A.RESET}\n")
        return True
    print(f"\n  {A.YELLOW}  Homebrew installed but not found in PATH.{A.RESET}")
    print(f"  {A.DIM}  Restart your terminal and try again.{A.RESET}")
    return False


def diag_iperf():
    print_section("iPerf3 Speed Test")

    # Check if iperf3 is installed
    if not have("iperf3"):
        print(f"  {A.YELLOW}iPerf3 is not installed.{A.RESET}")
        if not ensure_homebrew():
            return
        install = input(f"  Install iPerf3 via Homebrew? (y/n): ").strip().lower()
        if install == "y":
            print(f"  {A.CYAN}Installing iperf3...{A.RESET}")
            proc = subprocess.Popen(
                ["brew", "install", "iperf3"],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            )
            spinner = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
            idx = 0
            stage = "Preparing"
            while proc.poll() is None:
                # Read a line without blocking forever
                line = proc.stdout.readline()
                if line:
                    line_s = line.strip().lower()
                    if "downloading" in line_s:
                        stage = "Downloading"
                    elif "pouring" in line_s or "installing" in line_s:
                        stage = "Installing"
                    elif "linking" in line_s:
                        stage = "Linking"
                print(f"\r  {A.CYAN}  {spinner[idx % len(spinner)]}  {stage}...{A.RESET}   ", end="", flush=True)
                idx += 1
            # Drain remaining output
            proc.stdout.read()
            print(f"\r  {'':40}", end="\r")  # clear spinner line
            if proc.returncode != 0:
                print(f"  {A.RED}[!] Install failed. Please install manually: brew install iperf3{A.RESET}")
                return
            print(f"  {A.GREEN}  Installed successfully.{A.RESET}\n")
        else:
            print(f"  {A.DIM}  Skipped.{A.RESET}")
            return

    print(f"  {A.WHITE}Select Mode:{A.RESET}")
    print(f"  {A.CYAN}  [1]{A.RESET} Server — listen for incoming tests")
    print(f"  {A.CYAN}  [2]{A.RESET} Client — connect to a server")
    print(f"  {A.CYAN}  [3]{A.RESET} Cancel")
    print()

    mode = input(f"  {A.DIM}  Select option: {A.RESET}").strip()

    if mode == "1":
        port = input(f"  {A.DIM}  Port (default 5201): {A.RESET}").strip() or "5201"
        local_ip = run_shell("ipconfig getifaddr en0 2>/dev/null").strip() or "your-ip"
        print(f"\n  {A.GREEN}Starting iPerf3 server on port {port}...{A.RESET}")
        print(f"  {A.WHITE}Other devices can connect with: iperf3 -c {local_ip} -p {port}{A.RESET}")
        print(f"  {A.DIM}  Press Ctrl+C to stop the server.{A.RESET}\n")
        try:
            subprocess.run(["iperf3", "-s", "-p", port])
        except KeyboardInterrupt:
            print(f"\n  {A.YELLOW}  Server stopped.{A.RESET}")

    elif mode == "2":
        host = input(f"  {A.DIM}  Server hostname or IP: {A.RESET}").strip()
        if not host:
            print(f"  {A.RED}  No host provided.{A.RESET}")
            return
        port = input(f"  {A.DIM}  Port (default 5201): {A.RESET}").strip() or "5201"
        duration = input(f"  {A.DIM}  Duration in seconds (default 10): {A.RESET}").strip() or "10"

        print(f"\n  {A.GREEN}Connecting to {host}:{port} for {duration}s...{A.RESET}\n")
        try:
            subprocess.run(["iperf3", "-c", host, "-p", port, "-t", duration])
        except KeyboardInterrupt:
            print(f"\n  {A.YELLOW}  Test cancelled.{A.RESET}")
    else:
        print(f"  {A.DIM}  Cancelled.{A.RESET}")


def diag_run_all():
    print_section("Full System Diagnostic Report")
    print(f"  {A.DIM}Running all diagnostics...{A.RESET}\n")

    results = {}
    tests = [
        ("Battery Health", diag_battery),
        ("Disk Health", diag_disk),
        ("Network", diag_network),
        ("System Info", diag_sysinfo),
        ("Memory & CPU", diag_memcpu),
        ("Startup Items", diag_startup),
        ("Logs", diag_logs),
    ]

    for name, func in tests:
        try:
            ret = func()
            if isinstance(ret, dict):
                results[name] = ret
        except Exception as e:
            print(f"  {A.RED}[!] {name} failed: {e}{A.RESET}")
            results[name] = {"status": "error", "error": str(e)}

    # Summary
    print_section("Summary")
    from datetime import datetime

    for name in results:
        r = results[name]
        if r.get("status") == "error":
            print_status(name, f"Error: {r.get('error', 'unknown')}", False)
        elif name == "Battery Health":
            cap = r.get("capacity", "?")
            cyc = r.get("cycles", "?")
            print_status(name, f"{cap}% capacity, {cyc} cycles", r.get("condition") == "Normal")
        elif name == "Disk Health":
            smart = r.get("smart", "?")
            free = r.get("free_pct", 0)
            print_status(name, f"SMART {smart}, {free}% free", "Verified" in str(smart))
        elif name == "Network":
            lat = r.get("avg_latency", 0)
            print_status(name, f"{lat:.1f}ms avg latency", lat < 100)
        elif name == "System Info":
            chip = r.get("chip", "?")
            mem = r.get("memory", "?")
            print_row(name, f"{chip}, {mem}")
        elif name == "Memory & CPU":
            used = r.get("used_pct", 0)
            free_gb = r.get("free_gb", 0)
            print_status(name, f"{used}% used, {free_gb} GB free", used < 90)
        elif name == "Startup Items":
            total = r.get("total", 0)
            flagged = r.get("flagged", 0)
            print_status(name, f"{total} items, {flagged} flagged", flagged == 0)
        elif name == "Logs":
            cc = r.get("crash_count", 0)
            print_row(name, f"{cc} crash reports found")

    print_divider()
    print(f"  {A.DIM}Report generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}{A.RESET}")

    save_state(results)


# ═══════════════════════════════════════════════════════════════
# MENU SYSTEM
# ═══════════════════════════════════════════════════════════════

TOOL_NAMES = {
    "1": "Keyboard Tester",
    "2": "Display Tester",
    "3": "Trackpad Tester",
    "4": "Speaker Tester",
    "5": "Webcam Tester",
    "6": "Microphone Tester",
    "7": "Battery Health",
    "8": "Disk Health",
    "9": "Network Diagnostics",
    "10": "System Info",
    "11": "Memory & CPU",
    "12": "Startup Auditor",
    "13": "Cache Cleaner",
    "14": "Log Viewer",
    "15": "iPerf3 Speed Test",
    "16": "Run All Diagnostics",
}

TOOL_DISPATCH = {
    "1":  lambda: open_html("keyboard_tester.html"),
    "2":  lambda: open_html("display_tester.html"),
    "3":  lambda: open_html("trackpad_tester.html"),
    "4":  lambda: open_html("speaker_tester.html"),
    "5":  lambda: open_html("webcam_tester.html"),
    "6":  lambda: open_html("microphone_tester.html"),
    "7":  diag_battery,
    "8":  diag_disk,
    "9":  diag_network,
    "10": diag_sysinfo,
    "11": diag_memcpu,
    "12": diag_startup,
    "13": diag_cache,
    "14": diag_logs,
    "15": diag_iperf,
    "16": diag_run_all,
}

# ---------- Menu rendering (CZD-Tools pattern) ----------
COL_W: int = 34

def hr(sep: str = "╦") -> str:
    return f"╠{'═' * 35}{sep}{'═' * 35}╣"

def make_row(left: str = "", right: str = "") -> str:
    left  = (left[:COL_W - 1] + "…") if len(left) > COL_W else left
    right = (right[:COL_W - 1] + "…") if len(right) > COL_W else right
    return f"║ {left:<{COL_W}}║ {right:<{COL_W}}║"

def menu_lines() -> str:
    left: List[str] = []
    def cat(title: str):
        left.append(f"{title}")
    def item(entry: str):
        left.append(f"  ├── {entry}")

    categories = [
        ("Hardware Tests (Browser)", ["1", "2", "3", "4", "5", "6"]),
        ("System Diagnostics", ["7", "8", "9", "10", "11"]),
        ("Maintenance", ["12", "13", "14"]),
        ("Network Tools", ["15"]),
        ("Batch", ["16"]),
    ]

    for title, ids in categories:
        cat(title)
        for tid in ids:
            if tid in TOOL_NAMES:
                item(f"[{tid}] {TOOL_NAMES[tid]}")

    right: List[str] = []
    right.append("Options")
    right.append("  ├── [t] Themes")
    right.append("  ├── [?] Help")
    right.append("  ├── [!] Project Page")
    right.append("  └── [x] Exit")

    rows = max(len(left), len(right))
    left += [""] * (rows - len(left))
    right += [""] * (rows - len(right))

    lines: List[str] = []
    lines.append(hr("╦"))
    for lval, rval in zip(left, right):
        lines.append(make_row(lval, rval))
    lines.append(hr("╩"))
    return "\n".join(lines)

def help_menu():
    theme = load_theme()
    clear_screen()
    interior_width = 71
    title = f"MacBook Diagnostic Suite v{VERSION}"
    heading = "<Help>"
    lp_t = (interior_width - len(title)) // 2
    rp_t = interior_width - len(title) - lp_t
    lp_h = (interior_width - len(heading)) // 2
    rp_h = interior_width - len(heading) - lp_h
    top = "╔" + "═" * interior_width + "╗"
    bot = "╚" + "═" * interior_width + "╝"
    title_line = "║" + " " * lp_t + title + " " * rp_t + "║"
    heading_line = "║" + " " * lp_h + heading + " " * rp_h + "║"

    # Help table
    sep = "╠" + "═" * 6 + "╬" + "═" * 30 + "╬" + "═" * 31 + "╣"
    help_rows = [sep]
    help_rows.append(f"║ {'ID':<4} ║ {'Name':<28} ║ {'Type':<29} ║")
    help_rows.append(sep)
    type_map = {
        "1": "Browser", "2": "Browser", "3": "Browser",
        "4": "Browser", "5": "Browser", "6": "Browser",
        "7": "Terminal", "8": "Terminal", "9": "Terminal",
        "10": "Terminal", "11": "Terminal", "12": "Terminal",
        "13": "Terminal (interactive)", "14": "Terminal (interactive)",
        "15": "Terminal (interactive)", "16": "Terminal (batch)",
    }
    for tid in sorted(TOOL_NAMES.keys(), key=lambda x: int(x)):
        nm = TOOL_NAMES[tid][:28].ljust(28)
        tp = type_map.get(tid, "Unknown")[:29].ljust(29)
        help_rows.append(f"║ {tid:<4} ║ {nm} ║ {tp} ║")
        help_rows.append(sep)

    helpscreen = f"{top}\n{title_line}\n{top}\n{heading_line}\n" + "\n".join(help_rows) + f"\n{bot}"
    color = getattr(Colors, theme, "")
    is_single = theme in SINGLE_COLORS
    print((color + helpscreen) if is_single else Colorate.Vertical(color, helpscreen, 1))

    while True:
        opt = input(Colors.green + "Type 'm' to go back.\n └──> ").strip().lower()
        if opt == "m":
            return
        input(Colors.red + "\nInvalid option, press Enter to try again.\n   >>>   ")


def choose_theme():
    theme = load_theme()
    clear_screen()
    theme_menu = f"""
======================================================================
||              MacBook Diagnostic Suite v{VERSION}                    ||
======================================================================

Type 'm' to go back to menu."""
    themes: Dict[str, str] = {
        "1": "white", "2": "white_to_red", "3": "red_to_white",
        "4": "white_to_green", "5": "green_to_white", "6": "white_to_blue",
        "7": "blue_to_white", "8": "black", "9": "black_to_red",
        "10": "red_to_black", "11": "black_to_green", "12": "green_to_black",
        "13": "black_to_blue", "14": "blue_to_black", "15": "red",
        "16": "green", "17": "blue", "18": "gray", "19": "yellow",
        "20": "purple", "21": "cyan", "22": "orange", "23": "pink",
        "24": "turquoise", "25": "light_gray", "26": "dark_gray",
        "27": "light_red", "28": "light_green", "29": "light_blue",
        "30": "dark_red", "31": "dark_green", "32": "dark_blue",
        "33": "red_to_yellow", "34": "yellow_to_red", "35": "red_to_purple",
        "36": "purple_to_red", "37": "green_to_yellow", "38": "yellow_to_green",
        "39": "green_to_cyan", "40": "cyan_to_green", "41": "blue_to_cyan",
        "42": "cyan_to_blue", "43": "blue_to_purple", "44": "purple_to_blue",
        "45": "red_to_blue", "46": "blue_to_red", "47": "red_to_green",
        "48": "green_to_red", "49": "green_to_blue", "50": "blue_to_green",
        "51": "rainbow",
    }

    # Display theme list
    print(f"\n  Available themes (1-51):")
    cols = 3
    items = list(themes.items())
    for i in range(0, len(items), cols):
        row_parts = []
        for j in range(cols):
            if i + j < len(items):
                num, name = items[i + j]
                row_parts.append(f"  [{num:>2}] {name:<20}")
        print("".join(row_parts))

    single = SINGLE_COLORS[:]
    while True:
        try:
            color = getattr(Colors, theme, "")
            is_single = theme in single
            print(
                (color + theme_menu)
                if is_single
                else Colorate.Vertical(color, theme_menu, 1)
            )
        except Exception:
            input(Colors.red + "Error: Invalid color. Press Enter to reload.\n   >>>   ")
            return
        choice = input(Colors.green + " └──> ").strip().lower()
        if choice in themes:
            selected = themes[choice]
            save_theme(selected)
            return
        elif choice == "m":
            return
        else:
            input(Colors.red + "Invalid option, press Enter to try again.\n   >>>   ")


# ═══════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════

def main():
    theme = load_theme()
    clear_screen()

    interior_width = 71
    title = f"MacBook Diagnostic Suite v{VERSION}"
    lp = (interior_width - len(title)) // 2
    rp = interior_width - len(title) - lp
    top_border = "╔" + "═" * interior_width + "╗"
    title_line = "║" + " " * lp + title + " " * rp + "║"

    banner = f"""{top_border}
{title_line}
{top_border}
║            https://github.com/CamoRageaholic1                      ║
{menu_lines()}
║ MacBook Pro Hardware & System Diagnostics                           ║
╚{'═' * interior_width}╝"""

    color = getattr(Colors, theme, "")
    is_single = theme in SINGLE_COLORS
    print(
        (color + banner)
        if is_single
        else Colorate.Vertical(color, banner, 1)
    )

    while True:
        option = input(Colors.green + " └──> ").strip().lower()
        if option == "t":
            choose_theme()
            return main()
        elif option in ("?", "h"):
            help_menu()
            return main()
        elif option == "!":
            print(Colors.yellow + "\nProject page: \nhttps://github.com/CamoRageaholic1")
            input(Colors.green + "\n >>> ")
            return main()
        elif option == "x":
            clear_screen()
            sys.exit(0)
        elif option in TOOL_DISPATCH:
            clear_screen()
            try:
                TOOL_DISPATCH[option]()
            except KeyboardInterrupt:
                print(f"\n{A.YELLOW}  Cancelled.{A.RESET}")
            except Exception as e:
                print(f"\n{A.RED}  Error: {e}{A.RESET}")
            press_enter()
            return main()
        else:
            input(Colors.red + "Invalid option, press Enter to try again.\n   >>>   ")
            clear_screen()
            print(
                (color + banner)
                if is_single
                else Colorate.Vertical(color, banner, 1)
            )


if __name__ == "__main__":
    main()
