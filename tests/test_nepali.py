import sys,os
sys.path.insert(0,'build/config/includes.chroot/usr/lib/bishal-os')
import nepali_calendar as c
from datetime import date,timedelta
# Known published dates
assert c.ad_to_bs(date(2026,12,21))==(2083,9,6)
assert c.bs_to_ad(2083,9,6)==date(2026,12,21)
assert c.ad_to_bs(date(2024,4,13))==(2081,1,1)
assert c.ad_to_bs(date(2025,4,14))==(2082,1,1)
assert c.format_bs(date(2026,12,21))=="सोमबार, पुस ६, २०८३"
assert c.MONTH_DAYS[2083]==(31,31,32,31,31,31,30,29,30,29,30,30)
# Roundtrip every day 2020-2030 + month boundaries
d=date(2020,1,1)
while d<date(2030,1,1):
    assert c.bs_to_ad(*c.ad_to_bs(d))==d; d+=timedelta(days=1)
for bad in [(2083,9,31),(2083,13,1),(1900,1,1)]:
    try: c.bs_to_ad(*bad); assert False
    except ValueError: pass
# Config files
inc='build/config/includes.chroot/'
assert 'ne_NP.UTF-8' in open(inc+'etc/locale.gen').read()
assert open(inc+'etc/timezone').read().strip()=='Asia/Kathmandu'
pkgs=open('build/config/package-lists/bishal-os.list.chroot').read()
for p in ['locales','fonts-lohit-deva','ibus-m17n','m17n-db','hunspell-ne']:
    assert p in pkgs,p
print("test_nepali ALL PASS")
