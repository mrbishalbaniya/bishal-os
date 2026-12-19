import pathlib, subprocess, tempfile, os
R=pathlib.Path(__file__).resolve().parents[1]
INC=R/"build/config/includes.chroot"
def test_logo_everywhere():
    for p in ["usr/share/icons/hicolor/scalable/apps/bishal-os.svg",
              "usr/share/icons/hicolor/scalable/places/start-here.svg",
              "usr/share/icons/hicolor/scalable/places/distributor-logo.svg",
              "usr/share/pixmaps/bishal-os.svg",
              "usr/share/plymouth/themes/bishal-os/logo.svg"]:
        assert (INC/p).exists(), p
    panel=(INC/"etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml").read_text()
    assert 'button-icon" type="string" value="bishal-os"' in panel
    hook=(R/"build/config/hooks/9999-bishal-branding.chroot").read_text()
    assert "LOGO=bishal-os" in hook and "Materia-dark" in hook
    assert "desktop-background" in hook and "sagarmatha-3d.jpg" in hook
    assert "plymouth-set-default-theme bishal-os" in hook
def test_no_debian_wallpaper_text():
    assert "Debian 12" not in (R/"scripts/make_wallpaper.py").read_text()
    desk=(INC/"etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-desktop.xml").read_text()
    assert "monitorVirtual-1" in desk and desk.count("bishal-os.jpg")>=40
    assert "xfce-teal" not in desk
def test_plymouth():
    th=(INC/"usr/share/plymouth/themes/bishal-os/bishal-os.plymouth").read_text()
    assert "ModuleName=script" in th
    sc=(INC/"usr/share/plymouth/themes/bishal-os/bishal-os.script").read_text()
    assert "SetOpacity" in sc and "logo.svg" in sc
    pkgs=(R/"build/config/package-lists/bishal-os.list.chroot").read_text()
    assert "\nplymouth\n" in pkgs and "plymouth-themes" in pkgs
    assert (INC/"etc/initramfs-tools/hooks/bishal-plymouth").exists()
def test_firstboot_removes_install_icon():
    with tempfile.TemporaryDirectory() as td:
        root=pathlib.Path(td)
        (root/"home/bishal/Desktop").mkdir(parents=True)
        (root/"home/bishal/Desktop/Install Bishal OS.desktop").write_text("x")
        (root/"home/bishal/Desktop/WELCOME.txt").write_text("x")
        (root/"etc").mkdir(); (root/"etc/passwd").write_text("bishal:x:1000:1000::/home/bishal:/bin/bash\n")
        (root/"etc/shadow").write_text("bishal:!:19000:0:99999:7:::\n")
        cmd=root/"cmdline"; cmd.write_text("quiet splash")
        env=dict(os.environ,BISHAL_FIRSTBOOT_ROOT=td,BISHAL_FIRSTBOOT_CMDLINE=str(cmd))
        subprocess.run(["sh",str(INC/"usr/local/sbin/bishal-firstboot")],env=env,check=True)
        assert not (root/"home/bishal/Desktop/Install Bishal OS.desktop").exists()
        assert not (root/"home/bishal/Desktop/WELCOME.txt").exists()
if __name__=="__main__":
    for n,f in sorted(globals().items()):
        if n.startswith("test_"): f(); print("PASS",n)
