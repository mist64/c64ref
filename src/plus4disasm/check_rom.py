#!/usr/bin/env python3
"""Check a disassembly text file against ROM images.

Every byte from START to the end of the ROM images must be listed exactly
once, in address order, with the value it has in the ROM; code lines must
be formatted as ".,ADDR BYTES MNEMONIC" and comments must start at column 33.

usage: check_rom.py FILE START ROM [ROM...]
example: check_rom.py plus4disasm_cbm.txt 8000 basic.bin kernal.bin
"""

import re
import sys

filename, start = sys.argv[1], int(sys.argv[2], 16)
rom = b''.join(open(f, 'rb').read() for f in sys.argv[3:])
end = start + len(rom)

errors = 0


def error(lineno, message):
	global errors
	errors += 1
	if errors <= 50:
		print(f'{filename}:{lineno}: {message}')


pc = start
for lineno, line in enumerate(open(filename, encoding='utf-8').read().split('\n'), 1):
	if line == '' or line[0] in '-#':
		continue
	if not line.startswith('.'):
		if not line.startswith(' ' * 32):
			error(lineno, 'comment line without 32 leading spaces')
		continue
	m = re.match(r'^\.([,:])([0-9A-F]{4})((?: [0-9A-F]{2})+)( +|$)', line)
	if not m:
		error(lineno, 'malformed address line')
		continue
	kind, addr, data = m.group(1), int(m.group(2), 16), bytes.fromhex(m.group(3))
	if len(line) > 32 and line[31] != ' ':
		error(lineno, 'comment does not start at column 33')
	if kind == ',':
		if len(data) > 3 or not re.match(r'^[A-Z]{3}( \S+)?$', line[16:32].rstrip()):
			error(lineno, 'malformed code line')
	elif len(data) > 8:
		error(lineno, 'more than 8 bytes on a data line')
	if addr != pc:
		error(lineno, f'address ${addr:04X}, expected ${pc:04X}')
	for i, b in enumerate(data):
		a = addr + i
		if not start <= a < end:
			error(lineno, f'address ${a:04X} outside of the ROM')
		elif rom[a - start] != b:
			error(lineno, f'${a:04X}: ${b:02X} in the file, ${rom[a - start]:02X} in the ROM')
	pc = addr + len(data)

if pc != end:
	error(lineno, f'file ends at ${pc:04X}, ROM ends at ${end:04X}')
if errors:
	print(f'{errors} errors')
	sys.exit(1)
print(f'OK: ${start:04X}-${end - 1:04X} covered exactly once, all bytes match the ROM')
