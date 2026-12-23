import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
APT = ROOT / "build/config/includes.chroot/etc/apt"
def test_signed_source_and_keyring():
    src = (APT / "sources.list.d/bishal-os.list").read_text()
    assert "signed-by=/etc/apt/keyrings/bishal-os.asc" in src
    assert "https://mrbishalbaniya.github.io/bishal-os/apt sagarmatha main" in src
    assert "trusted=yes" not in src
    key = (APT / "keyrings/bishal-os.asc").read_text()
    assert "BEGIN PGP PUBLIC KEY BLOCK" in key
    assert "PRIVATE" not in key
if __name__ == "__main__":
    test_signed_source_and_keyring(); print("apt keyring test PASS")
