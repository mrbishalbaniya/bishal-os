#!/usr/bin/env python3
"""Sagarmatha Hardware Manager tests: parsers + fake sysfs tree."""
import os
import sys
import tempfile

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(
    ROOT, "build/config/includes.chroot/usr/lib/bishal-os"))
import sagarmatha_hardware as hw

PASS = []


def check(name, cond):
    assert cond, name
    PASS.append(name)


cpu = hw.parse_cpuinfo(
    "processor\t: 0\nmodel name\t: Test CPU\n"
    "processor\t: 1\nmodel name\t: Test CPU\n")
check("cpu parse", cpu == {"model": "Test CPU", "logical_cores": 2})

mem = hw.parse_meminfo("MemTotal: 8000000 kB\n"
                       "MemAvailable: 2000000 kB\n"
                       "SwapTotal: 1000000 kB\n")
check("mem parse", mem["used_percent"] == 75.0
      and mem["total_bytes"] == 8000000 * 1024)

cards = hw.parse_asound_cards(
    " 0 [PCH            ]: HDA-Intel - HDA Intel PCH\n"
    " 1 [HDMI           ]: HDA-Intel - HDA ATI HDMI\n")
check("asound parse", len(cards) == 2 and cards[0]["id"] == "PCH")

dmesg = ("[ 1.0] iwlwifi 0000:00:14.3: firmware: failed to load "
         "iwlwifi-ty-a0-gf-a0-89.ucode (-2)\n"
         "[ 1.1] Direct firmware load for rtlwifi/rtl8821c_fw.bin "
         "failed with error -2\n"
         "[ 1.2] Direct firmware load for rtlwifi/rtl8821c_fw.bin "
         "failed with error -2\n")
miss = hw.parse_missing_firmware(dmesg)
check("missing firmware parse+dedup+hints", len(miss) == 2
      and miss[0]["package_hint"] == "firmware-iwlwifi"
      and miss[1]["package_hint"] == "firmware-realtek")
check("firmware hint fallback",
      hw.firmware_hint("unknown/blob.bin")
      == "firmware-misc-nonfree")

check("smart parse", hw.parse_smart_health(
    "SMART overall-health: PASSED") == "PASSED"
    and hw.parse_smart_health("FAILED!") == "FAILED"
    and hw.parse_smart_health("") is None)
for bad in ("/dev/sda; rm -rf /", "sda", "/dev/loop0", ""):
    try:
        hw.smart_status(bad)
        check("smart rejects %r" % bad, False)
    except hw.HardwareError:
        pass
check("smart rejects bad devices", True)


def w(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        f.write(text)


with tempfile.TemporaryDirectory() as td:
    sysr, procr = os.path.join(td, "sys"), os.path.join(td, "proc")
    # PCI: Intel GPU with driver, Realtek NIC without driver
    for addr, vendor, device, klass, driver in (
            ("0000:00:02.0", "0x8086", "0x9a49", "0x030000", "i915"),
            ("0000:03:00.0", "0x10ec", "0x8168", "0x020000", None)):
        base = "bus/pci/devices/" + addr
        w(sysr, base + "/vendor", vendor)
        w(sysr, base + "/device", device)
        w(sysr, base + "/class", klass)
        if driver:
            drv = os.path.join(sysr, "bus/pci/drivers", driver)
            os.makedirs(drv, exist_ok=True)
            os.symlink(drv, os.path.join(sysr, base, "driver"))
    pci = hw.pci_devices(sysr)
    check("pci detect", len(pci) == 2
          and pci[0]["vendor"] == "Intel"
          and pci[0]["class"] == "display"
          and pci[0]["driver"] == "i915"
          and pci[1]["driver"] is None)
    gpu = hw.gpu_info(sysr)
    check("gpu detect", len(gpu["gpus"]) == 1
          and "driver bound" in gpu["gpus"][0]["acceleration_note"])
    drv = hw.driver_status(sysr)
    check("unbound driver flagged",
          len(drv["pci_without_driver"]) == 1
          and drv["pci_without_driver"][0]["vendor"] == "Realtek")

    w(sysr, "block/nvme0n1/size", "500118192")
    w(sysr, "block/nvme0n1/queue/rotational", "0")
    w(sysr, "block/nvme0n1/removable", "0")
    w(sysr, "block/nvme0n1/device/model", "Test NVMe")
    w(sysr, "block/loop0/size", "100")
    w(procr, "mounts", "/dev/nvme0n1p2 / ext4 rw 0 0\n")
    disks = hw.storage_devices(sysr, procr)
    check("storage detect", len(disks) == 1
          and disks[0]["type"] == "NVMe"
          and disks[0]["size_bytes"] == 500118192 * 512
          and disks[0]["mounts"] == ["/"])

    w(sysr, "class/net/wlan0/operstate", "up")
    os.makedirs(os.path.join(sysr, "class/net/wlan0/phy80211"))
    w(sysr, "class/net/lo/operstate", "unknown")
    net = hw.network_devices(sysr)
    check("wifi detect", [n["type"] for n in net]
          == ["loopback", "wifi"] or
          {n["interface"]: n["type"] for n in net}
          == {"lo": "loopback", "wlan0": "wifi"})

    w(sysr, "class/power_supply/BAT0/type", "Battery")
    w(sysr, "class/power_supply/BAT0/status", "Discharging")
    w(sysr, "class/power_supply/BAT0/capacity", "55")
    w(sysr, "class/power_supply/BAT0/charge_full", "3000")
    w(sysr, "class/power_supply/BAT0/charge_full_design", "5000")
    w(sysr, "class/thermal/thermal_zone0/type", "x86_pkg_temp")
    w(sysr, "class/thermal/thermal_zone0/temp", "92000")
    power = hw.power_info(sysr)
    check("battery health+thermal",
          power["supplies"][0]["health_percent"] == 60.0
          and power["thermal"][0]["temp_c"] == 92.0)

    w(procr, "meminfo", "MemTotal: 8000000 kB\n"
                        "MemAvailable: 4000000 kB\n")
    w(procr, "asound/cards", " 0 [PCH ]: HDA-Intel\n")
    diag = hw.diagnose(sysr, procr, root=td)
    titles = [f["title"] for f in diag["findings"]]
    check("diagnose findings", "PCI device without a driver"
          in titles and "Battery health is low" in titles
          and "High temperature" in titles)

    w(sysr, "firmware/dmi/id/sys_vendor", "TestVendor")
    w(sysr, "firmware/dmi/id/product_name", "TestBook")
    w(sysr, "firmware/dmi/id/product_serial", "SECRET123")
    dmi = hw.dmi_info(sysr)
    check("dmi no serial", dmi["vendor"] == "TestVendor"
          and "SECRET123" not in str(dmi))

    check("explain wifi nepali",
          "wlan0" in hw.explain("वाइफाइ किन चल्दैन", sysr, procr))
    check("explain gpu", "Intel" in hw.explain("gpu driver?",
                                               sysr, procr))

src = open(os.path.join(
    ROOT, "build/config/includes.chroot/usr/lib/bishal-os",
    "sagarmatha_hardware.py")).read()
check("no shell=True", "shell=True" not in src)
check("no install/flash execution",
      "apt-get install" not in src and "fwupdmgr update" not in src
      and "mkfs" not in src)
check("no serial reporting", "product_serial" not in src
      and "board_serial" not in src)

pkgs = open(os.path.join(
    ROOT, "build/config/package-lists/hardware.list.chroot")).read()
check("hardware packages declared",
      all(p in pkgs for p in ("pciutils", "usbutils",
                              "smartmontools", "fwupd",
                              "alsa-utils", "firmware-iwlwifi")))
hooks = [open(os.path.join(ROOT, "build/config/hooks", p)).read()
         for p in ("9999-bishal-branding.chroot",
                   "normal/9999-bishal-branding.hook.chroot")]
check("hooks chmod + identical", hooks[0] == hooks[1]
      and "sagarmatha-hardware" in hooks[0])

print("ALL PASS (%d checks)" % len(PASS))
