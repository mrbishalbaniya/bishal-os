"""Quick wins (IMPROVEMENTS-2026-12-23 #1/#2/#3/#4/#10): zram,
earlyoom, needrestart, fstrim/fwupd timers, boot evidence.
Both editions: packages live in the core list every edition uses."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
INC = ROOT / "build/config/includes.chroot"


def read(p):
    return (ROOT / p).read_text()


class QuickWins(unittest.TestCase):
    def test_packages_in_core_list_both_editions(self):
        core = read("build/config/package-lists/bishal-os.list.chroot")
        for pkg in ("systemd-zram-generator", "earlyoom", "needrestart"):
            self.assertIn("\n" + pkg + "\n", "\n" + core)

    def test_zram_config(self):
        conf = (INC / "etc/systemd/zram-generator.conf").read_text()
        self.assertIn("zram-size = min(ram / 2, 4096)", conf)
        self.assertIn("compression-algorithm = zstd", conf)
        sysctl = (INC / "etc/sysctl.d/90-bishal-zram.conf").read_text()
        for kv in ("vm.swappiness = 180", "vm.page-cluster = 0",
                   "vm.watermark_scale_factor = 125"):
            self.assertIn(kv, sysctl)

    def test_earlyoom_avoids_session(self):
        conf = (INC / "etc/default/earlyoom").read_text()
        self.assertIn("-m 5 -s 10", conf)
        self.assertIn("xfce4-session", conf)
        self.assertIn("firefox", conf)

    def test_needrestart_list_mode(self):
        conf = (INC / "etc/needrestart/conf.d/90-bishal-os.conf").read_text()
        self.assertIn("$nrconf{restart} = 'l';", conf)

    def test_timers_preset(self):
        preset = (INC / "etc/systemd/system-preset/80-bishal-os.preset").read_text()
        for unit in ("fstrim.timer", "fwupd-refresh.timer",
                     "earlyoom.service", "bishal-boot-evidence.service"):
            self.assertIn("enable " + unit, preset)

    def test_boot_evidence_script_and_service(self):
        script = (INC / "usr/local/bin/bishal-boot-evidence").read_text()
        for needle in ("systemd-analyze time", "critical-chain",
                       "systemd-analyze blame", "systemd-analyze plot",
                       "BOOT-EVIDENCE"):
            self.assertIn(needle, script)
        svc = (INC / "etc/systemd/system/bishal-boot-evidence.service").read_text()
        self.assertIn("ExecStart=/usr/local/bin/bishal-boot-evidence", svc)

    def test_boot_evidence_permission_fallback(self):
        # Gate #13: root service file + manual user run = Permission denied.
        script = (INC / "usr/local/bin/bishal-boot-evidence").read_text()
        self.assertIn('[ ! -w "$OUT/boot-evidence.txt" ]', script)
        self.assertIn("chmod 0644", script)
        svc = (INC / "etc/systemd/system/bishal-boot-evidence.service").read_text()
        self.assertIn("LogsDirectory=bishal-os", svc)
        self.assertIn("UMask=0022", svc)

    def test_debian13_trixie_config(self):
        for f in ("build/config/bootstrap", "build/config/binary"):
            self.assertNotIn("bookworm", read(f))
            self.assertIn("trixie", read(f))
        sec = (INC / "etc/apt/sources.list.d/bookworm-security.list").read_text()
        self.assertIn("trixie-security", sec)
        core = read("build/config/package-lists/bishal-os.list.chroot")
        self.assertIn("\nfastfetch\n", "\n" + core)
        self.assertNotIn("materia-gtk-theme", core)

    def test_gate_hook(self):
        gate = read("scripts/ci-install-gate.sh")
        self.assertIn("06-boot-evidence.png", gate)
        self.assertIn("BOOT-EVIDENCE", gate)


if __name__ == "__main__":
    unittest.main()


class ExecBitsHook(unittest.TestCase):
    def test_generic_exec_bits_hook(self):
        # Gate #11 root cause: connector push drops exec bit (100644) and
        # the branding hook's hand list missed bishal-boot-evidence.
        hook = read("build/config/hooks/normal/"
                    "9998-bishal-exec-bits.hook.chroot")
        self.assertIn("/usr/local/bin", hook)
        self.assertIn("/usr/local/sbin", hook)
        self.assertIn("chmod 0755", hook)
