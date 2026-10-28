#!/usr/bin/env python3
"""Add seal-of-seals to CANVAS_FNS properly."""
import re

with open('build_rome_gods.py', encoding='utf-8') as f:
    content = f.read()

# Check if seal-of-seals is already there
if '"seal-of-seals"' in content:
    print('seal-of-seals already exists')
else:
    # Find the CANVAS_FNS dictionary closing brace
    # Find the last entry before the closing brace
    # Look for the pattern: "hex-balance": _hex_balance,
    pattern = r'    "hex-balance": _hex_balance,$'
    if not re.search(pattern, content):
        print('Could not find "hex-balance" entry')
    else:
        new_content = content.replace(
            '    "hex-balance": _hex_balance,',
            '    "hex-balance": _hex_balance,\n    "seal-of-seals": _circle_of_five,'
        )
        if new_content != content:
            with open('build_rome_gods.py', 'w', encoding='utf-8') as f:
                f.write(new_content)
            print('Added seal-of-seals')
        else:
            print('No replacement made')

# Verify
with open('build_rome_gods.py', encoding='utf-8') as f:
    content = f.read()
print('Current count of "seal-of-seals": ' + str(content.count('"seal-of-seals"')))
