#!/usr/bin/env python3

import os, sys

sys.dont_write_bytecode = True # no __pycache__ in the source tree
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'c64disasm'))
from generate import generate

filenames = [
	"plus4disasm_cbm.txt",
	"plus4disasm_rupprecht.txt",
	"plus4disasm_spitzner.txt",
	"plus4disasm_gerrard.txt",
	"plus4disasm_erdos.txt",
	"plus4disasm_toth.txt",
]
names = [
	"Commodore Source",
	"Dr. Rupprecht [German]",
	"C. Q. Spitzner [German]",
	"Gerrard & Bergin",
	"Iván Erdős [Hungarian]",
	"Viktor Tóth [Hungarian]",
]
links = [
	"https://github.com/mist64/cbmsrc",
	"https://github.com/mist64/c64ref/blob/main/src/plus4disasm/plus4disasm_rupprecht.txt",
	"https://archive.org/details/c16_c116_und_plus4_rom-listing",
	"https://plus4world.powweb.com/pubs/the_complete_commodore_16_rom_disassembly/",
	"https://archive.org/details/commodore_rom_lista_c-16_plus4_c-1161986",
	"https://plus4world.com/publications/A_Commodore_16-os_Belso_Felepitese",
]
descriptions = [
	"The original BASIC 3.5 and KERNAL source by Commodore (original comments)",
	"<i>COMMODORE plus/4 ROM-LISTING</i> by Dr. Rupprecht (Commodore Sachbuchreihe Band 6, 1984)",
	"<i>C16, C116 und Plus/4 ROM-Listing</i> by C. Q. Spitzner (Markt &amp; Technik, 1987); based on Rupprecht's listing",
	"<i>The Complete Commodore 16 ROM Disassembly</i> by Peter Gerrard and Kevin Bergin (Duckworth, 1985)",
	"<i>Commodore ROM lista Plus 4, C-16, C-116</i> by Erdős Iván (LSI, Budapest, 1986); an adaptation of Rupprecht's listing",
	"<i>A Commodore 16-os belső felépítése</i> by Tóth Viktor (Novotrade, Budapest, 1986)",
]

generate(filenames, names, links, descriptions,
	asm_donor_index=0,
	rom_ranges=[(0x8000, 0xfcff), (0xff40, 0xffff)], # $FD00-$FF3F is I/O
	mem_path=None, # no Plus/4 memory map yet
	mem_below=0,
	symbols=[],
	storage_prefix='com.pagetable.plus4disasm.',
	title='BASIC & KERNAL ROM Disassembly | Ultimate Commodore Reference',
	skip_preamble=False,
	uppercase_anchors=True,
	fit_columns=True,
	hidden=[3]) # Gerrard & Bergin: headings and dumps only, no comments
