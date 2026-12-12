# Bishal OS DevSec tools

Bishal OS is becoming a **DevSec edition**: a Debian 12 (Bookworm) XFCE
system with a comprehensive development toolset and a Kali/Parrot-style
security toolset, on top of the core desktop in
`build/config/package-lists/bishal-os.list.chroot`.

- **Development tools:** 109 packages in
  `build/config/package-lists/dev-tools.list.chroot`
- **Security tools:** 89 packages in
  `build/config/package-lists/security-tools.list.chroot`
- **Total added:** 198 packages, about 451 MB of
  `.deb` downloads and about 2.7 GB installed, **before dependencies**.
  The next ISO will therefore grow well beyond the current 2.2 GB
  (roughly 3.5-4.5 GB is a realistic estimate) and will take longer
  to build. Give the VirtualBox disk at least 30 GB for this edition.

> **Important:** these tools are in the build configuration for the
> **next** ISO build. The existing `bishal-os-1.0-amd64.iso`
> (SHA-256 `a2aceacfd8b08d7fa1b34680a8725cdafc85daffb903017d150e5e3a510861f3`)
> does not contain them. Rebuild the ISO (locally with live-build, or
> via Actions > Build ISO) to get the DevSec edition.

## How the packages were chosen

Every package name below was verified against the official Debian 12
Bookworm package indexes (`main`, plus `nikto` from `contrib`) before
being added. Names that do not exist in Bookworm were dropped, not
guessed.

**Kali and Parrot apt repositories are deliberately NOT added.**
Kali's own documentation warns that adding Kali repositories to a
Debian system will break it: Kali packages are built against Kali's
library versions and will pull in conflicting upgrades. Bishal OS
stays pure Debian and installs the security tools that Debian itself
ships, which covers most of the classic Kali/Parrot toolset.

Use security tools only on systems and networks you own or have
explicit permission to test.

## Development tools

### Compilers, build systems and debugging (21)

`build-essential`, `gcc`, `g++`, `clang`, `llvm`, `make`, `cmake`, `ninja-build`, `meson`, `autoconf`, `automake`, `libtool`, `pkg-config`, `gdb`, `valgrind`, `strace`, `ltrace`, `ccache`, `scons`, `premake4`, `shellcheck`

### Languages and runtimes (41)

`python3`, `python3-pip`, `python3-venv`, `python3-dev`, `pipx`, `ipython3`, `jupyter-notebook`, `black`, `flake8`, `pylint`, `nodejs`, `npm`, `yarnpkg`, `eslint`, `openjdk-17-jdk`, `gradle`, `maven`, `ant`, `golang`, `rustc`, `cargo`, `php`, `php-cli`, `php-mysql`, `php-pgsql`, `composer`, `ruby-full`, `perl`, `lua5.4`, `elixir`, `erlang`, `ghc`, `scala`, `kotlin`, `groovy`, `nim`, `crystal`, `gfortran`, `octave`, `r-base`, `mono-complete`

### Editors and IDEs (8)

`neovim`, `emacs-nox`, `geany`, `codeblocks`, `qtcreator`, `meld`, `kdiff3`, `sqlitebrowser`

### Containers, databases and services (12)

`docker.io`, `docker-compose`, `postgresql`, `mariadb-server`, `sqlite3`, `redis-server`, `ansible`, `vagrant`, `packer`, `kubernetes-client`, `awscli`, `azure-cli`

### Terminal and version-control tooling (19)

`tmux`, `zsh`, `fish`, `jq`, `ripgrep`, `fd-find`, `bat`, `fzf`, `tree`, `tig`, `gitk`, `git-gui`, `gh`, `hub`, `subversion`, `mercurial`, `direnv`, `rbenv`, `rlwrap`

### Development libraries (8)

`libssl-dev`, `libffi-dev`, `zlib1g-dev`, `libgtk-3-dev`, `libsdl2-dev`, `libncurses-dev`, `qtbase5-dev`, `qmake6`


## Security tools

### Network discovery and analysis (19)

`nmap`, `ndiff`, `masscan`, `tcpdump`, `tshark`, `wireshark`, `netcat-openbsd`, `socat`, `hping3`, `arp-scan`, `netdiscover`, `fping`, `traceroute`, `mtr-tiny`, `iperf3`, `onesixtyone`, `ike-scan`, `thc-ipv6`, `ipv6toolkit`

### Web application testing (15)

`sqlmap`, `nikto`, `dirb`, `dirsearch`, `gobuster`, `ffuf`, `wfuzz`, `patator`, `whatweb`, `wafw00f`, `arjun`, `sslscan`, `testssl.sh`, `mitmproxy`, `bettercap`

### Password attacks (6)

`john`, `hashcat`, `hydra`, `medusa`, `crunch`, `cewl`

### Wireless (5)

`aircrack-ng`, `reaver`, `bully`, `pixiewps`, `wifite`

### Exploitation, MITM and enumeration helpers (16)

`ettercap-text-only`, `dsniff`, `dmitry`, `fierce`, `dnsrecon`, `dnsenum`, `sublist3r`, `smbclient`, `ldap-utils`, `dnsutils`, `whois`, `python3-scapy`, `python3-impacket`, `python3-pwntools`, `checksec`, `patchelf`

### Forensics and reverse engineering (10)

`binwalk`, `foremost`, `sleuthkit`, `autopsy`, `libimage-exiftool-perl`, `steghide`, `outguess`, `testdisk`, `dcfldd`, `guymager`

### Privacy and tunnelling (3)

`tor`, `proxychains4`, `macchanger`

### Defence, auditing and hardening (15)

`chkrootkit`, `rkhunter`, `clamav`, `lynis`, `fail2ban`, `auditd`, `aide`, `tripwire`, `tiger`, `debsecan`, `logwatch`, `psad`, `knockd`, `bandit`, `recon-ng`


## Not included, and why

Kali ships roughly 600 tools; "all of them" cannot literally fit in a
Debian-based image, and many exist only in Kali's own repositories.
The following well-known names were checked against the Bookworm
indexes, were **not found**, and were therefore excluded rather than
installed from a foreign repository:

- **Exploitation frameworks:** `metasploit-framework`, `beef-xss`,
  `setoolkit`, `powershell-empire`, `cobaltstrike`, `sliver`,
  `havoc`, `mythic`, `veil`, `shellter`, `mimikatz`
- **Web/proxy:** `burpsuite`, `zaproxy`, `wpscan`, `joomscan`,
  `droopescan`, `cmsmap`, `xsser`, `commix`, `dalfox`,
  `feroxbuster`, `nuclei`, `httpx`
- **Recon/OSINT:** `theharvester`, `amass`, `subfinder`,
  `assetfinder`, `findomain`, `maltego`, `shodan-cli`, `censys-cli`,
  `seclists`, `wordlists`
- **Network/AD:** `responder`, `enum4linux`, `crackmapexec`,
  `bloodhound`, `impacket-scripts`, `kerberoast`, `evilginx2`,
  `sslstrip`, `snort`, `suricata`, `zeek`
- **Wireless/RE:** `kismet`, `radare2`, `ghidra`, `cutter`,
  `fern-wifi-cracker`
- **Development:** `terraform`, `helm`, `virtualbox`, `code`,
  `codium`, `sublime-text`, `eclipse`, `intellij-idea-community`,
  `pycharm-community`, `pgadmin4`, `dbeaver-ce`, `postman`,
  `insomnia`, `dart`, `flutter`, `deno`, `bun`, `zig`, `julia`,
  `google-cloud-cli`, `dotnet-sdk-7.0`

Several of these can be installed afterwards from their official
upstream releases (for example VS Code, Terraform, Burp Suite
Community, Metasploit) — but they are not baked into the ISO, and
adding Kali/Parrot repositories to get them is not supported.
