# Bishal OS — 336-Question Architecture FAQ

Date: 2026-12-13. Answers reflect the verified state of Bishal OS
1.0 "Sagarmatha" and its public repository
(github.com/mrbishalbaniya/bishal-os). "Planned/goal" means direction,
not a shipped feature; "unknown/untested" is stated where true.

## 1. OS identity and vision

1. **What is the name of your operating system?** Bishal OS.
2. **What is its current version and codename?** Version 1.0, codename "Sagarmatha" (Everest).
3. **Why are you building this operating system?** Bishal Baniya, in Kathmandu, wanted his own installable Linux for VirtualBox — and to learn distribution engineering by shipping a real ISO.
4. **What problem does your OS solve?** It gives a light, ready-to-use Debian desktop, plus an optional DevSec edition with development and security tools preinstalled, without assembling packages by hand.
5. **What makes it different from standard Debian, Ubuntu, Fedora, or other distributions?** Nepal-first identity (premium Nepal wallpapers, Sagarmatha branding), a small XFCE core, and a DevSec edition combining dev + Kali/Parrot-style tools from pure Debian repositories. It is not yet technically distinct at kernel/desktop level.
6. **Is your goal a customized Debian distribution or an independent Linux distribution eventually?** A customized Debian distribution for the foreseeable future; independence would only be considered if Debian stopped fitting the goals.
7. **Who are your target users?** Beginners and developers, Nepal-first, especially people learning Linux, programming, and security on modest hardware or in VirtualBox.
8. **Is it intended for beginners, developers, gamers, professionals, or everyone?** Primarily beginners and developers; not gaming-focused.
9. **What are your three biggest priorities?** Stability, security, and lightweight performance — in that order.
10. **What should users feel when they first boot your OS?** "This is mine, it's fast, and it just works" — Nepali identity, clean desktop, no clutter.
11. **Which operating systems inspire you?** Debian for stability, XFCE-based systems for lightness, Kali/Parrot for security tooling, and polished consumer systems for first-boot experience.
12. **What features do you absolutely want?** Reliable installer, UEFI boot, fast light desktop, security updates by default, DevSec tools, Nepal identity, honest documentation.
13. **What features do you never want?** Telemetry/analytics, forced accounts, ads, bloated background services, mixing foreign apt repositories that break Debian.
14. **Do you plan to release it publicly?** Yes — the repository is already public; ISO releases will follow once the cloud build and clean installer test pass.
15. **Is this a personal project, commercial product, or community distribution?** A personal project today, open to community contribution; not commercial.

## 2. Debian base and distribution architecture

16. **Which Debian version are you using?** Debian 12, codename Bookworm.
17. **Are you using Debian Stable, Testing, or Unstable?** Stable only.
18. **Why did you choose Debian?** Stability, huge signed package archive, long support, and it is the base Bishal asked to build on.
19. **Are you using official Debian repositories?** Yes: main, contrib, non-free, non-free-firmware, plus bookworm-security.
20. **Do you have custom APT repositories?** No.
21. **Do you use Debian Live Build?** Yes, live-build 3.0~a57, patched for Bookworm (Contents index path, security suite name, lilo/linux-image-2.6 removal, isolinux modules).
22. **How do you generate your ISO?** `lb config` for Bookworm, copy repo config, generate wallpaper, `lb build`; locally in a sandbox originally, and via GitHub Actions "Build ISO" workflow (manual and `v*` tags).
23. **Is your distribution based on Debian Live, Debian Installer, or another system?** Debian Live for the live system, Debian Installer (live mode, GUI) for installation.
24. **Have you modified Debian packages?** No Debian packages are modified; configuration is via package lists, includes, and one branding hook.
25. **Do you build custom .deb packages?** No.
26. **Do you maintain your own package repository?** No.
27. **Do you have a custom package naming and versioning convention?** No custom packages exist, so no convention yet; the OS itself uses `1.0 (Sagarmatha)`.
28. **Do you intend to maintain your own Debian patches?** Only build-tool patches (live-build) as scripts in the repo; no intention to fork Debian packages.
29. **How do you handle upstream Debian changes?** Track Bookworm point/security updates through apt; review before rebasing the ISO config.
30. **Do you want to remain compatible with Debian Stable updates?** Yes — staying pure Debian is a deliberate rule; Kali/Parrot repositories are explicitly not added.

## 3. Kernel and low-level architecture

31. **Which Linux kernel version are you using?** Debian 6.1 series: 6.1.0-57-amd64 in the installed test system, 6.1.0-58-amd64 seen in the cloud build.
32. **Are you using the standard Debian kernel?** Yes, unmodified.
33. **Have you compiled a custom kernel?** No.
34. **Do you plan to maintain your own kernel configuration?** No current plan; the Debian kernel is a feature, not a limitation, at this stage.
35. **Are you using a generic or hardware-specific kernel?** Generic Debian amd64 kernel.
36. **Which CPU architectures will you support: x86_64, ARM64, or others?** x86_64 (amd64) only today; ARM64 is a possible future goal, unstarted.
37. **Will you support older 32-bit hardware?** No.
38. **How do you manage kernel modules?** Debian defaults; no custom module policy yet.
39. **How do you manage firmware?** `firmware-chroot` is enabled so Debian firmware packages are included in the image; exact per-device coverage is untested on physical hardware.
40. **Do you support Secure Boot?** Not yet. Signed GRUB/shim packages were added in Phase 2 as preparation; UEFI enablement needs a newer live-build (see docs/engineering/UEFI.md).
41. **What bootloader are you using: GRUB, systemd-boot, or something else?** syslinux/isolinux for the BIOS ISO; GRUB is installed on the target disk by the installer. Goal: GRUB with EFI alongside BIOS.
42. **Are you using systemd?** Yes.
43. **How do you configure initramfs?** live-boot initramfs with Debian defaults; no custom tuning yet.
44. **What filesystem do you use by default?** ext4 for `/`, plus a swap partition (975 MB in the QEMU install test).
45. **Do you support Btrfs, ext4, XFS, or ZFS?** ext4 is the tested default; other filesystems are whatever Debian Installer offers, untested by us. No ZFS.
46. **Do you use zram or traditional swap?** Traditional swap partition today; zram is a planned Phase 3 evaluation.
47. **Do you plan to implement kernel-level optimizations?** No kernel-level changes planned; optimization will be measured userspace/service tuning first.
48. **How will you maintain kernel security updates?** Through Debian security updates via apt and unattended-upgrades (security origin only, added Phase 2, unverified in a build yet).

## 4. Custom desktop environment

49. **Are you developing your own desktop environment?** No.
50. **Is it based on an existing desktop environment or completely custom?** Existing: XFCE 4.18, stock, with branding (wallpaper, greeter, identity).
51. **Which window manager are you using?** Xfwm4.
52. **Which compositor are you using?** Xfwm4's built-in compositing; no separate compositor.
53. **Do you use Wayland, X11, or both?** X11 only; XFCE on Wayland is not used.
54. **Which display manager do you use?** LightDM with the GTK greeter.
55. **What technology builds your desktop shell?** Stock XFCE components (panel, desktop, settings); no custom shell.
56. **Which programming language is used?** The desktop is upstream XFCE (C/GTK); project code is shell scripts and Python generators.
57. **Are you using GTK, Qt, Electron, Tauri, or another framework?** GTK via XFCE; Qt appears only in DevSec tools such as Qt Creator.
58. **Do you have a custom panel?** No, stock XFCE panel.
59. **Do you have a custom dock?** No custom dock; the XFCE panel/dock-like launcher from the default layout is used.
60. **Do you have a custom application launcher?** No, stock XFCE Applications menu.
61. **Do you have a custom notification center?** No, stock XFCE notifications.
62. **Do you have a custom quick settings panel?** No.
63. **Do you have a custom settings application?** No, stock XFCE Settings Manager (verified open in the running VM).
64. **Do you have a custom login screen?** LightDM GTK greeter branded with the Bishal OS wallpaper and Greybird theme; not a custom greeter.
65. **Do you have a custom lock screen?** No.
66. **Do you have a custom file manager?** No, Thunar.
67. **Do you have a custom terminal?** No, xfce4-terminal.
68. **Do you support virtual desktops and workspaces?** Yes, XFCE workspaces.
69. **Do you support multiple monitors?** XFCE supports it; untested by us in VM or hardware.
70. **Do you support touchscreens and gestures?** Whatever Debian/XFCE provides; untested, not a focus.
71. **Do you support fractional scaling?** XFCE display scaling exists; fractional scaling quality is untested.
72. **Do you have light and dark themes?** Greybird theme with elementary-xfce icons today; a designed dark mode is planned (Phase 4), not shipped.
73. **Do you have a centralized design system?** Not yet; planned in Phase 4.
74. **Are animations GPU accelerated?** No meaningful animation layer; Xfwm4 compositing only, unmeasured.
75. **How do you measure desktop responsiveness?** Not yet measured; Phase 3 defines boot/RAM/app-launch baselines before optimizing.

## 5. UI/UX and visual identity

76. **What visual style do you want?** Clean, professional, premium Nepal identity — dark blue-violet, Himalayan silhouettes, minimal clutter.
77. **What are your primary and secondary colors?** Primary dark blue-violet; secondary soft blue/white text with a blue accent rule (from the wallpaper set).
78. **Which font do you use?** DejaVu Sans in generated wallpapers; desktop uses Debian/XFCE font defaults. No custom font chosen yet.
79. **Do you have a custom icon pack?** No; elementary-xfce icons.
80. **Do you have a custom cursor theme?** No.
81. **Do you have custom wallpapers?** Yes — seven premium Nepal SVG wallpapers: Sagarmatha, Pashupatinath, Pokhara, Annapurna, Lumbini, Bhaktapur, Rhododendron.
82. **Do you have a consistent spacing and typography system?** Not yet; planned with the Phase 4 design system.
83. **Do all applications share the same design language?** No — stock XFCE/GTK apps are reasonably consistent, but LibreOffice/GIMP/Firefox bring their own UI.
84. **Are dialogs, menus, notifications, and settings visually consistent?** Mostly, via GTK/Greybird; not audited pixel-by-pixel.
85. **Do you want smooth window transitions?** Subtle ones only, never at the cost of responsiveness. Goal, not shipped.
86. **Do you want blur, transparency, shadows, and advanced visual effects?** No heavy effects; lightness wins. At most subtle shadows from the compositor.
87. **Should the desktop resemble Windows, macOS, GNOME, KDE, or have a unique identity?** Unique Bishal OS identity on an XFCE layout familiar to Windows/Linux users.
88. **What are the biggest UI problems currently?** Boot menu was Debian-branded (fixed in config Phase 1, unverified in build), wallpaper title sat under desktop icons (moved right), stock theme, Install launcher/WELCOME.txt leftovers on installed desktop.
89. **Which parts of the desktop are unfinished?** Theme/icons/cursor, panel design, dark mode, welcome/first-boot experience, update notifier.
90. **Do you have screenshots or design references?** Yes — real QEMU screenshots of boot menu, live desktop, installed desktop, Settings, Firefox, and apps menu, plus wallpaper previews.

## 6. System applications

91. **Which default applications are included?** Core: Firefox ESR, LibreOffice, VLC, GIMP, Thunar, Mousepad, xfce4-terminal, file-roller, GNOME Calculator, htop, neofetch, git, vim, curl, NetworkManager, PulseAudio/pavucontrol, zip/unzip, aspell.
92. **Which file manager do you use?** Thunar.
93. **Which browser do you include?** Firefox ESR.
94. **Which terminal do you use?** xfce4-terminal.
95. **Which text editor do you include?** Mousepad (GUI) and vim (terminal); DevSec adds Neovim, Emacs, Geany.
96. **Which archive manager do you use?** file-roller, plus zip/unzip.
97. **Which screenshot tool do you use?** None explicitly chosen/installed by us; XFCE screenshot tooling if present via dependencies is unverified.
98. **Which system monitor do you use?** htop and neofetch; no custom monitor.
99. **Which network manager do you use?** NetworkManager with network-manager-gnome applet.
100. **Which audio manager do you use?** PulseAudio with pavucontrol.
101. **Which software center do you use?** None; apt is the package interface today. A software center is a missing feature.
102. **Which update manager do you use?** apt plus unattended-upgrades for security updates (Phase 2); no graphical update manager/notifier yet.
103. **Do you have custom applications?** No custom GUI applications yet.
104. **Do you have custom system administration tools?** Small scripts only: edition selector, ISO smoke test, live-build patch, first-boot hardening service.
105. **Which applications should be installed by default?** The core list above — browser, office, media, files, terminal, editor — nothing more.
106. **Which applications should be optional?** DevSec tools (109 dev + 89 security packages) are the optional edition; heavy IDEs/games remain user-installed.
107. **Do you want a native application ecosystem?** Long-term goal only; today the ecosystem is Debian's archive.
108. **Do you support Flatpak?** Not installed by default; users can apt-install it. Untested by us.
109. **Do you support AppImage?** Not by default; AppImages generally run on Debian with FUSE, untested here.
110. **Do you support Snap?** No, and no plan to add it.
111. **Do you want Android application support?** No current plan.
112. **Do you want Windows application compatibility through Wine or Proton?** Not by default; Wine/Proton are user-installable, gaming is not a focus.

## 7. ISO and lightweight optimization

113. **What is your current ISO size?** Core ISO measured 2.2 GB, SHA-256 a2aceacfd8b08d7fa1b34680a8725cdafc85daffb903017d150e5e3a510861f3. DevSec ISO estimated 3.5–4.5 GB, unbuilt/unmeasured.
114. **What is your target ISO size?** Goal: keep Core as small as practical without removing firmware/accessibility; DevSec size is accepted as larger. No hard numeric target set yet.
115. **What is the installed system footprint?** Measured 4.6 GB used of a 19 GB root partition in the QEMU install test (Core).
116. **How much RAM does the OS use immediately after boot?** About 396–414 MiB by neofetch, 554 MiB used by `free` in a 2 GB QEMU TCG VM; indicative, not a hardware baseline.
117. **How many packages are included?** 1307 packages installed in the Core test system; DevSec adds 198 listed packages before dependencies.
118. **How many services run in the background?** Unknown — not yet audited; Phase 3 service analysis is planned.
119. **Which compression algorithm are you using?** xz for the squashfs live filesystem.
120. **Are you using SquashFS?** Yes.
121. **Which SquashFS compression options are configured?** live-build defaults with xz; no custom block-size tuning recorded.
122. **How large is your initramfs?** Unknown — not measured yet.
123. **Which packages consume the most disk space?** Expected: LibreOffice, GIMP, Firefox, firmware, and in DevSec the language/tool stacks; exact ranking unmeasured.
124. **Are there duplicate packages?** Yes, found in the current ISO: both libreoffice-core and libreoffice-core-nogui were installed — part of BUG-002.
125. **Are there unnecessary dependencies?** Likely, because apt recommends are enabled; trimming is planned with measurement, not blind removal.
126. **Which locales are included?** Debian defaults plus aspell-en; locale trimming not yet done.
127. **Which firmware packages are included?** Debian firmware via firmware-chroot from non-free-firmware; exact list unrecorded, hardware coverage untested.
128. **Do you want a minimal ISO and a full ISO?** Yes — that is the Core vs DevSec editions split (Phase 1), with a select-edition script.
129. **Do you want optional feature installation after setup?** Goal yes, via apt/editions; no post-install feature picker exists yet.
130. **What is your minimum acceptable RAM usage?** Goal: stay in the few-hundred-MiB idle class XFCE allows; no formal floor set.
131. **What is your minimum hardware target?** Practical target: 64-bit PC/VM, 2 CPU, 4 GB RAM, 20 GB disk Core (30 GB DevSec). Formal minimum untested.
132. **How fast should the OS boot?** Goal: fast on real hardware/VirtualBox; current QEMU TCG greeter time (~4m42s) is emulation, not representative.
133. **Which performance optimizations have already been implemented?** Choosing XFCE, xz squashfs, small core list, editions split. No measured tuning yet.
134. **Have you benchmarked before and after optimizations?** No benchmarks yet; baselines first (Phase 3).

## 8. Performance engineering

135. **What is your average idle CPU usage?** Unknown, unmeasured.
136. **What is your average idle RAM usage?** Roughly 400–550 MiB in QEMU depending on tool (neofetch vs free); hardware baseline pending.
137. **What is your cold boot time?** Unknown on hardware; ~4m42s to greeter under QEMU software emulation only.
138. **How long does the desktop take to become usable?** About 90 seconds after login in QEMU TCG; not representative of VirtualBox/hardware.
139. **How long do applications take to launch?** Unmeasured; Firefox launch in emulation took minutes.
140. **Are there memory leaks?** Unknown; no leak testing done.
141. **Are there unnecessary background processes?** Unknown until the Phase 3 service audit.
142. **Are there slow systemd services?** Unknown; systemd-analyze has not been run/recorded yet. One apparmor.service failure was seen in the installed boot log.
143. **Is your desktop using hardware acceleration?** In QEMU tests, no (software rendering); on real hardware, Debian/XFCE defaults apply, untested.
144. **Do you support high-refresh-rate monitors?** Whatever X11/XFCE/Debian drivers support; untested.
145. **Do you optimize CPU frequency scaling?** No custom policy; kernel/Debian defaults.
146. **Do you optimize disk I/O?** No custom I/O tuning yet.
147. **Do you use performance or power-saving profiles?** No profiles implemented.
148. **Do you support laptop battery optimization?** Only Debian defaults; no TLP/power tuning, untested on laptops.
149. **Do you support low-memory systems?** XFCE helps; formal low-memory testing and zram evaluation are planned.
150. **What performance problems have you personally noticed?** Slow emulated VM experience, and the size/time cost of the DevSec package set; no hardware performance complaints recorded.

## 9. Hardware and drivers

151. **Which Intel CPUs do you support?** Generic amd64 Debian kernel support; no model list tested.
152. **Which AMD CPUs do you support?** Same generic amd64 support; untested on physical AMD hardware.
153. **Which Intel GPUs do you support?** Debian Mesa/kernel drivers; untested physically.
154. **Which AMD GPUs do you support?** Debian Mesa/kernel drivers plus firmware; untested physically.
155. **Which NVIDIA GPUs do you support?** Nouveau by default via Debian; untested.
156. **Do you support proprietary NVIDIA drivers?** Not preinstalled; user-installable from Debian non-free, untested.
157. **How do you manage graphics drivers?** Debian packages and firmware; no custom driver manager.
158. **Do you support Wi-Fi adapters from different manufacturers?** Intended via Debian firmware + NetworkManager; untested on physical adapters.
159. **Do you support Bluetooth?** Debian stack if present via dependencies; not explicitly included/tested by us.
160. **Do you support different audio devices?** PulseAudio/Debian defaults; only VM audio paths exercised.
161. **Do you support printers and scanners?** Not explicitly included/tested; user can install CUPS/SANE from Debian.
162. **Do you support laptops with hybrid graphics?** Untested; no hybrid-graphics tooling added.
163. **Do you support suspend and resume?** Untested; systemd/Debian defaults.
164. **Do you support different touchpads?** Debian libinput defaults; untested physically.
165. **Do you support external monitors and docking stations?** XFCE/Debian capability; untested.
166. **Have you tested on physical hardware?** No. Testing is QEMU only so far; VirtualBox and hardware tests are pending.
167. **What hardware compatibility problems have you encountered?** None on hardware yet because none tested; VM issues found were software (bootloader modules, installer package state, no guest internet/DNS in sandbox NAT).

## 10. Networking and connectivity

168. **Which network management system do you use?** NetworkManager.
169. **Do you use NetworkManager or systemd-networkd?** NetworkManager.
170. **Do you support Wi-Fi configuration through the GUI?** Yes, via NetworkManager GNOME applet, untested on real Wi-Fi.
171. **Do you support Ethernet?** Yes; DHCP worked in QEMU tests.
172. **Do you support VPN?** NetworkManager VPN capability via Debian packages; none preconfigured/tested.
173. **Do you support proxy configuration?** System/apt proxy variables are standard Debian; note a sandbox proxy once leaked into build config and was removed. No custom proxy UI.
174. **Do you support Bluetooth networking?** Untested, not a focus.
175. **Do you have a firewall enabled by default?** Added Phase 2: ufw deny-incoming/allow-outgoing config; unverified in a built ISO yet.
176. **Do you support network diagnostics?** Core has curl; DevSec adds nmap, tcpdump, tshark/Wireshark, mtr, iperf3 and more.
177. **Do you support hotspot creation?** NetworkManager can do it on suitable hardware; untested.
178. **Do you have a custom network settings interface?** No, stock NetworkManager applet/settings.

## 11. Security and privacy

179. **Is AppArmor enabled?** Debian defaults apply, but apparmor.service failed once in the installed boot log — treat as not verified working.
180. **Is the firewall enabled by default?** Phase 2 config enables ufw with deny-in/allow-out; not yet verified in a built/booted ISO.
181. **Do you use nftables or another firewall backend?** ufw front-end over the kernel netfilter/nftables stack as Debian configures it.
182. **How are user permissions managed?** Standard Linux users/groups; live user `bishal` is in sudo and device groups.
183. **Is root login disabled by default?** No direct root login is configured by us; administration is via sudo. Root account state follows Debian Installer defaults, unverified.
184. **How is sudo configured?** Live user has sudo with password `bishal` in live mode; first-boot hardening locks that known password on installed systems (Phase 2, simulation-tested).
185. **Do you support Secure Boot?** Not yet; signed shim/GRUB packages added, enablement pending newer builder.
186. **Do you support full-disk encryption?** Debian Installer offers encrypted LVM; untested by us.
187. **How are APT repositories verified?** Debian archive signing with debian-archive-keyring; apt secure mode enabled.
188. **Are all package signatures verified?** Yes, through apt's normal Debian signature verification.
189. **How do you deliver security updates?** Debian bookworm-security repository via apt.
190. **Do you have automatic security updates?** unattended-upgrades, security origin only, no auto-reboot — added Phase 2, unverified in build.
191. **Do you collect any telemetry?** No.
192. **Do you have analytics?** No.
193. **How do you protect user privacy?** No telemetry, no accounts, no ads, firewall defaults, security updates; privacy policy document is still to be written.
194. **Do you sandbox applications?** No application sandboxing by default beyond Linux permissions/AppArmor defaults.
195. **Do you audit system services?** Planned Phase 3; DevSec includes Lynis, auditd, AIDE, chkrootkit, rkhunter for user-run auditing.
196. **How do you detect vulnerabilities?** Debian security advisories and tools such as debsecan (in DevSec list); daily monitoring is designed, not running.
197. **How do you respond to security incidents?** No formal process yet; fix in repo, rebuild, document in bug tracker/changelog.
198. **Do you have a security disclosure policy?** Not yet; planned before public ISO releases.

## 12. Installer and first-boot experience

199. **Which installer do you use?** Debian Installer, live mode with GUI, plus an "Install Bishal OS" desktop launcher.
200. **Is it custom or based on an existing Debian installer?** Based on Debian Installer, uncustomized except branding around it.
201. **Does it support UEFI?** No, not in the current BIOS-only ISO.
202. **Does it support legacy BIOS?** Yes; BIOS boot and disk-only installed boot are QEMU-verified.
203. **Does it support automatic partitioning?** Yes, Debian Installer guided partitioning; used in the test install.
204. **Does it support manual partitioning?** Yes, via Debian Installer; untested by us beyond guided mode.
205. **Which filesystems are supported?** ext4 tested; others are Debian Installer options, untested.
206. **Does it support disk encryption?** Debian Installer capability; untested.
207. **Does it support dual boot with Windows?** Debian Installer/GRUB capability; untested, and UEFI absence makes modern dual-boot impractical today.
208. **Does it support installation without internet?** Yes, live installer installs from the ISO; the GRUB bug workaround needed network packages, which is exactly what must be fixed.
209. **How does it install the bootloader?** Debian Installer installs GRUB to the target disk; this step currently fails on the existing ISO (BUG-002, broken package state) and succeeded only after manual repair.
210. **Does it support multiple languages?** Debian Installer languages; Bishal OS itself is English-first, Nepali localization is a goal, not shipped.
211. **Does it support different keyboard layouts?** Yes, via Debian Installer/XFCE settings; untested beyond defaults.
212. **Does it create users and configure permissions correctly?** Installer-created user is expected; in tests the pre-created `bishal` user persisted, hence first-boot hardening. Full user-creation verification is pending a clean install.
213. **Do you have a first-boot setup wizard?** No wizard; only a first-boot hardening service. A welcome app is planned.
214. **Does it install hardware drivers automatically?** Firmware is in the image; no post-install driver installer.
215. **What happens if installation fails?** Today: installer error (e.g. GRUB step) with logs; no guided recovery. Improving this is part of fixing BUG-002.
216. **Do you have a recovery environment?** The live ISO itself is the recovery environment; no dedicated recovery partition/tool yet.

## 13. Updates, maintenance and package management

217. **How do users update the OS?** `apt update && apt upgrade`, plus automatic security updates.
218. **Is there a custom graphical update manager?** No; missing feature.
219. **Are kernel updates automatic?** Security kernel updates can arrive via unattended-upgrades; reboot remains manual.
220. **How are failed updates handled?** Standard apt/dpkg recovery; no custom handling. Broken package state in the current ISO is BUG-002.
221. **Do you support rollback?** No.
222. **Do you support snapshot-based recovery?** No; ext4 default without snapshots.
223. **How do you handle package conflicts?** By staying pure Debian and verifying package names against Bookworm indexes before adding them.
224. **How do you test updates before releasing them?** CI checks, ISO smoke test, QEMU boot/install tests; no staged update testing yet.
225. **How frequently do you release updates?** No release cadence yet; development is continuous in Git.
226. **Do you have development, testing, and stable channels?** No channels; single main branch plus planned tagged releases.
227. **Do you have your own package repository?** No.
228. **How do you sign your repository metadata?** Not applicable — no custom repository; Debian signs its metadata.
229. **Do you maintain a changelog?** Yes, docs/engineering/CHANGELOG.md.
230. **How do you communicate security updates?** Through repo commits/changelog today; a proper advisory channel is planned.

## 14. Developer ecosystem and advanced features

231. **Do you want your OS to be developer-focused?** Yes, one of the two main audiences; DevSec edition is the developer/security flavor.
232. **Which programming languages should be supported out of the box?** DevSec list: Python, Node.js, Java 17, Go, Rust, PHP, Ruby, Perl, Lua, Elixir/Erlang, Haskell, Scala, Kotlin, Groovy, Nim, Crystal, Fortran, R, Mono, C/C++.
233. **Do you include Git?** Yes, in core, plus tig/gitk/gh in DevSec.
234. **Do you include Docker or Podman?** Docker (docker.io + docker-compose) in DevSec; Podman not included.
235. **Do you support virtualization?** Kernel/Debian capability; Vagrant in DevSec, VirtualBox itself is the target host, not included in the ISO.
236. **Do you include development IDEs?** DevSec: Geany, Code::Blocks, Qt Creator, Neovim, Emacs, Meld; VS Code is not in Bookworm and not included.
237. **Do you support GPU computing?** No CUDA/ROCm setup; untested.
238. **Do you want a custom developer toolkit?** Goal: curated DevSec toolset first; custom toolkit later if needed.
239. **Do you want a custom system API?** No current plan.
240. **Do you want a custom application SDK?** No current plan; Debian packaging is the SDK.
241. **Do you want AI assistance integrated into the desktop?** Vision only; nothing integrated yet.
242. **Do you want a built-in AI system assistant?** Long-term idea, explicitly not shipped; any future assistant must be opt-in and privacy-respecting.
243. **Do you want voice commands?** Not planned near-term.
244. **Do you want natural-language system settings?** Vision only, not implemented.
245. **Do you want an intelligent diagnostic system?** Goal: better diagnostics via smoke tests, logs, and docs first; "intelligent" layer later.

## 15. Gaming and multimedia

246. **Do you want gaming support?** Not a focus; casual/light gaming via Debian packages is fine.
247. **Do you support Steam?** Not preinstalled; user-installable from Debian, untested.
248. **Do you support Proton?** Not included; via Steam if user installs it, untested.
249. **Do you support Wine?** Not included by default; user-installable.
250. **Do you support Vulkan?** Mesa/Debian capability on suitable hardware; untested.
251. **Do you support gaming controllers?** Kernel/Debian defaults; untested.
252. **Do you want GameMode?** Not included; possible future optional package.
253. **Do you want OBS Studio?** Not included; user-installable from Debian.
254. **Do you support video editing?** No editor preinstalled; user can install e.g. Kdenlive/Shotcut from Debian.
255. **Do you support professional audio production?** No; PulseAudio desktop audio only, no JACK/DAW setup.
256. **Do you want multimedia codecs installed by default?** VLC brings broad codec support; no separate codec pack added.
257. **Do you support hardware video decoding and encoding?** Driver/Mesa dependent; untested.

## 16. Testing and quality assurance

258. **Do you have automated tests?** Partial: CI checks and an ISO smoke-test script; no full test suite.
259. **Do you have unit tests?** No unit tests for project code yet.
260. **Do you have integration tests?** Manual/scripted QEMU boot and install tests; not automated in CI.
261. **Do you have UI tests?** No; UI is verified by viewed screenshots.
262. **Do you test the ISO in virtual machines?** Yes, QEMU boot, desktop, Settings, Firefox, apps, and install tests with screenshots.
263. **Do you use QEMU/KVM?** QEMU yes; in this sandbox it is TCG emulation without KVM, which is slow.
264. **Do you test UEFI and BIOS boot?** BIOS yes; UEFI cannot be tested until UEFI support exists.
265. **Do you test installation repeatedly?** Installation was attempted three times in the test, all hitting BUG-002; repeat clean-install testing is required after the rebuild.
266. **Do you test updates and upgrades?** Not yet systematically.
267. **Do you test on physical machines?** No.
268. **Do you have a hardware compatibility matrix?** No.
269. **Do you use static analysis?** ShellCheck in CI and Python syntax checks; limited.
270. **Do you use ShellCheck?** Yes, in CI and dev tools.
271. **Do you use security scanners?** DevSec ships Lynis/rkhunter/chkrootkit/debsecan for users; CI security scanning is not yet set up.
272. **Do you have automated regression tests?** No; regression checks are manual plus CI file/package checks.
273. **Do you measure boot performance after every major change?** No; planned once baselines exist.
274. **How do you verify that a bug is actually fixed?** Reproduce, fix, rebuild/boot/install test, screenshot or log evidence; otherwise status stays "fixed, unverified" in the bug tracker.

## 17. Project architecture and source control

275. **Where is your source code hosted?** GitHub: github.com/mrbishalbaniya/bishal-os.
276. **Is the repository public or private?** Public.
277. **Which Git branches do you maintain?** Only `main` today.
278. **What is your project directory structure?** `build/config/` live-build config, package lists, hook, includes; `assets/wallpapers/`; `scripts/`; `docs/` including `docs/engineering/`; `helpers/`; `.github/workflows/`.
279. **How many developers contribute?** One human (Bishal Baniya) directing AI assistance; no other contributors recorded.
280. **What programming languages are used?** Shell, Python, Markdown, SVG, YAML, live-build config.
281. **What build systems are used?** Debian live-build, GitHub Actions, shell/Python helper scripts.
282. **How are dependencies managed?** Debian package lists verified against Bookworm indexes; apt resolves dependencies at build time.
283. **Do you have coding standards?** Lightweight: ShellCheck, `set -eu` scripts, honest docs; no formal style guide yet.
284. **Do you have architecture documentation?** Yes: docs/engineering/SYSTEM_ARCHITECTURE.md, SYSTEM_AUDIT.md, ROADMAP.md and related reports.
285. **Do you have issue tracking?** docs/engineering/BUG_TRACKER.md (BUG-001…013); GitHub Issues not yet used systematically.
286. **Do you use CI/CD?** Yes: CI workflow on push/PR, Build ISO workflow manual and on `v*` tags.
287. **Do you have automated builds?** Build ISO is automated but manually triggered; it has not yet completed successfully end-to-end in the cloud.
288. **Do you use version tags?** Planned `v*` tags trigger release builds; no release tag published yet.
289. **Do you have backup and recovery procedures?** Git history and checksums; no formal backup procedure for build artifacts.
290. **How do you review changes before merging?** Single maintainer review with AI verification evidence; no branch protection/PR process yet.

## 18. Release and distribution strategy

291. **How often will you release new versions?** No cadence yet; goal is milestone releases after verified builds/installs.
292. **Will you provide long-term support releases?** Goal: follow Debian Stable support lifecycle; no LTS promise made yet.
293. **Will users upgrade between major versions?** Intended via apt/Debian upgrade paths; untested.
294. **Will you support in-place distribution upgrades?** Intended, untested.
295. **How will you distribute ISO files?** GitHub Actions artifacts initially; release assets for checksums because the ISO exceeds GitHub's 2 GiB release-asset limit.
296. **Will you provide torrent downloads?** No plan yet.
297. **Will you provide checksums?** Yes: SHA256SUMS in repo and workflow; current Core ISO SHA-256 is published in README.
298. **Will you sign ISO images?** Goal yes for public releases; not yet implemented.
299. **Will you provide release notes?** Changelog exists; per-release notes planned with first tagged release.
300. **How long will each release receive security updates?** As long as its Debian base is supported, in principle; no formal commitment yet.
301. **Will you maintain multiple architectures?** amd64 only today.
302. **Will you maintain an official documentation website?** No website yet; GitHub repo docs serve this role.
303. **Will you accept community contributions?** Yes in principle, with maintainer review; contribution guide still to be written.
304. **Do you plan to create an official community?** Future goal, none exists yet.

## 19. Daily autonomous engineering

305. **Should AI perform daily source-code audits?** Designed in DAILY_MAINTENANCE.md; not running. It must be scheduled automation, not pretended background work.
306. **Should AI monitor Debian security advisories?** Yes, as part of that designed daily workflow; not active yet.
307. **Should AI monitor upstream component releases?** Yes, planned; not active.
308. **Should AI detect outdated dependencies?** Yes, planned; package verification against Bookworm indexes is already done manually.
309. **Should AI automatically propose bug fixes?** Propose yes; implement only within approved scope.
310. **Should AI implement low-risk fixes in a development branch?** Goal yes, with tests and maintainer approval before merge; no dev branch exists yet.
311. **Should AI automatically run regression tests?** Yes once regression tests exist; today CI checks run on push.
312. **Should AI generate daily reports?** Planned daily engineering report; not running.
313. **Should AI monitor performance regressions?** Planned after baselines are measured.
314. **Should AI review UI/UX consistency?** Yes, periodic review against screenshots/design system once it exists.
315. **Should AI suggest new features?** Yes, as proposals; user decides priorities.
316. **Should AI compare your OS with other distributions?** Occasionally, for roadmap decisions; not as daily noise.
317. **Should AI automatically rebuild test ISOs?** Goal: scheduled/manual Build ISO runs with smoke tests; currently manual because builds take ~30 minutes.
318. **Should AI open pull requests?** Future workflow goal; today changes are committed to main after approval/verification.
319. **Should AI be allowed to merge changes?** No autonomous merging; maintainer approval required.
320. **Which operations must always require your approval?** Releases/publishing, high-risk system changes, bootloader/security policy changes, destructive operations, merging, and anything irreversible.

## 20. Final vision and strategic decisions

321. **What should your OS do better than Windows?** Be light, private, free, no forced accounts/ads/updates, and run well on modest hardware. Goal, partially true today by Debian/XFCE nature.
322. **What should it do better than macOS?** Run on ordinary/old PCs and VMs, be open and customizable, cost nothing.
323. **What should it do better than existing Linux distributions?** Nepal-first identity, beginner+developer balance, DevSec tools without breaking Debian, honest documentation.
324. **What is the single most important feature?** A reliable installable system: clean ISO build plus clean installer run. That is the current critical path.
325. **What is the biggest weakness of your current OS?** BUG-002: the existing ISO's installer fails at GRUB due to broken package state; plus BIOS-only boot.
326. **What is the biggest technical challenge?** Modernizing the build (newer live-build, UEFI/Secure Boot) while keeping BIOS boot and package state clean, verified by automated boot/install tests.
327. **What is your ideal ISO size?** Core as small as practical, ideally under the current 2.2 GB without removing essentials; DevSec larger by design.
328. **What is your ideal idle RAM usage?** A few hundred MiB; current QEMU indication ~400–550 MiB is the starting point to improve/verify.
329. **What is your ideal boot time?** Seconds-to-a-minute class on real hardware/VirtualBox; exact target to be set after hardware baseline.
330. **What hardware should it run exceptionally well on?** Modest 64-bit laptops/desktops and VirtualBox VMs: 2 CPU, 4 GB RAM, SSD or virtual disk.
331. **What should the default desktop experience look like?** Clean XFCE, premium Nepal wallpaper, clear panel/launcher, Settings and apps easy to find, no clutter.
332. **What should be customizable?** Wallpaper, theme, panel, workspaces, keyboard shortcuts, installed editions/packages.
333. **What should be automatic?** Security updates, firewall defaults, hardware detection, first-boot hardening, checksums/verification in builds.
334. **What should never happen without user permission?** Telemetry, account creation, destructive disk changes, major upgrades/reboots, publishing releases, remote access to the user's system.
335. **Where do you want the project to be in one year?** Goal: verified Core + DevSec ISOs, UEFI boot, clean installer, measured performance, design system, signed releases, Nepali localization started, small community.
336. **Where do you want the project to be in five years?** Goal: a respected Nepal-first Debian distribution for learning, development, and security — stable, documented, community-maintained, still honest about limits.
