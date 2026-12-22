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
    assert 'button-icon" type="string" value="/usr/share/pixmaps/bishal-os.png"' in panel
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
    assert "SetOpacity" in sc and "mark.png" in sc and "logo.svg" not in sc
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
def test_hook_dual_builder_locations():
    # Old live-build 3.0~a57 globs hooks/*.chroot; modern Bookworm
    # live-build only runs hooks/normal/*.hook.chroot. Run #6
    # (modern builder) shipped unbranded because only the old
    # location existed. Both copies must exist and stay identical.
    old=R/"build/config/hooks/9999-bishal-branding.chroot"
    new=R/"build/config/hooks/normal/9999-bishal-branding.hook.chroot"
    assert old.exists() and new.exists()
    assert old.read_bytes()==new.read_bytes(), "hook copies diverged"
    for h in (old,new):
        subprocess.run(["sh","-n",str(h)],check=True)
    hook=old.read_text()
    # Branding surfaces the hook owns
    for s in ['PRETTY_NAME="Bishal OS 1.0 (Sagarmatha)"',"ID=bishalos",
              "LOGO=bishal-os","lightdm-gtk-greeter.conf","Materia-dark",
              "xfce4-panel.xml","xfce4-desktop.xml"]:
        assert s in hook, s
    # Exec-bit guarantee for shipped commands (connector push
    # strips modes; bishal-profile runs from autostart)
    for s in ["chmod +x /usr/local/bin/bishal-theme",
              "chmod +x /usr/local/bin/bishal-profile",
              "chmod +x /usr/local/bin/bishal-ai",
              "chmod +x /usr/local/sbin/bishal-firstboot"]:
        assert s in hook, s
def test_dconf_in_core_for_light():
    # Core list is never disabled by select-edition, so packages
    # here reach Light too. Plank profile settings need them.
    pkgs=(R/"build/config/package-lists/bishal-os.list.chroot").read_text()
    for p in ["dconf-cli","dconf-service","libglib2.0-bin","plank"]:
        assert ("\n"+p+"\n") in pkgs, p

def test_run7_defects():
    hook=(R/"build/config/hooks/9999-bishal-branding.chroot").read_text()
    # MOTD Bishal, not Debian
    assert "/etc/motd" in hook and "Bishal OS 1.0 (Sagarmatha)" in hook
    assert "Debian" not in (INC/"etc/motd").read_text()
    # Plymouth PNG decoded in hook + splash cmdline + theme conf
    for s in ["logo.png","base64 -d","plymouthd.conf","Theme=bishal-os",
              'GRUB_CMDLINE_LINUX_DEFAULT="quiet splash"',"whiskermenu-1.rc",
              "button-title=Bishal OS"]:
        assert s in hook, s
    # Boot header: theme override without splash/theme image
    th=(R/"build/config/bootloaders/grub-pc/theme.cfg").read_text()
    assert "splash.png" not in th.replace("# splash.png","") or "no live-build" in th
    assert "set theme=" not in th and "background_image" not in th
    # Profile apply re-asserts whisker branding
    prof=(INC/"usr/local/bin/bishal-profile").read_text()
    assert "/plugins/plugin-1/button-icon" in prof

def test_plymouth_logo_visible_run8():
    # Run #8: navy splash, logo invisible. Root cause proven from
    # installed initramfs: theme+logo.png present, but script called
    # Plymouth.GetBootProgress() which does not exist in script.so,
    # erroring refresh every frame. Logo was also palette PNG.
    import base64, re, struct
    sc=(INC/"usr/share/plymouth/themes/bishal-os/bishal-os.script").read_text()
    assert "Plymouth.GetBootProgress()" not in sc
    assert "logo.sprite.SetOpacity(1)" in sc
    assert "SetBootProgressFunction" in sc and "Math.Clamp" in sc
    hook=(R/"build/config/hooks/normal/9999-bishal-branding.hook.chroot").read_text()
    m=re.search(r"base64 -d > /usr/share/plymouth/themes/bishal-os/logo\.png <<'EOS'\n(.*?)\nEOS",hook,re.S)
    png=base64.b64decode(m.group(1))
    assert png[:8]==b"\x89PNG\r\n\x1a\n"
    w,h=struct.unpack(">II",png[16:24]); bitdepth,colortype=png[24],png[25]
    assert (w,h)==(256,256) and bitdepth==8 and colortype==6, (w,h,bitdepth,colortype)

def test_plymouth_animated_premium():
    # Animated premium splash v4 (photorealistic dawn): photo
    # background cover-fit + slow pan, drifting mist, hero peaks,
    # hairline real progress bar. Only verified script-plugin API;
    # progress solely via SetBootProgressFunction (run #8 lesson).
    import base64, re, struct
    sc=(INC/"usr/share/plymouth/themes/bishal-os/bishal-os.script").read_text()
    assert "Plymouth.GetBootProgress" not in sc
    for s in ["SetRefreshFunction","SetBootProgressFunction","SetQuitFunction",
              "bg.png","mist.png","mark.png","sun.png","glow.png",
              "wordmark.png",
              "bar-track.png","bar-fill.png","dot.png",
              "Crop(0, 0,","Math.Clamp","progress_target","progress_shown",
              "logo.frames[","sun.frames[","ease_out","edge.sprite",
              "bg.sprite","mist.sprite","bg_scale_w","bg_pan_x"]:
        assert s in sc, s
    # Every asset embedded base64 in BOTH hooks, RGBA (color type 6),
    # byte-identical to the generated theme file.
    hooks=[R/"build/config/hooks/9999-bishal-branding.chroot",
           R/"build/config/hooks/normal/9999-bishal-branding.hook.chroot"]
    assert hooks[0].read_bytes()==hooks[1].read_bytes()
    theme=INC/"usr/share/plymouth/themes/bishal-os"
    for name in ["bg.png","mist.png","mark.png","sun.png","glow.png",
                 "wordmark.png","bar-track.png","bar-fill.png",
                 "dot.png"]:
        for h in hooks:
            m=re.search(r"base64 -d > /usr/share/plymouth/themes/bishal-os/"
                        +re.escape(name)+r" <<'EOS'\n(.*?)\nEOS",h.read_text(),re.S)
            assert m, (name,h)
            png=base64.b64decode(m.group(1))
            assert png[:8]==b"\x89PNG\r\n\x1a\n" and png[24]==8 and png[25]==6, name
            assert png==(theme/name).read_bytes(), name
    # Generator is the reproducible source of the assets
    assert (R/"scripts/make_plymouth_assets.py").exists()

def test_branding_az_surfaces():
    # A-Z audit 2026-12-22: no stock visible branding left in code.
    # neofetch: branded ascii + config in skel (new/live/installed users)
    nf=(INC/"etc/skel/.config/neofetch/config.conf").read_text()
    assert "neofetch-ascii.txt" in nf and 'image_backend="ascii"' in nf
    assert "BISHAL OS" in (INC/"usr/share/bishal-os/neofetch-ascii.txt").read_text()
    # About/Settings overrides replace stock Xfce titles
    about=(INC/"usr/share/applications/xfce4-about.desktop").read_text()
    assert "Name=About Bishal OS" in about and "About Xfce" not in about
    sett=(INC/"usr/share/applications/xfce4-settings-manager.desktop").read_text()
    assert "Name=Bishal OS Settings" in sett
    assert "Exec=xfce4-settings-manager" in sett
    # Firefox homepage + default apps
    import json
    pol=json.loads((INC/"usr/lib/firefox-esr/distribution/policies.json").read_text())
    assert "bishal-os" in pol["policies"]["Homepage"]["URL"]
    mime=(INC/"etc/xdg/mimeapps.list").read_text()
    for s in ["firefox-esr.desktop","thunar.desktop","vlc.desktop"]:
        assert s in mime, s
    # No visible Debian wording in shipped app entries / About text
    for d in (INC/"usr/share/applications").glob("*.desktop"):
        assert "Debian" not in d.read_text(), d.name
    assert "Debian" not in (INC/"usr/share/bishal-os/README").read_text()
    # Identity surfaces
    assert (INC/"etc/hostname").read_text().strip()=="bishal-os"
    assert "Bishal OS" in (INC/"etc/motd").read_text()
    assert "bishal-os" in (INC/"etc/profile.d/bishal-prompt.sh").read_text()

if __name__=="__main__":
    for n,f in sorted(globals().items()):
        if n.startswith("test_"): f(); print("PASS",n)
