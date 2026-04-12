#!/usr/bin/env python3
"""Fix mojibake encoding corruption in erebos.py.

The file was read as CP1252 and re-saved as UTF-8, corrupting all non-ASCII characters.
This script reverses the process.
"""
import sys

# CP1252 byte -> Unicode codepoint mapping for 0x80-0x9F
cp1252_high = {
    0x80: 0x20AC,  # euro sign
    0x82: 0x201A,
    0x83: 0x0192,
    0x84: 0x201E,
    0x85: 0x2026,
    0x86: 0x2020,
    0x87: 0x2021,
    0x88: 0x02C6,
    0x89: 0x2030,
    0x8A: 0x0160,
    0x8B: 0x2039,
    0x8C: 0x0152,
    0x8E: 0x017D,
    0x91: 0x2018,
    0x92: 0x2019,
    0x93: 0x201C,
    0x94: 0x201D,
    0x95: 0x2022,
    0x96: 0x2013,
    0x97: 0x2014,
    0x98: 0x02DC,
    0x99: 0x2122,
    0x9A: 0x0161,
    0x9B: 0x203A,
    0x9C: 0x0153,
    0x9E: 0x017E,
    0x9F: 0x0178,
    # Undefined CP1252 bytes kept as their codepoint values
    0x81: 0x0081,
    0x8D: 0x008D,
    0x8F: 0x008F,
    0x90: 0x0090,
    0x9D: 0x009D,
}

# Build reverse mapping: unicode codepoint -> original byte
reverse_map = {}
for byte_val, unicode_cp in cp1252_high.items():
    reverse_map[unicode_cp] = byte_val
# 0xA0-0xFF map 1:1 in CP1252 / Latin-1
for b in range(0xA0, 0x100):
    reverse_map[b] = b

def fix_mojibake(broken_text: str) -> str:
    """Convert CP1252-misread UTF-8 text back to original."""
    original_bytes = bytearray()
    extra_utf8_bytes = 0
    for ch in broken_text:
        cp = ord(ch)
        if cp < 0x80:
            # Plain ASCII - unchanged
            original_bytes.append(cp)
        elif cp in reverse_map:
            # Maps back to a single byte
            original_bytes.append(reverse_map[cp])
        else:
            # Character not in our corruption map - encode as UTF-8 directly
            # (these would be legitimate Unicode not involved in corruption)
            original_bytes.extend(ch.encode('utf-8', errors='replace'))
            extra_utf8_bytes += 1
    if extra_utf8_bytes:
        print(f"  Note: {extra_utf8_bytes} chars kept as direct UTF-8 (not in corruption map)")
    return original_bytes.decode('utf-8', errors='replace')


if __name__ == '__main__':
    fname = sys.argv[1] if len(sys.argv) > 1 else 'erebos.py'
    
    print(f"Reading {fname}...")
    with open(fname, 'r', encoding='utf-8-sig') as f:
        broken = f.read()
    
    print("Fixing mojibake...")
    fixed = fix_mojibake(broken)
    
    # Verify some expected strings exist
    checks = ['ä', 'ö', 'ü', 'ß', '═', '─', '★', 'Überfall', 'gewählt']
    for s in checks:
        found = s in fixed
        print(f"  Check '{s}': {'OK' if found else 'MISSING'}")
    
    # Write back without BOM
    print(f"Writing fixed {fname}...")
    with open(fname, 'w', encoding='utf-8') as f:
        f.write(fixed)
    print("Done.")
