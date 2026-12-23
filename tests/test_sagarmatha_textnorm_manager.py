import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..",
    "build/config/includes.chroot/usr/lib/bishal-os"))
import sagarmatha_textnorm as tn
import sagarmatha_model_manager as mm

def test_numbers():
    assert tn.number_words(500) == "पाँच सय"
    assert tn.number_words(2026) == "दुई हजार छब्बीस"
    assert tn.number_words(150000) == "एक लाख पचास हजार"
    assert tn.normalize_for_speech("५००") == "पाँच सय"

def test_currency_temp_percent():
    assert tn.normalize_for_speech("Rs. 500") == "पाँच सय रुपैयाँ"
    assert tn.normalize_for_speech("NPR 1,499") == "एक हजार चार सय उनान्सय रुपैयाँ"
    assert tn.normalize_for_speech("25°C") == "पच्चीस डिग्री सेल्सियस"
    assert tn.normalize_for_speech("50%") == "पचास प्रतिशत"

def test_time_date_tech():
    assert tn.normalize_for_speech("10:30 AM") == "बिहान साढे दश"
    assert tn.normalize_for_speech("2026-12-23") == "दुई हजार छब्बीस डिसेम्बर तेइस"
    out = tn.normalize_for_speech("CPU र Linux मा Wi-Fi छैन")
    assert "सीपीयू" in out and "लिनक्स" in out and "वाइफाइ" in out

def test_manager_plan_unload_sweep(tmp_path=None):
    os.environ["SAGARMATHA_DATA"] = "/tmp/sagarmatha-mm-test"
    mm.acquire("chat", force=True); mm.release("chat")
    p = mm.plan("vision", available_mb=600)
    assert p["action"] == "load" and "chat" in p["unload"]
    assert mm.plan("chat", available_mb=100)["action"] == "already-resident"
    mm.acquire("tts", force=True); mm.release("tts")
    gone = mm.sweep(idle_s=0, now=time.time() + 10)
    assert "tts" in gone
    st = mm.status()
    assert st["memory"]["total_mb"] and "vision" in st["roles"]
    try:
        mm.acquire("vision", force=False)
    except MemoryError:
        pass
    mm.unload("vision"); mm.unload("chat")

if __name__ == "__main__":
    test_numbers(); test_currency_temp_percent()
    test_time_date_tech(); test_manager_plan_unload_sweep()
    print("textnorm+manager 4/4 PASS")
