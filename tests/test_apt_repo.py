import gzip, hashlib, pathlib, re
ROOT = pathlib.Path(__file__).resolve().parents[1]
APT = ROOT / "docs/apt"
def test_indexes_consistent():
    pkgs = (APT/"dists/sagarmatha/main/binary-amd64/Packages").read_bytes()
    gzp = APT/"dists/sagarmatha/main/binary-amd64/Packages.gz"
    if gzp.exists() and "Packages.gz" in (APT/"dists/sagarmatha/InRelease").read_text():
        assert gzip.decompress(gzp.read_bytes()) == pkgs
    rel = (APT/"dists/sagarmatha/InRelease").read_text()
    assert hashlib.sha256(pkgs).hexdigest() in rel
    assert "BEGIN PGP SIGNATURE" in rel
    for name, sha in re.findall(r'Filename: pool/main/(\S+)\nSize: \d+\nMD5sum: \S+\nSHA1: \S+\nSHA256: (\S+)', pkgs.decode()):
        f = APT/"pool/main"/name
        if f.exists():  # pool .debs land via publish workflow
            assert hashlib.sha256(f.read_bytes()).hexdigest() == sha, name
def test_no_private_key_and_real_packaging():
    assert "PRIVATE" not in (APT/"bishal-os.asc").read_text()
    assert (ROOT/"packaging/apt/bishal-os-keyring/etc/apt/sources.list.d/bishal-os.list").exists()
    assert (ROOT/"packaging/apt/bishal-security/etc/sysctl.d/99-bishal-security.conf").exists()
    script = (ROOT/"scripts/build-apt-repo.sh").read_text()
    assert "--sign" in script and "dearmor" in script
if __name__ == "__main__":
    test_indexes_consistent(); test_no_private_key_and_real_packaging()
    print("apt repo tests PASS")
