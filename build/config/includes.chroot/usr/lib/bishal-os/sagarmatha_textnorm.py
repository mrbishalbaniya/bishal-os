"""Sagarmatha AI Nepali TTS text normalization.

Turns written forms a Nepali voice misreads (digits, currency,
dates, times, temperatures, English tech words) into spoken
Devanagari before synthesis. Pure stdlib, offline.
"""
import re, unicodedata

ONES = ["शून्य","एक","दुई","तीन","चार","पाँच","छ","सात","आठ","नौ","दश",
"एघार","बाह्र","तेह्र","चौध","पन्ध्र","सोह्र","सत्र","अठार","उन्नाइस","बीस",
"एक्काइस","बाइस","तेइस","चौबीस","पच्चीस","छब्बीस","सत्ताइस","अट्ठाइस",
"उनन्तीस","तीस","एकतीस","बत्तीस","तेत्तीस","चौंतीस","पैँतीस","छत्तीस",
"सैँतीस","अडतीस","उनन्चालीस","चालीस","एकचालीस","बयालीस","त्रिचालीस",
"चवालीस","पैँतालीस","छयालीस","सच्चालीस","अडचालीस","उनन्चास","पचास",
"एकाउन्न","बाउन्न","त्रिपन्न","चवन्न","पचपन्न","छपन्न","सन्ताउन्न",
"अन्ठाउन्न","उनन्साठी","साठी","एकसट्ठी","बयसट्ठी","त्रिसट्ठी","चौंसट्ठी",
"पैँसट्ठी","छयसट्ठी","सतसट्ठी","अडसट्ठी","उनन्सत्तरी","सत्तरी","एकहत्तर",
"बहत्तर","त्रिहत्तर","चौहत्तर","पचहत्तर","छयहत्तर","सतहत्तर","अठहत्तर",
"उनासी","असी","एकासी","बयासी","त्रिआसी","चौरासी","पचासी","छयासी",
"सतासी","अठासी","उनान्नब्बे","नब्बे","एकान्नब्बे","बयान्नब्बे","त्रिआन्नब्बे",
"चौरान्नब्बे","पन्चान्नब्बे","छयान्नब्बे","सन्तान्नब्बे","अन्ठान्नब्बे","उनान्सय"]
SCALES = [(10**7, "करोड"), (10**5, "लाख"), (10**3, "हजार"), (100, "सय")]
MONTHS = ["जनवरी","फेब्रुअरी","मार्च","अप्रिल","मे","जुन","जुलाइ","अगस्ट",
          "सेप्टेम्बर","अक्टोबर","नोभेम्बर","डिसेम्बर"]
TECH = {"cpu":"सीपीयू","gpu":"जीपीयू","ram":"र्याम","ai":"एआई","pdf":"पीडीएफ",
"linux":"लिनक्स","windows":"विन्डोज","internet":"इन्टरनेट","wifi":"वाइफाइ",
"wi-fi":"वाइफाइ","computer":"कम्प्युटर","laptop":"ल्यापटप","mobile":"मोबाइल",
"phone":"फोन","file":"फाइल","folder":"फोल्डर","download":"डाउनलोड",
"upload":"अपलोड","email":"इमेल","website":"वेबसाइट","online":"अनलाइन",
"offline":"अफलाइन","app":"एप","software":"सफ्टवेयर","hardware":"हार्डवेयर",
"keyboard":"किबोर्ड","screen":"स्क्रिन","battery":"ब्याट्री","charger":"चार्जर",
"gb":"जीबी","mb":"एमबी","kb":"केबी","tb":"टीबी","km":"किलोमिटर",
"kg":"केजी","usb":"यूएसबी","bluetooth":"ब्लुटुथ","camera":"क्यामेरा",
"video":"भिडियो","photo":"फोटो","message":"म्यासेज","password":"पासवर्ड",
"nepal":"नेपाल","kathmandu":"काठमाडौं","sagarmatha":"सगरमाथा"}
DEVA_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

def number_words(n):
    n = int(n)
    if n < 0:
        return "माइनस " + number_words(-n)
    if n < 100:
        return ONES[n]
    parts = []
    for value, name in SCALES:
        if n >= value:
            q, n = divmod(n, value)
            parts.append(number_words(q) + " " + name)
    if n:
        parts.append(ONES[n])
    return " ".join(parts)

def _num(s):
    s = s.replace(",", "")
    if "." in s:
        whole, frac = s.split(".", 1)
        return (number_words(int(whole or 0)) + " दशमलव " +
                " ".join(ONES[int(d)] for d in frac))
    return number_words(int(s))

def _time(m):
    h, minute, ap = int(m.group(1)), int(m.group(2)), (m.group(3) or "").upper()
    if ap == "AM":
        part = "बिहान"
    elif ap == "PM":
        part = "दिउँसो" if h < 5 else "बेलुका"
    else:
        part = ""
    hour12 = h % 12 or 12
    if minute == 0:
        spoken = number_words(hour12) + " बजे"
    elif minute == 15:
        spoken = "सवा " + number_words(hour12)
    elif minute == 30:
        spoken = "साढे " + number_words(hour12)
    elif minute == 45:
        spoken = "पौने " + number_words(hour12 % 12 + 1)
    else:
        spoken = number_words(hour12) + " बजेर " + number_words(minute) + " मिनेट"
    return (part + " " + spoken).strip()

def _date(m):
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if not (1 <= mo <= 12 and 1 <= d <= 31):
        return m.group(0)
    return f"{number_words(y)} {MONTHS[mo-1]} {number_words(d)}"

def normalize_for_speech(text):
    """Written Nepali/mixed text -> spoken Devanagari for TTS."""
    t = unicodedata.normalize("NFC", str(text)).translate(DEVA_DIGITS)
    t = re.sub(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", _date, t)
    t = re.sub(r"\b(\d{1,2}):(\d{2})\s*([AaPp][Mm])?\b", _time, t)
    t = re.sub(r"(-?\d+(?:\.\d+)?)\s*°\s*C\b",
               lambda m: _num(m.group(1)) + " डिग्री सेल्सियस", t)
    t = re.sub(r"(-?\d+(?:\.\d+)?)\s*°\s*F\b",
               lambda m: _num(m.group(1)) + " डिग्री फरेनहाइट", t)
    t = re.sub(r"(?:Rs\.?|NPR|रू\.?)\s*([\d,]+(?:\.\d+)?)",
               lambda m: _num(m.group(1)) + " रुपैयाँ", t, flags=re.I)
    t = re.sub(r"([\d,]+(?:\.\d+)?)\s*(?:रुपैयाँ|रुपैया|rupees?)\b",
               lambda m: _num(m.group(1)) + " रुपैयाँ", t, flags=re.I)
    t = re.sub(r"\$\s*([\d,]+(?:\.\d+)?)",
               lambda m: _num(m.group(1)) + " डलर", t)
    t = re.sub(r"([\d,]+(?:\.\d+)?)\s*%",
               lambda m: _num(m.group(1)) + " प्रतिशत", t)
    t = re.sub(r"\b\d[\d,]*(?:\.\d+)?\b", lambda m: _num(m.group(0)), t)
    t = re.sub(r"[A-Za-z][A-Za-z-]*",
               lambda m: TECH.get(m.group(0).lower(), m.group(0)), t)
    return re.sub(r"\s+", " ", t).strip()
