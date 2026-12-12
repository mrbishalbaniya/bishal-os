#!/usr/bin/env python3
"""Fix Bishal OS squashfs: restore packages removed by the live-config-sysvinit
transaction (systemd-sysv, lightdm, network-manager, policykit-1, ...) and
remove sysvinit-core + live-config-sysvinit. Runs under ONE fakeroot session
so ownership metadata is recorded for mksquashfs."""
import os, re, subprocess, sys, shutil

ROOT = "/home/hatch/workspace/bishal-os/sq-root2"
CACHE = "/home/hatch/workspace/bishal-os/cache-home"
SQ = "/home/hatch/workspace/bishal-os/binary-home/live/filesystem.squashfs"
TOOLS = "/home/hatch/workspace/bishal-os/host-tools/usr/bin"

INSTALL = [
    ("lightdm", f"{CACHE}/packages.binary/lightdm_1.26.0-8+deb12u1_amd64.deb"),
    ("systemd-sysv", f"{CACHE}/packages_chroot/systemd-sysv_252.39-1~deb12u2_amd64.deb"),
    ("network-manager", f"{CACHE}/packages_chroot/network-manager_1.42.4-1+deb12u1_amd64.deb"),
    ("network-manager-gnome", f"{CACHE}/packages_chroot/network-manager-gnome_1.30.0-2_amd64.deb"),
    ("policykit-1", f"{CACHE}/packages_chroot/policykit-1_122-3_amd64.deb"),
    ("polkitd", f"{CACHE}/packages_chroot/polkitd_122-3_amd64.deb"),
    ("libpam-systemd", f"{CACHE}/packages_chroot/libpam-systemd_252.39-1~deb12u2_amd64.deb"),
    ("dbus-user-session", f"{CACHE}/packages_chroot/dbus-user-session_1.14.10-1~deb12u1_amd64.deb"),
    ("gnome-keyring", f"{CACHE}/packages_chroot/gnome-keyring_42.1-1+b2_amd64.deb"),
    ("rtkit", f"{CACHE}/packages_chroot/rtkit_0.13-5_amd64.deb"),
    ("colord", f"{CACHE}/packages_chroot/colord_1.4.6-2.2_amd64.deb"),
    ("modemmanager", f"{CACHE}/packages_chroot/modemmanager_1.20.4-1_amd64.deb"),
    ("light-locker", f"{CACHE}/packages_chroot/light-locker_1.8.0-3_amd64.deb"),
    ("xdg-desktop-portal-gtk", f"{CACHE}/packages_chroot/xdg-desktop-portal-gtk_1.14.1-1_amd64.deb"),
    ("gcr", f"{CACHE}/packages_chroot/gcr_3.41.1-1+b1_amd64.deb"),
    ("pinentry-gnome3", f"{CACHE}/packages_chroot/pinentry-gnome3_1.2.1-1_amd64.deb"),
    ("policykit-1-gnome", f"{CACHE}/packages_chroot/policykit-1-gnome_0.105-8_amd64.deb"),
    ("xiccd", f"{CACHE}/packages_chroot/xiccd_0.3.0-2_amd64.deb"),
    ("live-config-systemd", "/home/hatch/workspace/bishal-os/live-config-systemd_11.0.3+nmu1_all.deb"),
]
# --- extra packages: dependencies also removed by the bad transaction ---
def find_deb(pkg):
    for d in (f"{CACHE}/packages.binary", f"{CACHE}/packages_chroot", "/home/hatch/workspace/bishal-os"):
        for f in sorted(os.listdir(d)):
            if (f.startswith(pkg + "_") or f.startswith("dl-" + pkg + "_")) and f.endswith(".deb"):
                return os.path.join(d, f)
    raise FileNotFoundError(pkg)
EXTRA_PKGS = [
    "colord-data", "libayatana-appindicator3-1", "libbluetooth3",
    "libcolorhug2", "libdbus-glib-1-2", "libduktape207", "libgcr-ui-3-1",
    "libgusb2", "libmbim-glib4", "libmbim-proxy", "libmm-glib0", "libndp0",
    "libnm0", "libnma0", "libqmi-glib5", "libqmi-proxy", "libqrtr-glib0",
    "libteamdctl0", "p11-kit", "pkexec", "xdg-desktop-portal",
    "lsb-base", "xterm", "libreoffice-core-nogui", "usrmerge",
]
INSTALL += [(pkg, find_deb(pkg)) for pkg in EXTRA_PKGS]
REMOVE = ["sysvinit-core", "live-config-sysvinit"]

def sh(cmd, check=True):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if check and r.returncode != 0:
        print("FAILED:", cmd, "\n", r.stdout, r.stderr)
        sys.exit(1)
    return r

def dpkg_deb_field(deb, field=None):
    args = ["dpkg-deb", "-f", deb] + ([field] if field else [])
    r = subprocess.run(args, capture_output=True, text=True, check=True)
    return r.stdout.strip()

def control_fields(deb):
    out = subprocess.run(["dpkg-deb", "-f", deb], capture_output=True, text=True, check=True).stdout
    fields = {}
    cur = None
    for line in out.splitlines():
        if line.startswith(" ") and cur:
            fields[cur] += "\n" + line
        elif ":" in line:
            k, v = line.split(":", 1)
            cur = k.strip()
            fields[cur] = v.strip()
    return fields

# --- 1. re-extract current squashfs (populates fakeroot ownership DB) ---
print("== extracting squashfs")
sh(f"rm -rf {ROOT}")
sh(f"{TOOLS}/unsquashfs -d {ROOT} {SQ} 2>&1 | tail -1", check=False)

# --- 2. remove sysvinit-core + live-config-sysvinit files ---
print("== removing", REMOVE)
for pkg in REMOVE:
    listfile = f"{ROOT}/var/lib/dpkg/info/{pkg}.list"
    if os.path.exists(listfile):
        for line in open(listfile):
            p = line.strip()
            if not p or p in ("/.", "/"):
                continue
            # Never remove the usr-merge symlinks or real directories: the
            # .list files contain directory entries such as /lib and /sbin,
            # which are symlinks to usr/lib and usr/sbin in this image.
            if p in ("/lib", "/bin", "/sbin"):
                continue
            full = ROOT + p
            if os.path.isdir(full) and not os.path.islink(full):
                continue
            if os.path.isfile(full) or os.path.islink(full):
                os.unlink(full)
        # remove info files
        for f in os.listdir(f"{ROOT}/var/lib/dpkg/info"):
            if f == pkg or f.startswith(pkg + "."):
                os.unlink(f"{ROOT}/var/lib/dpkg/info/{f}")
    # also drop /etc/inittab (sysvinit-core conffile, unused under systemd)
    if pkg == "sysvinit-core" and os.path.exists(f"{ROOT}/etc/inittab"):
        os.unlink(f"{ROOT}/etc/inittab")

# --- 3. unpack install debs + generate dpkg info ---
print("== unpacking install debs")
info_dir = f"{ROOT}/var/lib/dpkg/info"
def copy_tree_merge(src, dst):
    """Copy a .deb's extracted tree into the image tree WITHOUT replacing
    the usr-merge symlinks (/lib, /sbin): create dirs via makedirs (which
    follows existing symlinks) and copy files/symlinks individually,
    preserving the .deb's recorded ownership (via fakeroot lstat)."""
    for dirpath, dirnames, filenames in os.walk(src):
        rel = os.path.relpath(dirpath, src)
        dstdir = dst if rel == "." else os.path.join(dst, rel)
        os.makedirs(dstdir, exist_ok=True)
        # copy dir mode/ownership from source dir
        st = os.lstat(dirpath)
        try:
            os.chown(dstdir, st.st_uid, st.st_gid)
        except PermissionError:
            pass
        for name in filenames:
            s = os.path.join(dirpath, name)
            d = os.path.join(dstdir, name)
            st = os.lstat(s)
            if os.path.islink(s):
                if os.path.lexists(d):
                    os.unlink(d)
                os.symlink(os.readlink(s), d)
                try:
                    os.lchown(d, st.st_uid, st.st_gid)
                except PermissionError:
                    pass
            else:
                shutil.copy2(s, d, follow_symlinks=False)
                try:
                    os.chown(d, st.st_uid, st.st_gid)
                except PermissionError:
                    pass
        # symlinks that appear as dirnames (os.walk lists them in dirnames
        # only if followlinks; default it does not descend, so handle here)
        for name in dirnames:
            s = os.path.join(dirpath, name)
            if os.path.islink(s):
                d = os.path.join(dstdir, name)
                st = os.lstat(s)
                if os.path.lexists(d):
                    os.unlink(d)
                os.symlink(os.readlink(s), d)
                try:
                    os.lchown(d, st.st_uid, st.st_gid)
                except PermissionError:
                    pass

for pkg, deb in INSTALL:
    assert os.path.exists(deb), f"missing deb {deb}"
    # Extract to a temp dir first, then merge-copy into the tree (see
    # copy_tree_merge: dpkg-deb -x / cp -a would replace the usr-merge
    # symlinks /lib and /sbin with real directories).
    tmpdir = f"/tmp/pkgx-{pkg}"
    sh(f"rm -rf {tmpdir}; dpkg-deb -x {deb} {tmpdir}")
    copy_tree_merge(tmpdir, ROOT)
    # control files -> info/
    tmpctl = f"/tmp/ctrl-fix-{pkg}"
    sh(f"rm -rf {tmpctl}; dpkg-deb -e {deb} {tmpctl}")
    for f in os.listdir(tmpctl):
        if f == "control":
            continue
        shutil.copy(f"{tmpctl}/{f}", f"{info_dir}/{pkg}.{f}")
    # .list from dpkg-deb -c: path is the first field starting with "./"
    out = subprocess.run(["dpkg-deb", "-c", deb], capture_output=True, text=True, check=True).stdout
    entries = []
    for line in out.splitlines():
        idx = line.find(" ./")
        if idx < 0:
            continue
        path = line[idx + 1:].split(" -> ")[0]
        entries.append("/" + path[2:] if path.startswith("./") else path)
    with open(f"{info_dir}/{pkg}.list", "w") as fh:
        fh.write("\n".join(entries) + "\n")
    print(f"  unpacked {pkg} ({len(entries)} files)")

# --- 4. dpkg status update ---
print("== updating dpkg status")
status_path = f"{ROOT}/var/lib/dpkg/status"
text = open(status_path).read()
stanzas = [s for s in text.split("\n\n") if s.strip()]
by_pkg = {}
order = []
for s in stanzas:
    m = re.match(r"^Package:\s*(\S+)", s, re.M)
    if m:
        by_pkg[m.group(1)] = s
        order.append(m.group(1))
for pkg in REMOVE:
    by_pkg.pop(pkg, None)
    if pkg in order:
        order.remove(pkg)
for pkg, deb in INSTALL:
    fields = control_fields(deb)
    lines = [f"Package: {pkg}", "Status: install ok installed"]
    for k in ("Priority", "Section", "Installed-Size", "Maintainer", "Architecture",
              "Multi-Arch", "Source", "Version", "Replaces", "Provides", "Depends",
              "Pre-Depends", "Recommends", "Suggests", "Breaks", "Conflicts",
              "Enhances", "Homepage", "Description"):
        if k in fields:
            v = fields[k]
            if "\n" in v:
                lines.append(f"{k}: " + v.replace("\n", "\n "))
            else:
                lines.append(f"{k}: {v}")
    by_pkg[pkg] = "\n".join(lines)
    if pkg not in order:
        order.append(pkg)
with open(status_path, "w") as fh:
    fh.write("\n\n".join(by_pkg[p] for p in sorted(by_pkg)) + "\n")

# --- 5. postinst effects ---
print("== postinst effects")
# Fix any other 02770 dirs (umask-0007 artifact) -> 0755, so non-root users
# can traverse them (e.g. /usr/lib/policykit-1-gnome blocked bishal).
n2770 = 0
for dirpath, dirnames, filenames in os.walk(ROOT):
    try:
        mode = os.lstat(dirpath).st_mode & 0o7777
    except OSError:
        continue
    if mode in (0o0770, 0o2770):
        print(f"  fixing {dirpath} mode {oct(mode)}")
        os.chmod(dirpath, 0o755)
        n2770 += 1
print(f"  fixed {n2770} dirs with mode 0770/02770")
def lookup_uid(name):
    for line in open(f"{ROOT}/etc/passwd"):
        f = line.split(":")
        if f[0] == name:
            return f[2]
    raise KeyError(name)

def lookup_gid(name):
    for line in open(f"{ROOT}/etc/group"):
        f = line.split(":")
        if f[0] == name:
            return f[2]
    raise KeyError(name)

def chown(path, user, group=None):
    """chown by numeric uid:gid (host NSS lacks the image's system users)."""
    spec = lookup_uid(user)
    if group:
        spec += ":" + lookup_gid(group)
    sh(f"chown {spec} {ROOT}{path}")
def chmod(path, mode):
    sh(f"chmod {mode} {ROOT}{path}")
# lightdm
os.makedirs(f"{ROOT}/var/lib/lightdm", exist_ok=True)
chown("/var/lib/lightdm", "lightdm", "lightdm"); chmod("/var/lib/lightdm", "0750")
# network-manager
os.makedirs(f"{ROOT}/var/lib/NetworkManager", exist_ok=True)
chmod("/var/lib/NetworkManager", "0700")
# colord
os.makedirs(f"{ROOT}/var/lib/colord/icc", exist_ok=True)
chown("/var/lib/colord", "colord", "colord"); chown("/var/lib/colord/icc", "colord", "colord")
# polkitd perms
for d in ("/etc/polkit-1/rules.d", "/usr/share/polkit-1/rules.d", "/var/lib/polkit-1"):
    os.makedirs(f"{ROOT}{d}", exist_ok=True)
    chown(d, "polkitd", "root"); chmod(d, "0700")
chown("/usr/lib/polkit-1/polkit-agent-helper-1", "root", "root"); chmod("/usr/lib/polkit-1/polkit-agent-helper-1", "4755")
# scanner group for colord (add if missing)
grp = open(f"{ROOT}/etc/group").read()
if not re.search(r"^scanner:", grp, re.M):
    gids = [int(l.split(":")[2]) for l in grp.splitlines() if len(l.split(":")) > 2 and l.split(":")[2].isdigit()]
    gid = max([g for g in gids if g < 1000], default=100) + 1
    with open(f"{ROOT}/etc/group", "a") as fh:
        fh.write(f"scanner:x:{gid}:\n")
    print(f"  added scanner group gid {gid}")

# --- 5b. wallpaper: make the Bishal wallpaper the XFCE default ---
print("== wallpaper fix")
# (a) the desktop-base profile ships a competing xfce4-desktop.xml whose
# last-image wins over /etc/xdg's (its XDG dir precedes /etc/xdg); point
# it at the Bishal wallpaper too.
db = f"{ROOT}/usr/share/desktop-base/profiles/xdg-config/xfce4/xfconf/xfce-perchannel-xml/xfce4-desktop.xml"
if os.path.exists(db):
    t = open(db).read().replace("/usr/share/images/desktop-base/default", "/usr/share/backgrounds/bishal-os.jpg")
    open(db, "w").write(t)
    print("  desktop-base xfce4-desktop.xml -> bishal-os.jpg")
# (b) seed the live user's xfconf (takes precedence over all system
# defaults) and /etc/skel (for users created by the installer).
sysxml = open(f"{ROOT}/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-desktop.xml").read()
for base, owner in ((f"{ROOT}/home/bishal/.config", "1000:1000"), (f"{ROOT}/etc/skel/.config", None)):
    d = f"{base}/xfce4/xfconf/xfce-perchannel-xml"
    os.makedirs(d, exist_ok=True)
    with open(f"{d}/xfce4-desktop.xml", "w") as fh:
        fh.write(sysxml)
    if owner:
        # chown the .config dir itself too (not just xfce4/ below it):
        # a root-owned 0770 .config blocks the user from their own xfconf
        # and breaks xfce4-session ("Unable to load a failsafe session").
        sh(f"chown -R {owner} {base}")
        sh(f"chmod 755 {base}")
print("  seeded user + skel xfce4-desktop.xml")

# --- 6. systemd unit enablement (from [Install] of the installed packages' units) ---
print("== enabling systemd units")
unit_dirs = [f"{ROOT}/lib/systemd/system", f"{ROOT}/usr/lib/systemd/system"]
units = {}  # name -> full path
for pkg, deb in INSTALL:
    listfile = f"{info_dir}/{pkg}.list"
    for line in open(listfile):
        p = line.strip()
        if re.search(r"/(lib|usr/lib)/systemd/system/[^/]+\.(service|socket|timer|target|path|mount|automount)$", p):
            units[os.path.basename(p)] = p

def enable_unit(name, seen=None):
    if seen is None:
        seen = set()
    if name in seen:
        return
    seen.add(name)
    path = units.get(name)
    if not path:
        # unit from another package; skip (already handled by original install)
        return
    full = ROOT + path
    if not os.path.exists(full):
        return
    txt = open(full, errors="replace").read()
    m = re.search(r"\[Install\](.*?)(?=\n\[|\Z)", txt, re.S)
    if not m:
        return
    body = m.group(1)
    for key, val in re.findall(r"^(WantedBy|Also|Alias)\s*=\s*(.+)$", body, re.M):
        for item in re.split(r"[\s,]+", val.strip()):
            if not item:
                continue
            if key == "WantedBy":
                d = f"{ROOT}/etc/systemd/system/{item}.wants"
                os.makedirs(d, exist_ok=True)
                link = f"{d}/{name}"
                if os.path.lexists(link):
                    os.unlink(link)
                os.symlink(os.path.relpath(full, d), link)
            elif key == "Alias":
                link = f"{ROOT}/etc/systemd/system/{item}"
                if os.path.lexists(link):
                    os.unlink(link)
                os.symlink(os.path.relpath(full, f"{ROOT}/etc/systemd/system"), link)
            elif key == "Also":
                enable_unit(item, seen)

for name in sorted(units):
    enable_unit(name)
print(f"  processed {len(units)} unit files")

# --- 7. verify ---
print("== verify")
for p in ("/lib", "/bin", "/sbin"):
    full = ROOT + p
    print(" ", p, "->", os.readlink(full) if os.path.islink(full) else "NOT-A-SYMLINK!")
for p in ("/sbin/init", "/usr/sbin/lightdm", "/lib/systemd/systemd",
          "/usr/lib/systemd/system/lightdm.service", "/etc/systemd/system/display-manager.service"):
    full = ROOT + p
    print(" ", p, "->", os.readlink(full) if os.path.islink(full) else ("EXISTS" if os.path.exists(full) else "MISSING"))
print("  graphical.target.wants:", os.listdir(f"{ROOT}/etc/systemd/system/graphical.target.wants"))
print("  multi-user.target.wants:", sorted(os.listdir(f"{ROOT}/etc/systemd/system/multi-user.target.wants"))[:12])

# --- 8. repack squashfs (same fakeroot session, so ownership metadata is kept) ---
print("== repacking squashfs")
sh(f"{TOOLS}/mksquashfs {ROOT} /home/hatch/workspace/bishal-os/filesystem.squashfs.new2 -comp gzip -Xcompression-level 1 -no-progress 2>&1 | tail -2", check=False)
print("== repack done")
