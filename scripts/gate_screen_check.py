#!/usr/bin/env python3
"""Classify a gate screenshot as greeter / desktop / unknown.

Stdlib-only PNG reader (QEMU screendump output: 8-bit RGB/RGBA), so
the CI runner needs no Pillow. Signatures calibrated on real frames:
  greeter (gate run 51052434457, 04-greeter.png): the LightDM login
    dialog fills the centre -- ~39% of centre pixels are the dialog
    grey (46,46,46).
  desktop (UEFI run #9, 13-desktop.png): XFCE panel across the top
    -- ~76% of the top strip is panel grey (33,33,33) and there is
    no centre dialog.
  greeter, trixie (gate run 52947564920, 03-boot-9.png): LightDM
    dialog is WHITE, not grey -- ~42.7% of centre pixels near-white
    (255,255,255), vs 0.1% on desktop frames and 0.0% on
    GRUB/installer. The grey-only rule classified this clear
    greeter "unknown" (false FAIL, Phase C never tried login).
  desktop, bottom panel (gate run 51273095428, 05-desktop.png):
    Windows profile puts a near-black panel across the bottom with
    light panel text/icons -- ~2.2% of the bottom 32px strip is
    light (sum>300), vs 0.0% on greeter/GRUB/installer frames from
    the same run, and no centre dialog. The old top-only rule
    classified this real desktop "unknown" (false FAIL).
Prints "<class> dialog=<frac> panel=<frac> bottom=<frac>"; exit 0 desktop,
1 greeter, 2 unknown/unreadable. The gate must never PASS on a
greeter frame (run 51052434457 did: password typed into the
username field, 05-desktop.png still showed the greeter).
"""
import struct
import sys
import zlib


def read_png_rgb(path):
    data = open(path, "rb").read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    pos, idat, plte = 8, b"", None
    width = height = depth = ctype = None
    while pos < len(data):
        length, tag = struct.unpack(">I4s", data[pos:pos + 8])
        chunk = data[pos + 8:pos + 8 + length]
        if tag == b"IHDR":
            width, height, depth, ctype = struct.unpack(">IIBB", chunk[:10])
        elif tag == b"PLTE":
            plte = chunk
        elif tag == b"IDAT":
            idat += chunk
        pos += 12 + length
    if depth != 8 or ctype not in (0, 2, 3, 6):
        raise ValueError(f"unsupported PNG depth={depth} type={ctype}")
    channels = {0: 1, 2: 3, 3: 1, 6: 4}[ctype]
    raw = zlib.decompress(idat)
    stride = width * channels
    rows, prev, off = [], bytearray(stride), 0
    for _ in range(height):
        ftype = raw[off]
        line = bytearray(raw[off + 1:off + 1 + stride])
        off += 1 + stride
        if ftype == 1:
            for i in range(channels, stride):
                line[i] = (line[i] + line[i - channels]) & 0xFF
        elif ftype == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif ftype == 3:
            for i in range(stride):
                left = line[i - channels] if i >= channels else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(stride):
                a = line[i - channels] if i >= channels else 0
                b = prev[i]
                c = prev[i - channels] if i >= channels else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pred = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pred) & 0xFF
        elif ftype != 0:
            raise ValueError(f"bad PNG filter {ftype}")
        rows.append(line)
        prev = line

    def pixel(x, y):
        i = x * channels
        row = rows[y]
        if ctype == 2:
            return row[i], row[i + 1], row[i + 2]
        if ctype == 6:
            return row[i], row[i + 1], row[i + 2]
        if ctype == 3 and plte:
            j = row[i] * 3
            return plte[j], plte[j + 1], plte[j + 2]
        return row[i], row[i], row[i]

    return width, height, pixel


def frac_near(pixel, x0, x1, y0, y1, target, tol=6, step=4):
    hit = total = 0
    for y in range(y0, y1, step):
        for x in range(x0, x1, step):
            r, g, b = pixel(x, y)
            total += 1
            if (abs(r - target[0]) <= tol and abs(g - target[1]) <= tol
                    and abs(b - target[2]) <= tol):
                hit += 1
    return hit / total if total else 0.0


def frac_light(pixel, x0, x1, y0, y1, step=2):
    hit = total = 0
    for y in range(y0, y1, step):
        for x in range(x0, x1, step):
            total += 1
            if sum(pixel(x, y)) > 300:
                hit += 1
    return hit / total if total else 0.0


def classify(path):
    w, h, pixel = read_png_rgb(path)
    # Bookworm greeter dialog is grey (46,46,46); trixie dialog is
    # white. Either centre fill is the login dialog.
    dialog = max(
        frac_near(pixel, w // 3, 2 * w // 3, h // 3, 2 * h // 3,
                  (46, 46, 46)),
        frac_near(pixel, w // 3, 2 * w // 3, h // 3, 2 * h // 3,
                  (255, 255, 255), tol=12))
    panel = frac_near(pixel, 0, w, 0, max(8, h // 25), (33, 33, 33))
    # Bottom-panel profiles (Windows): light text/icons on the dark
    # bottom panel. Greeter/GRUB/installer bottoms measure 0.000.
    bottom = frac_light(pixel, 0, w, max(0, h - 32), h)
    if dialog > 0.15:
        cls = "greeter"
    elif dialog < 0.05 and (panel > 0.25 or 0.005 < bottom < 0.15):
        cls = "desktop"
    else:
        cls = "unknown"
    return cls, dialog, panel, bottom


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    try:
        cls, dialog, panel, bottom = classify(sys.argv[1])
    except Exception as exc:  # unreadable frame is never a pass
        print(f"unknown error={exc}")
        return 2
    print(f"{cls} dialog={dialog:.3f} panel={panel:.3f} "
          f"bottom={bottom:.3f}")
    return {"desktop": 0, "greeter": 1}.get(cls, 2)


if __name__ == "__main__":
    sys.exit(main())
