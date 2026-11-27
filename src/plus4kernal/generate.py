#!/usr/bin/env python3

# The Plus/4 KERNAL API: the calls of the TED machines (C16, C116, Plus/4),
# from the sources in ../kernal (see OWN_SOURCES there).

import os, sys

sys.dont_write_bytecode = True # no __pycache__ in the source tree
KERNAL = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'kernal')
sys.path.insert(0, KERNAL)
os.chdir(KERNAL) # the source files are read from there
from generate import generate

generate('plus4')
