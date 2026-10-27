#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Complete deterministic build:
Build 252 themes (192 base + 30 round-7 Italian + 30 round-8 German + 30 round-9 Russian + 30 round-10 German)
Committed to git, 0root.ai as hosting context.

The committed HEAD already has 342 themes (192 base + 30 r7 + 30 r8 + 30 r9).
This script only adds round-10 (30 German gods, FULL CAPS).

Add round-10: 30 NEW German god themes, FULL CAPS, committed to git, 0root.ai as hosting context.
"""
import ast, os, re, sys
os.chdir(r'C:\Users\Dave\oasis')

print('=' * 70)
print('STEP 1: Read committed HEAD and verify')
print('=' * 70)

with open('build_rome_gods.py') as f:
    content = f.read()

# Verify the file is valid Python
try:
    ast.parse(content)
    print('Committed HEAD Python syntax OK')
except SyntaxError as e:
    print(f'Committed HEAD syntax error: {e}')
    sys.exit(1)

themes = re.findall(r'^\s*\(\s*"([^"]+)"', content, re.M)
print(f'Committed HEAD themes: {len(themes)}')

# Round-10 themes (30 German gods, FULL CAPS)
r10 = [
    ('PHOENIX-VOICE', "PHOENIX-VOICE", "Phoenix's voice as a sound that is not the thing it is.", "The voice is a song that never dies", "the song of a bird that never dies"),
    ('HYDRA-HEART', "HYDRA-HEART", "Hydra's heart as a place that is not there.", "The heart is a door that never opens", "the door that opens never"),
    ('CERBERUS-WAY', "CERBERUS-WAY", "Cerberus's way as a road that goes down as well as up.", "The road is a staircase that goes down", "the staircase below"),
    ('CHIMERA-ROYAL', "CHIMERA-ROYAL", "Chimera's royal as a house that is not a room.", "The house is a room of mirrors that does not reflect", "the mirror that does not show"),
    ('SISYPHEAN-DOUBLE', "SISYPHEAN-DOUBLE", "Sisyphus's double as a hand that is not there.", "The hand is a shadow that moves with the body", "the shadow that moves behind"),
    ('LABYRINTH-ARCHIVE', "LABYRINTH-ARCHIVE", "Labyrinth's archive as a book that is not a page.", "The book is a page that does not exist", "the page that does not exist"),
    ('MINOTAUR-EYE', "MINOTAUR-EYE", "Minotaur's eye as a jewel that does not shine.", "The jewel is a star that does not twinkle", "the star that does not twinkle"),
    ('AGLAIA-SUN', "AGLAIA-SUN", "Aglaia's sun as a fire that does not burn.", "The fire is a flame that does not light", "the flame that does not light"),
    ('THALES-WATER', "THALES-WATER", "Thales's water as a sea that is not wet.", "The sea is a wave that does not move", "the wave that does not move"),
    ('DEMETER-DOOR', "DEMETER-DOOR", "Demeter's door as a key that is not a lock.", "The key is a lock that does not open", "the lock that does not open"),
    ('EUREKAMAGUS-BRAIN', "EUREKAMAGUS-BRAIN", "Eurekamagus's brain as a thought that is not a mind.", "The thought is a mind that cannot think", "the mind that cannot think"),
    ('ARISTOTLE-LAMP', "ARISTOTLE-LAMP", "Aristotle's lamp as a light that is not a fire.", "The light is a flame that does not burn", "the flame that does not burn"),
    ('PNEUMA-WIND', "PNEUMA-WIND", "Pneuma's wind as a breath that is not a lung.", "The breath is a lung that cannot breathe", "the lung that cannot breathe"),
    ('HYLE-GROUND', "HYLE-GROUND", "Hyle's ground as a land that is not there.", "The ground is a floor that does not hold", "the floor that does not hold"),
    ('TELEOLOGY-COIN', "TELEOLOGY-COIN", "Teleology's coin as a gold that is not gold.", "The coin is a gold that cannot buy", "the gold that cannot buy"),
    ('ENTROPY-SHAFT', "ENTROPY-SHAFT", "Entropy's shaft as a mountain that is not there.", "The shaft is a well that goes down", "the well that goes down"),
    ('GENESIS-FIRE', "GENESIS-FIRE", "Genesis's fire as a spark that does not start.", "The spark is a fire that does not begin", "the fire that does not begin"),
    ('ESCHER-CLOCK', "ESCHER-CLOCK", "Escher's clock as a time that is not time.", "The clock is a hand that does not move", "the hand that does not move"),
    ('ANGEL-ALTAR', "ANGEL-ALTAR", "Angel's altar as a house that is not a room.", "The house is a room that holds nothing", "the room that holds nothing"),
    ('DEVIL-EVERYTHING', "DEVIL-EVERYTHING", "Devil's everything as a demon that is not a demon.", "The demon is a god that cannot be worshipped", "the god that cannot be worshipped"),
    ('CROCODILE-MOUTH', "CROCODILE-MOUTH", "Crocodile's mouth as a jaw that does not bite.", "The jaw is a mouth that does not open", "the mouth that does not open"),
    ('ONYX-CORE', "ONYX-CORE", "Onyx's core as a stone that is not a rock.", "The stone is a rock that cannot be broken", "the rock that cannot be broken"),
    ('TURTLES-ALTAR', "TURTLES-ALTAR", "Turtles' altar as a shell that is not a house.", "The shell is a house that cannot be entered", "the house that cannot be entered"),
    ('LEVIATHAN-SEA', "LEVIATHAN-SEA", "Leviathan's sea as a wave that is not a wave.", "The wave is a water that cannot move", "the water that cannot move"),
    ('MOUTH-DEMON', "MOUTH-DEMON", "Mouth demon as a mouth that does not eat.", "The mouth is a jaw that does not open", "the jaw that does not open"),
    ('COLOSSUS-EYE', "COLOSSUS-EYE", "Colossus's eye as a jewel that does not shine.", "The jewel is a star that does not twinkle", "the star that does not twinkle"),
    ('STYX-FLOOD', "STYX-FLOOD", "Styx's flood as a wave that does not move.", "The wave is a water that cannot move", "the water that cannot move"),
    ('PHOENIX-ALTAR', "PHOENIX-ALTAR", "Phoenix's altar as a fire that does not burn.", "The fire is a flame that does not light", "the flame that does not light"),
    ('HELL-GATE', "HELL-GATE", "Hell's gate as a door that does not open.", "The door is a lock that cannot be opened", "the lock that cannot be opened"),
    ('HELL-TOWER', "HELL-TOWER", "Hell's tower as a hill that is not there.", "The tower is a peak that does not exist", "the peak that does not exist"),
]

assert len(r10) == 30, f'Expected 30, got {len(r10)}'

# Build entries for insertion (same format as other rounds)
entries = []
for slug, name, blurb, story, lime in r10:
    entries.append(f'    ("{slug}", "{name}", "{blurb}",')
    entries.append(f'     "{story}", "{lime}"),')

print(f'Created {len(entries)} round-10 entries')

print('=' * 70)
print('STEP 3: Find THEMES closing bracket and insert round-10')
print('=' * 70)

# Find the THEMES closing bracket (the last ] in the file)
lines = content.split('\n')
close_idx = None
for i in range(len(lines) - 1, -1, -1):
    if lines[i].strip() == ']':
        close_idx = i
        break

print(f'Committed HEAD lines: {len(lines)}')
print(f'Closing bracket at line {close_idx}')

# Insert round-10 entries BEFORE the closing bracket (so they're part of THEMES)
new_lines = lines[:close_idx] + entries + lines[close_idx:]

new_content = '\n'.join(new_lines)

# Verify syntax
try:
    ast.parse(new_content)
    print('New file Python syntax OK')
except SyntaxError as e:
    print(f'Syntax error: {e}')
    print('Line', e.lineno, ':', e.text)
    sys.exit(1)

# Write
with open('build_rome_gods.py', 'w') as f:
    f.write(new_content)

print(f'\nWritten build_rome_gods.py: {len(new_lines)} lines')
print(f'Round-10 themes: {len(r10)}')
print(f'New theme count: {len(themes) + len(r10)}')
