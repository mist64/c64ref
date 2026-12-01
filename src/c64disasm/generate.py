#!/usr/bin/env python3

import bisect, html, re, os

filenames = [
	"c64disasm_ms.txt;c64disasm_cbm.txt",
	"c64disasm_insider.txt",
	"c64disasm_en.txt",
	"c64disasm_de.txt",
	"c64disasm_mn.txt",
	"c64disasm_sc.txt",
	"c64disasm_mm.txt"
]
names = [
	"Microsoft/Commodore Source",
	"Florian M&uuml;ller [German]",
	"Lee Davison",
	"Baloui et al. [German]",
	"Magnus Nyman [KERNAL only]",
	"Bob Sander-Cederlof [BASIC only]",
	"Marko M&auml;kel&auml;"
]
links = [
	"https://github.com/mist64/cbmsrc",
	"https://archive.org/details/c-64-fur-insider",
	"https://github.com/Project-64/reloaded/blob/master/c64/firmware/C64LD11.S",
	"https://www.pagetable.com/?p=1015",
	"https://www.telecomm.at/documents/Jiffydos_Romlisting.doc",
	"https://www.pagetable.com/?p=728",
	"https://github.com/Project-64/reloaded/blob/master/c64/C64DIS11.TXT"
]
descriptions = [
	"The original M6502 BASIC source by Microsoft (KIM-1 version, lots of comments by the original authors)<br>and the original C64 KERNAL source by Commodore (lots of comments by the original authors)",
	"<i>C 64 f&uuml;r Insider</i> by Florian M&uuml;ller (Markt &amp; Technik, 1988)",
	"<i>The almost completely commented C64 ROM disassembly V1.01</i> by Lee Davison. Some minor corrections have been made.",
	"<i>Das neue Commodore-64-intern-Buch</i> by Baloui, Br&uuml;ckmann, Englisch, Felt, Gelfand, Gerits and Krsnik (Data Becker, 1990), ISBN 3890113079. Some minor corrections have been made.",
	"<i>JIFFYDOS version 6.01/version 6.02</i> by Magnus Nyman (Harlekin/FairLight).",
	"<i>S-C DocuMentor for Applesoft</i> by Bob Sander-Cederlof, on the version of Microsoft BASIC that shipped with the Apple II; adapted.",
	"<i>Commodore 64 BASIC/KERNAL ROM Disassembly Version 1.0 (June 1994)</i> by Marko M&auml;kel&auml;."
]

def cross_reference(string, symbols, rom_ranges, mem_path, uppercase_anchors, mem_below=0x0400, mem_extra=(), rows=None):
	# rows: the sorted row addresses; an address inside an instruction or a data
	# row links to that row
	# one pass over the text, so that "$FF" cannot also hit the start of "$FF48"
	def link(m):
		hex_number = m.group(0)
		dec_number = int(hex_number[1:], 16)
		if mem_path is not None and (dec_number < mem_below or any(start <= dec_number <= end for start, end in mem_extra)):
			return "<a href=\"" + mem_path + "#" + '{:04X}'.format(dec_number) + "\">" + hex_number + "</a>"
		if any(start <= dec_number <= end for start, end in rom_ranges):
			anchor = '{:04X}'.format(dec_number) if uppercase_anchors else hex_number[1:]
			if rows:
				k = bisect.bisect_right(rows, dec_number) - 1
				if k >= 0 and rows[k] != dec_number:
					anchor = '{:04X}'.format(rows[k])   # the row ids are uppercase
			return "<a href=\"#" + anchor + "\">" + hex_number + "</a>"
		return hex_number
	string = re.sub(r'(?<!#)\$[0-9A-Fa-f][0-9A-Fa-f]+', link, string)

	for symbol in symbols:
		string = re.sub('\\b' + symbol + '\\b', '<a href="' + mem_path + '#' + symbol + '">' + symbol + '</a>', string)

	return string

def read_symbols(filename):
	symbols = []
	symbol_lines = [line.rstrip() for line in open(filename)]
	for line in symbol_lines:
		if line.startswith('#') or line.startswith('-'):
			continue
		symbol = line[13:19].rstrip()
		if symbol != '':
			symbols.append(symbol)
	return set(symbols)

# Print the HTML page that shows several commentaries side by side.
# filenames, names, links, descriptions: one entry per commentary column;
#     a filename can be several files separated by ";"
# asm_donor_index: the commentary whose disassembly is shown in the left column
# rom_ranges: (start, end) address ranges that link to rows of this page
# mem_path: the memory map page that addresses below mem_below (and in mem_extra) and symbols link to, or None
# symbols: names that link to the memory map
# storage_prefix: key prefix for the settings kept in the browser's local storage
# title: the page title (the top-level generate.py replaces it)
# skip_preamble: drop the lines before the first address line of each file
# uppercase_anchors: link "$abcd" to "#ABCD" (the row ids) instead of "#abcd"
# hidden: indexes of the columns that start switched off (the visitor can turn them on)
# fit_columns: widen each commentary column to fit 99.9% of its comment lines,
#     so that preformatted lines (source code) do not run into the next
#     column; the rare longer line wraps inside the column
def generate(filenames, names, links, descriptions, asm_donor_index, rom_ranges,
		mem_path, symbols, storage_prefix, title, skip_preamble=True, uppercase_anchors=True,
		mem_below=0x0400, fit_columns=False, mem_extra=(), hidden=()):

	data = []
	linenumber = []
	address = []
	for filename in filenames:
		d = []
		for f in filename.split(";"):
			d += [line.rstrip() for line in open(f)]
		data.append(d)
		linenumber.append(0)
		address.append(0)
	files = len(filenames)

	# the address each line belongs to: an address line its own; a comment
	# line the address before it (an overflow comment), unless it is part of
	# a block that leads into the next address line (after a blank line, or
	# starting with a heading), which goes with that next address, so that a
	# routine's heading opens its own row in every column
	owner = []
	for d in data:
		own = [None] * len(d)
		prev = 0
		leading = False
		for n, line in enumerate(d):
			if line.startswith('.'):
				prev = int(line[2:6], 16)
				leading = False
				own[n] = prev
				continue
			c = line[32:].lstrip()
			if line.strip() == '' or c.startswith(('***', '.LIB', 'SUBTTL', '.page', ';***', ';---')):
				leading = True
			own[n] = None if leading else prev
		nxt = None
		for n in range(len(d) - 1, -1, -1):
			if d[n].startswith('.'):
				nxt = own[n]
			elif own[n] is None:
				own[n] = nxt if nxt is not None else prev
		owner.append(own)

	asmaddress = 0
	asmlinenumber = 0
	rows = sorted({int(l[2:6], 16) for l in data[asm_donor_index] if l.startswith('.')})   # the row anchors

	for i in range(0, files):
		while skip_preamble:
			line = data[i][linenumber[i]]
			if len(line) > 0 and line[0] == '.':
				break
			linenumber[i] = linenumber[i] + 1


	print('<!DOCTYPE html>')
	print('<html lang="en-US">')
	print('<head>')
	print('<meta http-equiv="Content-type" content="text/html; charset=utf-8">')
	print('<title>' + title + '</title>')
	print('')

	print('<script>')
	print('const pageConfiguration = {')
	print('    storage_prefix: "' + storage_prefix + '",')
	print('    number_of_entries:' + str(len(filenames)) + ',')
	print('    hidden_by_default: ' + str(list(hidden)) + ',')
	print('    number_of_header_columns: 1,')
	print('    has_decimal_column: false,')
	print('    decimal_column: 2') # 0 1 2
	print('};')
	print('</script>')
	print('<script src="../commentaries.js"></script>')
	print('')

	print('<link rel="stylesheet" href="../style.css">')
	print('<link rel="stylesheet" href="../commentaries.css">')

	print('<style>')
	print('')
	print('h3 {')
	print('    font-family: serif;')
	print('}')

	print('.com {')
	print('    white-space: pre;')
	print('}')

	print('table.disassembly_table td,')
	print('table.disassembly_table th {')
	print('    font-family: monospace;')
	print('}')
	print('')

	for css_name, width, left in [("left_column", 18, 0)]:

		print(f'table.disassembly_table th.{css_name}' + '{')
		print(f'	left: {left}em;')
		print(f'	width: {width}em;')
		print(f'	min-width: {width}em;')
		print(f'	max-width: {width}em;')
		print( '}')
		print('')

	if fit_columns:
		# a column is as wide as 99.9% of its lines; the few longer ones
		# (a long .subttl, say) wrap instead of widening the whole column
		print('.com {')
		print('    white-space: pre-wrap;')
		print('}')
		for i in range(0, files):
			lengths = sorted(len(line[32:].expandtabs(8)) for line in data[i]
				if line[:1] not in ('-', '#'))
			longest = lengths[int(len(lengths) * 0.999)] if lengths else 0
			n = i + 2 # nth-child: the disassembly column comes first
			print(f'table.disassembly_table>tbody>tr>td:nth-child({n}),')
			print(f'table.disassembly_table>tbody>tr>th.top_row:nth-child({n}) ' + '{')
			print(f'	min-width: max(30em, {longest + 1}ch);')
			print(f'	max-width: max(40em, {longest + 1}ch);')
			print('}')
			print('')

	print('</style>')
	print('</head>')

	print('<body>')
	print('<main>')
	print('<div>')

	print('<b>This allows you to view different commentaries side-by-side. You can enable/disable individual columns:</b><br><br>')
	print('<table class="checkbox_table">')
	for i in range(0, len(filenames)):
		print('<tr><td><input type="checkbox" id="checkbox_' + str(i) + '" checked onclick="hideCol(' + str(i) + ', document.getElementById(\'checkbox_' + str(i) + '\').checked);"></td><td style="white-space: nowrap;"><b><a href="' + links[i] + '">' + names[i] + '</a></b></td><td>' + descriptions[i] + '</td></tr>')
	print('</table>')

	print('<div class="disassembly_container">')
	print('<table id="disassembly_table" class="disassembly_table">')

	print('<tr>')
	print('<th class="left_column">Disassembly</th>')
	for i in range(0, files):
		print('<th class="top_row">' + names[i] + '</th>')
	print('</tr>')

	def column_lines(i, asmaddress, leading):
		"""the comment lines of column i up to the address asmaddress; with
		leading, only the lines in front of the column's next address line"""
		comments = []
		while True:
			if linenumber[i] >= len(data[i]):
				break

			line = data[i][linenumber[i]]

			# header and format notes, also after a blank line
			if line[:1] in ('-', '#'):
				linenumber[i] = linenumber[i] + 1
				continue

			if leading and line.startswith('.'):
				break
			address[i] = owner[i][linenumber[i]]
			if address[i] > asmaddress:
				break
			comment = line[32:]
			comment = html.escape(comment)

			comment = cross_reference(comment, symbols, rom_ranges, mem_path, uppercase_anchors, mem_below, mem_extra, rows)

			if comment.startswith('***') and not line.startswith('.'):   # on a code row, asterisks are text
				comment = '<h3>' + comment[3:] + '</h3>'
			elif comment.startswith('SUBTTL'):
				comment = '<h3>' + comment[6:] + '</h3>'
			elif comment.startswith('.LIB '):
				comment = '<h3>' + comment + '</h3>'
			else:
				scomment = comment.lstrip()

				if scomment.startswith(';'):
					comment = '<b>' + comment + '</b>'

				if len(comment) != 0:
					comment = '<span class="com">' + comment + '</span><br>'

			if len(comment) != 0:
				comments.append(comment)

			linenumber[i] = linenumber[i] + 1
		return comments

	def print_cell(comments):
		print('<td>')
		if len(comments):
			for comment in comments:
				print(comment)
		else:
			print('&nbsp;')
		print('</td>')

	count = 0
	while(True):
		count += 1
	#	if count > 80:
	#		break

		for i in range(0, files):
			if linenumber[i] >= len(data[i]):
				continue
			while len(data[i][linenumber[i]]) > 0 and (data[i][linenumber[i]][0] == '-' or data[i][linenumber[i]][0] == '#'):
				linenumber[i] = linenumber[i] + 1

		if asmlinenumber >= len(data[asm_donor_index]):
			break

		asm = data[asm_donor_index][asmlinenumber][0:32].rstrip()
		asmlinenumber = asmlinenumber + 1

		if len(asm) == 0:
			continue
		if asm[0] == '#' or asm[0] == '-':
			continue

		has_address = False
		if asm[0] == '.':
			hexaddress = asm[2:6]
			asmaddress = int(hexaddress, 16)
			has_address = True

		asm = cross_reference(asm, [], rom_ranges, mem_path, uppercase_anchors, mem_below, mem_extra, rows)

		# the lines in front of the address line (preamble, headings, block
		# comments) get a row of their own, so that the instruction is level
		# with its own comment in every column
		cells = [column_lines(i, asmaddress, has_address) for i in range(0, files)] if has_address else None
		if cells and any(cells):
			print('<tr>')
			print('<th class="left_column">')
			print('<a id="' + hexaddress + '"></a>')
			print('</th>')
			for comments in cells:
				print_cell(comments)
			print('</tr>')
			anchor = False
		else:
			anchor = has_address

		print('<tr>')
		print('<th class="left_column">')
		if anchor:
			print('<a id="' + hexaddress + '"></a>')
		print('<span class="com">' + asm + '</span></th>')

		for i in range(0, files):
			print_cell(column_lines(i, asmaddress, False))
		print('</tr>')

	print('</table>')
	print('</div>')

	print('</div>')
	print('</main>')
	print('</body>')
	print('</html>')

if __name__ == '__main__':
	generate(filenames, names, links, descriptions,
		asm_donor_index=1,
		rom_ranges=[(0xa000, 0xbfff), (0xe000, 0xffff)],
		mem_path='../c64mem/',
		symbols=read_symbols('../c64mem/c64mem_src.txt'),
		storage_prefix='com.pagetable.c64disasm.',
		title='BASIC & KERNAL ROM Disassembly | Ultimate C64 Reference')
