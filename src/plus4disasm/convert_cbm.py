#!/usr/bin/env python3
"""Build plus4disasm_cbm.txt from Commodore's original TED sources.

Inputs are the cbmsrc directories BASIC_TED, KERNAL_TED_05 (with palmod set
to true) and CHARSET_TED, each assembled with cbm6502asm into _tmp_obj.obj
and _tmp_lst.lst, plus the two ROM images.  The listing gives the address
of every source line; the bytes and the disassembly are taken from the ROM.

usage: convert_cbm.py BUILD_DIR BASIC_ROM KERNAL_ROM > plus4disasm_cbm.txt

BUILD_DIR is prepared like this (asm is github.com/mist64/cbm6502asm):
	cp -pr cbmsrc/BASIC_TED cbmsrc/KERNAL_TED_05 cbmsrc/CHARSET_TED BUILD_DIR/
	(edit BUILD_DIR/KERNAL_TED_05/kernal.src: "palmod =true")
	cd BUILD_DIR/BASIC_TED     && asm _tmp_obj,_tmp_lst=basic.src
	cd BUILD_DIR/KERNAL_TED_05 && asm _tmp_obj,_tmp_lst=kernal.src
	cd BUILD_DIR/CHARSET_TED   && asm _tmp_obj,_tmp_lst=charrom.src
Then check the result with check_rom.py.
"""

import os
import re
import sys

# 6502 opcode table: opcode -> (mnemonic, addressing mode)
OPCODES = {}
for mnemo, modes in {
	'ADC': 'imm:69 zp:65 zpx:75 abs:6D absx:7D absy:79 indx:61 indy:71',
	'AND': 'imm:29 zp:25 zpx:35 abs:2D absx:3D absy:39 indx:21 indy:31',
	'ASL': 'acc:0A zp:06 zpx:16 abs:0E absx:1E',
	'BCC': 'rel:90', 'BCS': 'rel:B0', 'BEQ': 'rel:F0', 'BMI': 'rel:30',
	'BNE': 'rel:D0', 'BPL': 'rel:10', 'BVC': 'rel:50', 'BVS': 'rel:70',
	'BIT': 'zp:24 abs:2C',
	'BRK': 'imp:00',
	'CLC': 'imp:18', 'CLD': 'imp:D8', 'CLI': 'imp:58', 'CLV': 'imp:B8',
	'CMP': 'imm:C9 zp:C5 zpx:D5 abs:CD absx:DD absy:D9 indx:C1 indy:D1',
	'CPX': 'imm:E0 zp:E4 abs:EC',
	'CPY': 'imm:C0 zp:C4 abs:CC',
	'DEC': 'zp:C6 zpx:D6 abs:CE absx:DE',
	'DEX': 'imp:CA', 'DEY': 'imp:88',
	'EOR': 'imm:49 zp:45 zpx:55 abs:4D absx:5D absy:59 indx:41 indy:51',
	'INC': 'zp:E6 zpx:F6 abs:EE absx:FE',
	'INX': 'imp:E8', 'INY': 'imp:C8',
	'JMP': 'abs:4C ind:6C',
	'JSR': 'abs:20',
	'LDA': 'imm:A9 zp:A5 zpx:B5 abs:AD absx:BD absy:B9 indx:A1 indy:B1',
	'LDX': 'imm:A2 zp:A6 zpy:B6 abs:AE absy:BE',
	'LDY': 'imm:A0 zp:A4 zpx:B4 abs:AC absx:BC',
	'LSR': 'acc:4A zp:46 zpx:56 abs:4E absx:5E',
	'NOP': 'imp:EA',
	'ORA': 'imm:09 zp:05 zpx:15 abs:0D absx:1D absy:19 indx:01 indy:11',
	'PHA': 'imp:48', 'PHP': 'imp:08', 'PLA': 'imp:68', 'PLP': 'imp:28',
	'ROL': 'acc:2A zp:26 zpx:36 abs:2E absx:3E',
	'ROR': 'acc:6A zp:66 zpx:76 abs:6E absx:7E',
	'RTI': 'imp:40', 'RTS': 'imp:60',
	'SBC': 'imm:E9 zp:E5 zpx:F5 abs:ED absx:FD absy:F9 indx:E1 indy:F1',
	'SEC': 'imp:38', 'SED': 'imp:F8', 'SEI': 'imp:78',
	'STA': 'zp:85 zpx:95 abs:8D absx:9D absy:99 indx:81 indy:91',
	'STX': 'zp:86 zpy:96 abs:8E',
	'STY': 'zp:84 zpx:94 abs:8C',
	'TAX': 'imp:AA', 'TAY': 'imp:A8', 'TSX': 'imp:BA', 'TXA': 'imp:8A',
	'TXS': 'imp:9A', 'TYA': 'imp:98',
}.items():
	for m in modes.split():
		mode, op = m.split(':')
		OPCODES[int(op, 16)] = (mnemo, mode)
MNEMONICS = {m for m, _ in OPCODES.values()}
LENGTH = {'imp': 1, 'acc': 1, 'imm': 2, 'zp': 2, 'zpx': 2, 'zpy': 2, 'indx': 2,
	'indy': 2, 'rel': 2, 'abs': 3, 'absx': 3, 'absy': 3, 'ind': 3}
FORMAT = {'imp': '', 'acc': '', 'imm': '#$%02X', 'zp': '$%02X', 'zpx': '$%02X,X',
	'zpy': '$%02X,Y', 'indx': '($%02X,X)', 'indy': '($%02X),Y', 'rel': '$%04X',
	'abs': '$%04X', 'absx': '$%04X,X', 'absy': '$%04X,Y', 'ind': '($%04X)'}


def disassemble(rom, addr):
	mnemo, mode = OPCODES[rom[addr]]
	n = LENGTH[mode]
	if mode == 'rel':
		d = rom[addr + 1]
		value = (addr + 2 + (d - 256 if d >= 128 else d)) & 0xffff
	elif n == 2:
		value = rom[addr + 1]
	elif n == 3:
		value = rom[addr + 1] | rom[addr + 2] << 8
	text = mnemo + (' ' + FORMAT[mode] % value if FORMAT[mode] else '')
	return text, n


def load_obj(path):
	"""MOS Technology hex records as written by cbm6502asm -> {addr: byte}"""
	mem = {}
	for line in open(path):
		line = line.strip()
		if not line.startswith(';'):
			continue
		n = int(line[1:3], 16)
		if n == 0:
			break
		addr = int(line[3:7], 16)
		for i, b in enumerate(bytes.fromhex(line[7:7 + 2 * n])):
			mem[addr + i] = b
	return mem


def expand_source(dirname, main):
	"""All source lines in assembly order: (file, text). .include is followed recursively."""
	result = []

	def include(name):
		path = os.path.join(dirname, name if name.endswith('.src') else name + '.src')
		for text in open(path, encoding='ascii').read().split('\n')[:-1]:
			result.append((os.path.basename(path)[:-4], text))
			m = re.match(r'^\s*\.include\s+(\S+)', text, re.I)
			if m:
				include(m.group(1).lower())
	include(main)
	return result


HEADER = '''\
- Fully Commented Commodore Plus/4 BASIC & KERNAL ROM Disassembly (English, "CBM")
-
- The comments have been taken from
-    The original TED (C16, C116, Plus/4) BASIC 3.5, KERNAL and
-    character ROM source by Commodore:
-    BASIC 318006-01 ($8000-$BFFF, plus $C000-$CDC3 and $FF49-$FF4B)
-    KERNAL 318004-05 (PAL version) ($CE00-$FFFF)
-    https://github.com/mist64/cbmsrc (BASIC_TED, KERNAL_TED_05, CHARSET_TED)
-
- The comments here are a complete copy of the original source code,
- lined up with the version in the Plus/4 ROMs. This way, even all
- variable names are intact. ".include" directives are followed by
- a ".LIB" heading naming the included file. Bytes that are not covered
- by any source line (unused space filled with $FF, the I/O area
- $FD00-$FF3F, which reads as $00 in the ROM images) are listed without
- comments.
-
- The bytes and the disassembly are taken from the ROMs. The ROMs differ
- from what the source assembles to in these places:
-    $8C81, $AD40, $FF7F: checksum bytes; the source has $FF at $8C81 and
-                         a NOP at $AD40, $FF7F is not covered by the source
-    $BFB6-$BFB9: the ROM has ADC #$00 / AND #$0F, the source has these
-                 two instructions swapped ("fix 15mar84")
-    $DE0A, $F6D7, $F6EA, $F6EE, $F700, $FA32, $FA7E, $FA82, $FACC, $FAD4:
-                 the source has lower case character constants like
-                 'a, which assemble to $61 etc., the ROM has $41 etc.
-
- Converted and formatted by Claude (Anthropic)
-
- Corrections (formatting, lining up) welcome at:
- https://github.com/mist64/c64ref
-
------------------------------------------------------------
-
# This plain text file is formatted so that it can be automatically
# parsed in order to create cross-references etc.
# * Lines starting with "-" is top-level information. The first line
#   is the title. Lines starting with "--" are separators.
# * Lines starting with "#" are internal comments.
# * Lines starting with ".," indicate code to be disassembled.
# * Lines starting with ".:" indicate bytes to be dumped.
# * Comments start at the 33rd column.
# * 32 leading spaces and ".LIB" indicate a heading.
# * Otherwise, 32 leading spaces indicate an overflow comment.
# The encoding is UTF-8.

'''


LISTING_HEADER = re.compile(r'Commodore 6502ASM V\d.*Page ')


def parse_listing(path):
	"""cbm6502asm listing -> {sequence number: address of the line or None if it emits nothing}"""
	result = {}
	lines = open(path, encoding='ascii').read().split('\n')
	i = 0
	while i < len(lines):
		line = lines[i].lstrip('\f')
		i += 1
		if LISTING_HEADER.search(line):
			i += 1  # subtitle and file name
			continue
		if len(line) < 30 or not line[24:29].strip().isdigit():
			continue
		if line[0:5].strip():
			sys.exit(f'{path}: assembly error: {line}')
		addr, code, seq = line[5:9].strip(), line[12:24].strip(), int(line[24:29])
		emits = addr != '' and code != '' and not code.startswith('=')
		result[seq] = int(addr, 16) if emits else None
		if line[32:].strip().lower() == '.end':
			break
	return result


def op_field(text):
	"""The mnemonic or directive of a source line (lower case), or None."""
	code = text.split(';', 1)[0]
	tokens = code.split()
	if not tokens:
		return None
	if code[0] not in ' \t' and len(tokens) > 1:
		return tokens[1].lower()  # label in column 1
	if code[0] not in ' \t':
		return None  # label only
	return tokens[0].lower()


def chunks_of(dirname, main, rom):
	"""Split one program into runs of contiguous ROM addresses.

	Returns a list of [start, end, lines]; lines are (kind, addr, length, text)
	with kind 'emit' or 'text'.  Source lines that emit nothing are attached
	to the code that follows them, except for trailing lines of the same
	source file before the next "*=", which stay with the code before them."""
	source = expand_source(dirname, main)
	listing = parse_listing(os.path.join(dirname, '_tmp_lst.lst'))
	mem = load_obj(os.path.join(dirname, '_tmp_obj.obj'))
	last_seq = max(listing)

	items = [('text', None, main[:-4], '.LIB   ' + main[:-4])]  # (kind, addr, file, text)
	previous_file = None
	for seq, (file, text) in enumerate(source[:last_seq], 1):
		if file != previous_file and previous_file is not None and \
				re.match(r'^\s*\.include\s+' + file + r'\s*$', source[seq - 2][1], re.I):
			items.append(('text', None, file, '.LIB   ' + file))
		previous_file = file
		addr = listing.get(seq)  # .page and .space lines are not listed
		items.append(('emit' if addr is not None else 'text', addr, file, text.expandtabs(8).rstrip()))

	emitted = [it for it in items if it[0] == 'emit']
	lengths = {}
	for i, it in enumerate(emitted):
		a = it[1]
		next_addr = emitted[i + 1][1] if i + 1 < len(emitted) else 0x10000
		n = 0
		while a + n in mem and (a + n < next_addr or next_addr <= a):
			n += 1
		lengths[a] = n
	covered = sum(lengths.values())
	if covered != len(mem):
		sys.exit(f'{dirname}: lines cover {covered} bytes, object file has {len(mem)}')

	chunks = []
	pending = []
	end = None
	for it in items:
		kind, addr, file, text = it
		if kind == 'text':
			pending.append(it)
			continue
		if end is None or addr != end:
			if chunks:
				# trailing lines of the previous chunk's file stay with it
				last_file = chunks[-1][3]
				k = 0
				while k < len(pending) and pending[k][2] == last_file and \
						not re.match(r'^\s*\*\s*=', pending[k][3]):
					k += 1
				chunks[-1][2].extend(('text', None, 0, p[3]) for p in pending[:k])
				pending = pending[k:]
			chunks.append([addr, None, [], file])
		chunks[-1][2].extend(('text', None, 0, p[3]) for p in pending)
		pending = []
		chunks[-1][2].append(('emit', addr, lengths[addr], text))
		chunks[-1][3] = file
		end = addr + lengths[addr]
		chunks[-1][1] = end - 1
	chunks[-1][2].extend(('text', None, 0, p[3]) for p in pending)
	return [c[:3] for c in chunks]


def data_lines(rom, addr, length, text):
	out = []
	for i in range(0, length, 8):
		a = addr + i
		left = '.:%04X ' % a + ' '.join('%02X' % rom[x] for x in range(a, min(addr + length, a + 8)))
		out.append((left.ljust(32) + (text if i == 0 else '')).rstrip())
	return out


def main():
	build, basic_rom, kernal_rom = sys.argv[1:4]
	rom = bytes(0x8000) + open(basic_rom, 'rb').read() + open(kernal_rom, 'rb').read()
	assert len(rom) == 0x10000

	chunks = []
	for dirname, main_file in [('BASIC_TED', 'basic.src'), ('KERNAL_TED_05', 'kernal.src'), ('CHARSET_TED', 'charrom.src')]:
		chunks += chunks_of(os.path.join(build, dirname), main_file, rom)
	chunks.sort(key=lambda c: c[0])

	out = []
	pc = 0x8000
	mismatches = []
	for start, end, lines in chunks + [[0x10000, None, []]]:
		if start < pc:
			sys.exit('overlapping chunks at $%04X' % start)
		if start > pc:  # not covered by any source: fill bytes
			out += data_lines(rom, pc, start - pc, '')
		for kind, addr, length, text in lines:
			if kind == 'text':
				out.append((' ' * 32 + text).rstrip() if text else '')
				continue
			op = op_field(text)
			if op is not None and op.upper() in MNEMONICS:
				dis, n = disassemble(rom, addr) if rom[addr] in OPCODES else ('???', 0)
				if n != length or dis.split()[0] != op.upper():
					mismatches.append('$%04X: ROM %s, source %s' % (addr, dis, text.strip()))
				if n != length:  # the ROM does not have this instruction here: dump the bytes
					out += data_lines(rom, addr, length, text)
					continue
				left = '.,%04X ' % addr + ' '.join('%02X' % rom[addr + i] for i in range(n)).ljust(9) + dis
				out.append(left.ljust(32) + text)
			elif length == 0:
				sys.exit('empty line at $%04X' % addr)
			else:
				out += data_lines(rom, addr, length, text)
		if end is not None:
			pc = end + 1
	for m in mismatches:
		print('mnemonic mismatch ' + m, file=sys.stderr)
	sys.stdout.write(HEADER)
	for line in out:
		print(line)


main()
