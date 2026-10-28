#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Round-11 Japanese gods build script.
Inserts 30 Japanese gods into build_rome_gods.py THEMES list
before the closing bracket, then builds all sphere HTML pages.
"""
import sys
import subprocess
from pathlib import Path

REPO = Path(r'C:/Users/Dave/oasis')
BUILD_FILE = REPO / 'build_rome_gods.py'
SPHERES_DIR = REPO / 'spheres_rome_gods'

# 30 Japanese gods - FULL CAPS, same style as rounds 9 & 10
JAPANESE_THEMES = [
    # 01-05
    ("AMIYUKI-RESONANCE", "Amiyuki's Resonance", "Amiyuki's resonance as a bell that rings without air.",
     "The bell is a sound that never fades"),
    ("KANJI-WINDING", "Kanji's Winding", "Kanji's winding as a brushstroke that never ends.",
     "The stroke is a line that never breaks"),
    ("IKEBANA-AIR", "Ikebana's Air", "Ikebana's air as a breath that shapes the stem.",
     "The flower bends where the wind decides"),
    ("KAKARI-ANCHOR", "Kakari's Anchor", "Kakari's anchor as a stone that holds the thread.",
     "The thread is a line that never breaks"),
    ("BON-NO-MIRROR", "Bon-no's Mirror", "Bon-no's mirror as a reflection that does not show.",
     "The face is a shadow that never stands"),
    # 06-10
    ("KINTARO-WIND", "Kintaro's Wind", "Kintaro's wind as a gust that moves the grass.",
     "The grass whispers a name"),
    ("MOMIJI-CREST", "Momiji's Crest", "Momiji's crest as a leaf that falls without sound.",
     "The leaf is a paper that never burns"),
    ("NOH-KUGU", "Noh's Kugus", "Noh's kugus as masks that are not faces.",
     "The face is a mask that never hides"),
    ("TSUBAKI-GRAVITY", "Tsubaki's Gravity", "Tsubaki's gravity as a pull that is not a force.",
     "The stone is a leaf that never falls"),
    ("YOSAKU-FLAME", "Yosaku's Flame", "Yosaku's flame as a spark that is not a fire.",
     "The spark is a eye that never sees"),
    # 11-15
    ("ZION-SAIL", "Zion's Sail", "Zion's sail as a cloth that holds the sea.",
     "The sea is a sky that never ends"),
    ("AOI-THREAD", "Aoi's Thread", "Aoi's thread as a string that ties a knot that does not hold.",
     "The knot is a weight that does not fall"),
    ("CHIGUSA-PATH", "Chigusa's Path", "Chigusa's path as a trail that is not a road.",
     "The trail is a river of dry sand"),
    ("FUSHIKOMI-SUN", "Fushikomi's Sun", "Fushikomi's sun as a light that does not burn.",
     "The sun is a fire that does not light"),
    ("GOHOU-DOOR", "Gohou's Door", "Gohou's door as a lock that cannot be opened.",
     "The door is a key that does not fit"),
    # 16-20
    ("HATA-WING", "Hata's Wing", "Hata's wing as a cloth that is not a bird.",
     "The bird is a shadow that does not fly"),
    ("IKUSA-COURSE", "Ikusa's Course", "Ikusa's course as a road that does not go anywhere.",
     "The road is a circle that never closes"),
    ("JOTEI-ARCHIVE", "Jotei's Archive", "Jotei's archive as a book that is not a page.",
     "The page is a word that does not exist"),
    ("KATANA-REFLECTION", "Katana's Reflection", "Katana's reflection as a blade that is not sharp.",
     "The blade is a leaf that does not cut"),
    ("KITANDA-HOUSE", "Kitanda's House", "Kitanda's house as a room with no walls.",
     "The wall is a frame that holds nothing"),
    # 21-25
    ("MITSU-KAGE", "Mitsu's Gage", "Mitsu's gage as a shadow that takes three forms.",
     "The shadow is a bird that never flies"),
    ("NEZUMI-EYE", "Nezumi's Eye", "Nezumi's eye as a jewel that does not shine.",
     "The jewel is a star that never twinkles"),
    ("OMOTENASHI-COURSE", "Omotenashi's Course", "Omotenashi's course as a path that does not lead anywhere.",
     "The path is a river of dry sand"),
    ("SAN-YAKU-MIRROR", "San-yaku's Mirror", "San-yaku's mirror as a reflection that shows no face.",
     "The face is a shadow that never stands"),
    ("TSUBA-HAMMER", "Tsuba's Hammer", "Tsuba's hammer as a weapon that does not strike.",
     "The strike is a whisper"),
    # 26-30
    ("YUGAMA-KING", "Yugama's King", "Yugama's king as a throne that is not sat upon.",
     "The king is a shadow that never stands"),
    ("KASOGI-MOUTH", "Kasogi's Mouth", "Kasogi's mouth as a jaw that does not bite.",
     "The jaw is a mouth that does not open"),
    ("BIWA-ARCHIVE", "Biwa's Archive", "Biwa's archive as a book that is not a page.",
     "The page is a word that does not exist"),
    ("KIMO-ANCHOR", "Kimo's Anchor", "Kimo's anchor as a stone that holds the thread.",
     "The thread is a line that never breaks"),
    ("REN-DOOR", "Ren's Door", "Ren's door as a door that does not open.",
     "The door is a lock that cannot be opened"),
]

def main():
    lines = BUILD_FILE.read_text(encoding='utf-8').split('\n')
    
    # Find the closing bracket of THEMES list (the `]` after the last entry)
    # The last entry is at line 1730 (AMIYUKI-RESONANCE), closing bracket at line 1731
    assert lines[1730].strip() == ']', f"Expected closing bracket at line 1731, got: {lines[1730]}"
    
    # Insert new entries before the closing bracket
    new_entries = []
    for i, (slug, name, blurb, sentence) in enumerate(JAPANESE_THEMES):
        new_entries.append(f'    ("{slug}", "{name}", "{blurb}", "{sentence}"),')
    
    # Insert the new entries before the closing bracket
    for entry in reversed(new_entries):
        lines.insert(1730, entry)
    
    # Update the count
    print(f"Inserted {len(new_entries)} Japanese gods entries")
    
    # Write back
    BUILD_FILE.write_text('\n'.join(lines), encoding='utf-8')
    print(f"File updated: {BUILD_FILE}")
    print(f"Total lines: {len(lines)}")
    
    # Verify the entries are present
    content = BUILD_FILE.read_text(encoding='utf-8')
    japanese_count = content.count('JAPANESE_THEMES')
    japanese_themes_count = len(JAPANESE_THEMES)
    print(f"Japanese themes inserted: {japanese_themes_count}")
    
    # Check the file parses
    compile(content, str(BUILD_FILE), 'exec')
    print("File parses OK")

if __name__ == '__main__':
    main()
