import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
os.environ.setdefault("DATA_DIR", "/tmp/bishal-os-web-test")
import server  # noqa: E402


class QemuCmd(unittest.TestCase):
    def cmd(self, mode, kvm=True, firmware="uefi"):
        return server.build_qemu_cmd(mode, kvm=kvm, firmware=firmware)

    def test_install_boots_cdrom_with_disk(self):
        c = " ".join(self.cmd("install"))
        self.assertIn("media=cdrom", c)
        self.assertIn("order=d", c)
        self.assertIn("disk.qcow2", c)

    def test_installed_boots_disk_without_cdrom(self):
        c = " ".join(self.cmd("installed"))
        self.assertNotIn("cdrom", c)
        self.assertIn("order=c", c)

    def test_kvm_vs_tcg(self):
        self.assertIn("host", self.cmd("live", kvm=True))
        tcg = " ".join(self.cmd("live", kvm=False))
        self.assertIn("tcg", tcg)
        self.assertNotIn("-enable-kvm", tcg)

    def test_uefi_pflash_and_bios_without(self):
        self.assertIn("pflash", " ".join(self.cmd("live", firmware="uefi")))
        self.assertNotIn("pflash", " ".join(self.cmd("live", firmware="bios")))

    def test_vnc_localhost_and_tablet(self):
        c = " ".join(self.cmd("live"))
        self.assertIn("vnc=127.0.0.1:0", c)  # never exposed directly
        self.assertIn("usb-tablet", c)

    def test_bad_mode_rejected(self):
        with self.assertRaises(ValueError):
            self.cmd("bogus")

    def test_reset_needs_confirm(self):
        code, _ = server.VM().reset_disk("yes")
        self.assertEqual(code, 400)

    def test_start_missing_iso_is_400_not_crash(self):
        vm = server.VM()
        old = server.ISO_PATH
        server.ISO_PATH = Path("/nonexistent/bishal-os.iso")
        try:
            code, obj = vm.start("install")
        finally:
            server.ISO_PATH = old
        self.assertEqual(code, 400)
        self.assertIn("ISO not found", obj["error"])


if __name__ == "__main__":
    unittest.main()
