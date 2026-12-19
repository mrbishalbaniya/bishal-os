import pathlib, re
R = pathlib.Path(__file__).resolve().parents[1]
LISTS = R / "build/config/package-lists"
BOOTLOADERS = {"grub-pc", "grub-pc-bin", "grub-efi-amd64",
               "grub-efi-amd64-bin", "grub-efi-amd64-signed",
               "shim-signed", "grub-efi", "grub"}

def pkgs(p):
    return [l.strip() for l in p.read_text().splitlines()
            if l.strip() and not l.strip().startswith("#")]

def test_no_bootloader_in_live_fs():
    for f in LISTS.glob("*.list.chroot"):
        bad = BOOTLOADERS & set(pkgs(f))
        assert not bad, f"{f.name} ships {bad} in live fs"
    assert pkgs(LISTS / "uefi.list.chroot") == []

def test_pool_lists_separate_and_complete():
    pc = set(pkgs(LISTS / "grub-pc.list.binary"))
    efi = set(pkgs(LISTS / "grub-efi.list.binary"))
    assert {"grub-pc", "grub-pc-bin", "grub-common", "grub2-common"} <= pc
    assert {"grub-efi-amd64", "grub-efi-amd64-bin",
            "grub-efi-amd64-signed", "shim-signed", "efibootmgr",
            "grub-common", "grub2-common"} <= efi
    # Conflicting bootloaders must never share one list file:
    # live-build runs one apt transaction per .list.binary file.
    assert "grub-efi-amd64" not in pc and "grub-pc" not in efi

def test_no_apt_pin_blocking_installer():
    prefs = R / "build/config/includes.chroot/etc/apt/preferences.d"
    for f in prefs.glob("*"):
        assert "grub-pc" not in f.read_text() and "grub-efi" not in f.read_text(), f

def test_hostname_preset():
    pre = (R / "build/config/includes.installer/preseed.cfg").read_text()
    assert "d-i netcfg/get_hostname string bishal-os" in pre
    inst = (R / "build/config/includes.binary/isolinux/install.cfg").read_text()
    assert "netcfg/get_hostname=bishal-os" in inst
    assert " hostname=" not in inst  # kernel >=6.0 consumes the alias
    binary = (R / "build/config/binary").read_text()
    assert 'LB_BOOTAPPEND_INSTALL="netcfg/get_hostname=bishal-os"' in binary

def test_grub_menu_branding_placeholders():
    grub = (R / "build/config/bootloaders/grub-pc/grub.cfg").read_text()
    assert "Bishal OS 1.0 (Sagarmatha) Live" in grub
    assert "@LINUX_LIVE@" not in grub  # generated "Live system" label
    known = {"@KERNEL_LIVE@", "@INITRD_LIVE@", "@APPEND_LIVE@",
             "@LB_BOOTAPPEND_LIVE_FAILSAFE@", "@ENABLE_INSTALL_MENU@",
             "@ENABLE_MEMTEST@", "@KERNEL_GI@", "@INITRD_GI@",
             "@KERNEL_DI@", "@INITRD_DI@", "@APPEND_INSTALL@"}
    for f in (R / "build/config/bootloaders/grub-pc").glob("*.cfg"):
        used = set(re.findall(r"@[A-Z_]+@", f.read_text()))
        assert used <= known, f"{f.name}: unknown placeholders {used-known}"
    for name in ("install_start_gui.cfg", "install_start_text.cfg"):
        assert "Install Bishal OS" in (R / "build/config/bootloaders/grub-pc" / name).read_text()

def test_workflow_requirements_documented():
    doc = (R / "docs/engineering/UEFI-GRUB-FIX.md").read_text()
    for needle in ("includes.installer", "bootloaders",
                   "--bootappend-install", "not proven"):
        assert needle in doc, needle

if __name__ == "__main__":
    for n, f in sorted(globals().items()):
        if n.startswith("test_"):
            f(); print("PASS", n)
