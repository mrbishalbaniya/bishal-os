#!/usr/bin/env python3
"""Sagarmatha Hardware Manager — detection and diagnostics, read-only.

Reads structured kernel interfaces (sysfs, /proc, DMI) instead of
parsing tool output where possible. It never installs drivers, never
flashes firmware, never formats disks, and never runs stress tests.
Driver/firmware changes are shown as previews for the user to run
through Debian packages. Serial numbers and MAC addresses are not
reported. No GUI claim: CLI + launcher.
"""
import os
import re
import shutil
import subprocess

SYS = "/sys"
PROC = "/proc"

PCI_CLASS = {
    "01": "storage", "02": "network", "03": "display",
    "04": "multimedia/audio", "05": "memory", "06": "bridge",
    "07": "communication", "08": "system peripheral",
    "09": "input", "0a": "docking", "0b": "processor",
    "0c": "serial bus (USB/etc)", "0d": "wireless",
    "0e": "intelligent IO", "0f": "satellite",
    "10": "encryption", "11": "signal processing",
}
PCI_VENDOR = {
    "8086": "Intel", "1002": "AMD", "10de": "NVIDIA",
    "14e4": "Broadcom", "10ec": "Realtek", "168c": "Qualcomm Atheros",
    "17aa": "Lenovo", "1af4": "VirtIO", "1234": "QEMU/Bochs",
    "15ad": "VMware", "80ee": "VirtualBox",
}
# Firmware filename prefix -> Debian package that usually provides it.
# A hint only: the file may also come from another package.
FIRMWARE_HINTS = [
    ("iwlwifi", "firmware-iwlwifi"),
    ("rtlwifi/", "firmware-realtek"), ("rtl_bt/", "firmware-realtek"),
    ("rtw88/", "firmware-realtek"), ("rtw89/", "firmware-realtek"),
    ("brcm/", "firmware-brcm80211"),
    ("amdgpu/", "firmware-amd-graphics"),
    ("radeon/", "firmware-amd-graphics"),
    ("ath9k", "firmware-atheros"), ("ath10k/", "firmware-atheros"),
    ("ath11k/", "firmware-atheros"), ("ath12k/", "firmware-atheros"),
    ("intel/sof", "firmware-sof-signed"),
    ("nvidia/", "firmware-misc-nonfree"),
    ("i915/", "firmware-misc-nonfree"),
]
FIRMWARE_PACKAGES = [
    "firmware-linux", "firmware-linux-nonfree", "firmware-misc-nonfree",
    "firmware-realtek", "firmware-iwlwifi", "firmware-atheros",
    "firmware-brcm80211", "firmware-amd-graphics", "firmware-sof-signed",
    "intel-microcode", "amd64-microcode",
]


class HardwareError(Exception):
    pass


def _read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    except OSError:
        return None


def _driver_of(devpath):
    link = os.path.join(devpath, "driver")
    try:
        return os.path.basename(os.readlink(link))
    except OSError:
        return None


def parse_cpuinfo(text):
    model, cores = None, 0
    for line in (text or "").splitlines():
        if line.startswith("processor"):
            cores += 1
        if model is None and line.startswith("model name"):
            model = line.split(":", 1)[1].strip()
    return {"model": model, "logical_cores": cores or None}


def cpu_info(proc=PROC, sys=SYS):
    info = parse_cpuinfo(_read(os.path.join(proc, "cpuinfo")) or "")
    freq = _read(os.path.join(
        sys, "devices/system/cpu/cpu0/cpufreq/scaling_cur_freq"))
    info["current_freq_mhz"] = int(freq) // 1000 if freq and \
        freq.isdigit() else None
    gov = _read(os.path.join(
        sys, "devices/system/cpu/cpu0/cpufreq/scaling_governor"))
    info["governor"] = gov
    return info


def parse_meminfo(text):
    vals = {}
    for line in (text or "").splitlines():
        m = re.match(r"(\w+):\s+(\d+)\s*kB", line)
        if m:
            vals[m.group(1)] = int(m.group(2)) * 1024
    total, avail = vals.get("MemTotal"), vals.get("MemAvailable")
    return {
        "total_bytes": total, "available_bytes": avail,
        "used_percent": round(100 * (1 - avail / total), 1)
        if total and avail is not None else None,
        "swap_total_bytes": vals.get("SwapTotal"),
    }


def memory_info(proc=PROC):
    return parse_meminfo(_read(os.path.join(proc, "meminfo")) or "")


def dmi_info(sys=SYS):
    base = os.path.join(sys, "firmware/dmi/id")
    # Deliberately no serial/UUID fields: identifiers stay private.
    return {
        "vendor": _read(os.path.join(base, "sys_vendor")),
        "product": _read(os.path.join(base, "product_name")),
        "board": _read(os.path.join(base, "board_name")),
        "bios_vendor": _read(os.path.join(base, "bios_vendor")),
        "bios_version": _read(os.path.join(base, "bios_version")),
        "bios_date": _read(os.path.join(base, "bios_date")),
        "uefi": os.path.isdir(os.path.join(sys, "firmware/efi")),
    }


def pci_devices(sys=SYS):
    base = os.path.join(sys, "bus/pci/devices")
    out = []
    try:
        names = sorted(os.listdir(base))
    except OSError:
        return out
    for name in names:
        d = os.path.join(base, name)
        vendor = (_read(os.path.join(d, "vendor")) or "").replace(
            "0x", "")
        device = (_read(os.path.join(d, "device")) or "").replace(
            "0x", "")
        klass = (_read(os.path.join(d, "class")) or "").replace(
            "0x", "")
        out.append({
            "address": name, "vendor_id": vendor or None,
            "vendor": PCI_VENDOR.get(vendor),
            "device_id": device or None,
            "class": PCI_CLASS.get(klass[:2], "other"),
            "class_code": klass[:6] or None,
            "driver": _driver_of(d),
        })
    return out


def gpu_info(sys=SYS):
    gpus = [p for p in pci_devices(sys) if p["class"] == "display"]
    for g in gpus:
        g["acceleration_note"] = (
            "driver bound; acceleration depends on the driver/Mesa "
            "stack" if g["driver"] else
            "no driver bound: likely basic framebuffer only")
    displays = []
    drm = os.path.join(sys, "class/drm")
    try:
        for name in sorted(os.listdir(drm)):
            if "-" not in name:
                continue
            status = _read(os.path.join(drm, name, "status"))
            modes = _read(os.path.join(drm, name, "modes"))
            displays.append({
                "connector": name, "status": status,
                "preferred_mode": modes.splitlines()[0]
                if modes else None})
    except OSError:
        pass
    return {"gpus": gpus, "displays": displays}


def usb_devices(sys=SYS):
    base = os.path.join(sys, "bus/usb/devices")
    out = []
    try:
        names = sorted(os.listdir(base))
    except OSError:
        return out
    for name in names:
        d = os.path.join(base, name)
        vid = _read(os.path.join(d, "idVendor"))
        if not vid:
            continue  # interface entry, not a device
        out.append({
            "id": name, "vendor_id": vid,
            "product_id": _read(os.path.join(d, "idProduct")),
            "product": _read(os.path.join(d, "product")),
            "manufacturer": _read(os.path.join(d, "manufacturer")),
            "speed_mbps": _read(os.path.join(d, "speed")),
        })
    return out


def storage_devices(sys=SYS, proc=PROC):
    mounts = {}
    for line in (_read(os.path.join(proc, "mounts")) or "").splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0].startswith("/dev/"):
            mounts.setdefault(parts[0], []).append(parts[1])
    out = []
    base = os.path.join(sys, "block")
    try:
        names = sorted(os.listdir(base))
    except OSError:
        return out
    for name in names:
        if name.startswith(("loop", "ram", "zram")):
            continue
        d = os.path.join(base, name)
        sectors = _read(os.path.join(d, "size"))
        rotational = _read(os.path.join(d, "queue/rotational"))
        out.append({
            "device": "/dev/" + name,
            "model": _read(os.path.join(d, "device/model")),
            "size_bytes": int(sectors) * 512
            if sectors and sectors.isdigit() else None,
            "type": "NVMe" if name.startswith("nvme") else
                    ("HDD" if rotational == "1" else "SSD/flash"),
            "removable": _read(os.path.join(d, "removable")) == "1",
            "mounts": mounts.get("/dev/" + name, []) +
                      [m for dev, ms in mounts.items()
                       if dev.startswith("/dev/" + name)
                       for m in ms],
        })
    return out


def smart_status(device):
    """Read-only SMART health via smartctl when installed.

    Never runs self-tests. Usually needs root; failure is reported
    honestly instead of guessed.
    """
    if not re.fullmatch(r"/dev/(sd[a-z]|nvme\d+n\d+)", device or ""):
        raise HardwareError("invalid device: %r" % device)
    exe = shutil.which("smartctl")
    if not exe:
        return {"device": device, "available": False,
                "note": "smartmontools not installed"}
    try:
        r = subprocess.run([exe, "-H", device], shell=False,
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"device": device, "available": False, "note": str(e)}
    health = parse_smart_health(r.stdout)
    return {"device": device, "available": True, "health": health,
            "note": None if health else
            "no health verdict in output (root may be required)"}


def parse_smart_health(text):
    if "PASSED" in (text or "") or "OK" in (text or ""):
        return "PASSED"
    if "FAILED" in (text or ""):
        return "FAILED"
    return None


def network_devices(sys=SYS):
    base = os.path.join(sys, "class/net")
    out = []
    try:
        names = sorted(os.listdir(base))
    except OSError:
        return out
    for name in names:
        d = os.path.join(base, name)
        out.append({
            "interface": name,
            "type": "loopback" if name == "lo" else
                    ("wifi" if os.path.isdir(
                        os.path.join(d, "phy80211")) else "ethernet"),
            "operstate": _read(os.path.join(d, "operstate")),
            "speed_mbps": _read(os.path.join(d, "speed")),
            "driver": _driver_of(os.path.join(d, "device")),
        })
    return out


def bluetooth_info(sys=SYS):
    base = os.path.join(sys, "class/bluetooth")
    try:
        adapters = sorted(os.listdir(base))
    except OSError:
        adapters = []
    return {"adapters": adapters,
            "bluez_installed": bool(shutil.which("bluetoothctl"))}


def parse_asound_cards(text):
    cards = []
    for line in (text or "").splitlines():
        m = re.match(r"\s*(\d+)\s+\[([^\]]+)\]:\s*(.*)", line)
        if m:
            cards.append({"index": int(m.group(1)),
                          "id": m.group(2).strip(),
                          "description": m.group(3).strip()})
    return cards


def audio_info(proc=PROC):
    return {
        "cards": parse_asound_cards(
            _read(os.path.join(proc, "asound/cards")) or ""),
        "pipewire": bool(shutil.which("pipewire")),
        "pulseaudio": bool(shutil.which("pulseaudio")),
        "alsa_utils": bool(shutil.which("aplay")),
        "note": "device selection stays in the desktop sound "
                "settings / pavucontrol",
    }


def power_info(sys=SYS):
    base = os.path.join(sys, "class/power_supply")
    supplies = []
    try:
        names = sorted(os.listdir(base))
    except OSError:
        names = []
    for name in names:
        d = os.path.join(base, name)
        cap = _read(os.path.join(d, "capacity"))
        full = _read(os.path.join(d, "charge_full"))
        design = _read(os.path.join(d, "charge_full_design"))
        health = None
        if full and design and full.isdigit() and design.isdigit() \
                and int(design):
            health = round(100 * int(full) / int(design), 1)
        supplies.append({
            "name": name, "type": _read(os.path.join(d, "type")),
            "status": _read(os.path.join(d, "status")),
            "capacity_percent": int(cap) if cap and cap.isdigit()
            else None,
            "health_percent": health,
            "online": _read(os.path.join(d, "online")),
        })
    thermal = []
    tbase = os.path.join(sys, "class/thermal")
    try:
        for name in sorted(os.listdir(tbase)):
            if not name.startswith("thermal_zone"):
                continue
            temp = _read(os.path.join(tbase, name, "temp"))
            thermal.append({
                "zone": name,
                "type": _read(os.path.join(tbase, name, "type")),
                "temp_c": round(int(temp) / 1000, 1)
                if temp and temp.lstrip("-").isdigit() else None})
    except OSError:
        pass
    return {"supplies": supplies, "thermal": thermal,
            "power_profiles_daemon": bool(
                shutil.which("powerprofilesctl")),
            "upower": bool(shutil.which("upower"))}


def input_devices(proc=PROC):
    text = _read(os.path.join(proc, "bus/input/devices")) or ""
    out = []
    for block in text.split("\n\n"):
        name = re.search(r'N: Name="([^"]+)"', block)
        handlers = re.search(r"H: Handlers=(.*)", block)
        if not name:
            continue
        h = handlers.group(1) if handlers else ""
        low = name.group(1).lower()
        kind = ("touchpad" if "touchpad" in low or "trackpad" in low
                else "keyboard" if "keyboard" in low or "kbd" in h
                else "mouse" if "mouse" in h else "other")
        out.append({"name": name.group(1), "kind": kind})
    return out


def driver_status(sys=SYS):
    pci = pci_devices(sys)
    unbound = [p for p in pci if not p["driver"]
               and p["class"] not in ("bridge", "system peripheral",
                                      "processor", "memory")]
    modules = None
    text = _read("/proc/modules")
    if text is not None:
        modules = len([l for l in text.splitlines() if l.strip()])
    return {"pci_total": len(pci),
            "pci_without_driver": unbound,
            "loaded_modules": modules,
            "note": "drivers come from the Debian kernel and "
                    "firmware packages; this tool never downloads "
                    "driver scripts"}


def parse_missing_firmware(text):
    """Extract firmware filenames the kernel failed to load."""
    found = []
    for m in re.finditer(
            r"(?:firmware: failed to load|Direct firmware load for)"
            r"\s+(\S+?)(?:\s+failed|\s*\(|$)", text or "", re.M):
        name = m.group(1).strip()
        if name and name not in found:
            found.append(name)
    return [{"file": f, "package_hint": firmware_hint(f)}
            for f in found]


def firmware_hint(filename):
    for prefix, pkg in FIRMWARE_HINTS:
        if filename.startswith(prefix):
            return pkg
    return "firmware-misc-nonfree"


def missing_firmware():
    text = _read("/var/log/dmesg")
    source = "/var/log/dmesg"
    if text is None:
        exe = shutil.which("dmesg")
        if exe:
            try:
                r = subprocess.run([exe], shell=False,
                                   capture_output=True, text=True,
                                   timeout=15)
                text = r.stdout if r.returncode == 0 else None
                source = "dmesg"
            except (OSError, subprocess.TimeoutExpired):
                text = None
    if text is None:
        return {"available": False, "missing": [],
                "note": "kernel log not readable without root; "
                        "run: sudo dmesg | grep -i firmware"}
    return {"available": True, "source": source,
            "missing": parse_missing_firmware(text)}


def firmware_status():
    installed = {}
    exe = shutil.which("dpkg-query")
    for pkg in FIRMWARE_PACKAGES:
        version = None
        if exe:
            try:
                r = subprocess.run(
                    [exe, "-W", "-f=${Version}", pkg], shell=False,
                    capture_output=True, text=True, timeout=10)
                version = r.stdout.strip() or None \
                    if r.returncode == 0 else None
            except (OSError, subprocess.TimeoutExpired):
                version = None
        installed[pkg] = version
    return {
        "packages": installed,
        "fwupd_installed": bool(shutil.which("fwupdmgr")),
        "note": "firmware updates via fwupd/LVFS need explicit "
                "user confirmation and AC power; this tool never "
                "flashes anything",
        "preview_commands": ["fwupdmgr get-devices",
                             "fwupdmgr get-updates"],
    }


def diagnose(sys=SYS, proc=PROC, root="/"):
    findings = []

    def add(sev, title, evidence, suggestion):
        findings.append({"severity": sev, "title": title,
                         "evidence": evidence,
                         "suggestion": suggestion})

    drv = driver_status(sys)
    for p in drv["pci_without_driver"]:
        add("warning", "PCI device without a driver",
            "%s %s %s" % (p["address"], p["class"],
                          p["vendor"] or p["vendor_id"]),
            "check the matching firmware package in "
            "`sagarmatha-hardware firmware`; install only Debian "
            "packages")
    miss = missing_firmware()
    for m in miss["missing"]:
        add("warning", "Missing firmware file", m["file"],
            "likely package: %s (preview: sudo apt install %s)"
            % (m["package_hint"], m["package_hint"]))
    power = power_info(sys)
    for s in power["supplies"]:
        if s["health_percent"] is not None and \
                s["health_percent"] < 70:
            add("warning", "Battery health is low",
                "%s health %s%%" % (s["name"], s["health_percent"]),
                "consider battery replacement; keep backups")
    for t in power["thermal"]:
        if t["temp_c"] is not None and t["temp_c"] >= 85:
            add("warning", "High temperature",
                "%s %s C" % (t["type"] or t["zone"], t["temp_c"]),
                "check vents/fan, reduce load; no stress test "
                "was run")
    mem = memory_info(proc)
    if mem["used_percent"] is not None and mem["used_percent"] > 90:
        add("warning", "Memory pressure high",
            "%s%% used" % mem["used_percent"],
            "close heavy apps; Light edition uses less RAM")
    try:
        st = os.statvfs(root)
        used = 100 * (1 - st.f_bavail / st.f_blocks) if st.f_blocks \
            else None
    except OSError:
        used = None
    if used is not None and used > 90:
        add("warning", "Root disk nearly full",
            "%.1f%% used" % used,
            "free space before updates; nothing was deleted")
    net = [n for n in network_devices(sys)
           if n["type"] != "loopback"]
    if not net:
        add("info", "No network adapter detected",
            "only loopback present",
            "in a VM this can be normal; on a laptop check "
            "Wi-Fi firmware/driver above")
    elif not any(n["operstate"] == "up" for n in net):
        add("info", "No network link is up",
            ", ".join("%s=%s" % (n["interface"], n["operstate"])
                      for n in net),
            "check cable/Wi-Fi switch and NetworkManager")
    if not audio_info(proc)["cards"]:
        add("info", "No audio card detected",
            "/proc/asound/cards empty",
            "in a VM add an audio device; on hardware check "
            "firmware-sof-signed for Intel DSP audio")
    if not findings:
        add("ok", "No hardware problems found by these checks",
            "drivers bound, no missing firmware seen, thermals/"
            "disk/memory within limits",
            "this is not a guarantee; physical hardware is "
            "still unproven until tested")
    return {"findings": findings,
            "note": "informational checks only; no stress test, "
                    "no change was made"}


def explain(question, sys=SYS, proc=PROC):
    q = (question or "").lower()
    nepali = bool(re.search(r"[\u0900-\u097F]", question or ""))
    if any(w in q for w in ("wifi", "wi-fi", "network", "इन्टरनेट",
                            "वाइफाइ")):
        net = network_devices(sys)
        body = ("Network: " + (", ".join(
            "%s %s %s driver=%s" % (n["interface"], n["type"],
                                    n["operstate"], n["driver"])
            for n in net) or "none detected") +
            ". If Wi-Fi is missing, check missing firmware with "
            "`sagarmatha-hardware firmware`. Saved Wi-Fi passwords "
            "are never shown.")
    elif any(w in q for w in ("gpu", "graphics", "display",
                              "ग्राफिक्स")):
        g = gpu_info(sys)
        body = "GPU: " + (", ".join(
            "%s driver=%s" % (x["vendor"] or x["vendor_id"],
                              x["driver"]) for x in g["gpus"])
            or "none detected") + ". " + (
            g["gpus"][0]["acceleration_note"] if g["gpus"] else "")
    elif any(w in q for w in ("sound", "audio", "speaker",
                              "आवाज", "ध्वनि")):
        a = audio_info(proc)
        body = ("Audio cards: " + (", ".join(
            c["description"] for c in a["cards"]) or "none") +
            ". " + a["note"] + ".")
    elif any(w in q for w in ("battery", "power", "ब्याट्री")):
        p = power_info(sys)
        body = "Power: " + (", ".join(
            "%s %s %s%% health=%s" % (
                s["name"], s["status"], s["capacity_percent"],
                s["health_percent"]) for s in p["supplies"])
            or "no battery (desktop/VM)") + "."
    elif any(w in q for w in ("hot", "heat", "overheat", "तातो")):
        p = power_info(sys)
        body = "Thermal: " + (", ".join(
            "%s %s C" % (t["type"] or t["zone"], t["temp_c"])
            for t in p["thermal"]) or "no sensors exposed") + "."
    elif any(w in q for w in ("ssd", "disk", "storage", "डिस्क")):
        body = "Storage: " + (", ".join(
            "%s %s %s" % (d["device"], d["type"], d["model"])
            for d in storage_devices(sys, proc)) or "none") + (
            ". SMART: `sagarmatha-hardware smart /dev/sda` "
            "(read-only, may need root).")
    else:
        d = diagnose(sys, proc)
        body = " ".join("%s: %s" % (f["severity"], f["title"])
                        for f in d["findings"])
    if nepali:
        body += " (थप विवरण: sagarmatha-hardware diagnose)"
    return body


def overview(sys=SYS, proc=PROC):
    return {
        "cpu": cpu_info(proc, sys),
        "memory": memory_info(proc),
        "machine": dmi_info(sys),
        "gpu": gpu_info(sys),
        "storage": storage_devices(sys, proc),
        "network": network_devices(sys),
        "bluetooth": bluetooth_info(sys),
        "audio": audio_info(proc),
        "power": power_info(sys),
        "usb": usb_devices(sys),
        "input": input_devices(proc),
        "drivers": driver_status(sys),
        "note": "read-only detection; no driver installed, no "
                "firmware flashed, serials/MACs not reported",
    }
