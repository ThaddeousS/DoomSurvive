"""Where the tool scripts live: tools/ (shared modules: pngio, sprite_dirs, comfy, props3d, check_assets ...) and one
folder per kind of script, by its file name's prefix (FOLDERS): tools/make/ (make_*.py), tools/build/ (build_*.py),
tools/import/ (import_*.py), tools/generate/ (gen_*.py), tools/redraw/ (redraw_*.py), tools/props/ (props_*.py),
tools/clean/ (clean_*.py). Importing it puts tools/ and all of them on sys.path, so a script in any of them imports
the others by plain name (import make_zombies, import build_canyon, import import_seated_marine, from gen_textures import resize).

A script in any subfolder starts with
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import toolpaths
and takes the repository's folder from toolpaths.ROOT. script(name) = the path of a tool script by its file name.
"""

import os
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)

FOLDERS = {
    'make_': 'make',
    'build_': 'build',
    'import_': 'import',
    'gen_': 'generate',
    'redraw_': 'redraw',
    'props_': 'props',
    'clean_': 'clean',
}

MAKE = os.path.join(TOOLS, FOLDERS['make_'])
BUILD = os.path.join(TOOLS, FOLDERS['build_'])
IMPORT = os.path.join(TOOLS, FOLDERS['import_'])
GENERATE = os.path.join(TOOLS, FOLDERS['gen_'])
REDRAW = os.path.join(TOOLS, FOLDERS['redraw_'])
PROPS = os.path.join(TOOLS, FOLDERS['props_'])
CLEAN = os.path.join(TOOLS, FOLDERS['clean_'])


def _ensure_path(path):
    """Adds a folder to sys.path once, after sys.path[0] (the running script's own folder stays first)."""
    if path not in sys.path:
        sys.path.insert(1, path)


_ensure_path(TOOLS)
for folder in FOLDERS.values():
    _ensure_path(os.path.join(TOOLS, folder))


def script(name):
    """The absolute path of a tool script: prefix_* in the corresponding folder, the rest in tools/."""
    for prefix, folder in FOLDERS.items():
        if name.startswith(prefix):
            return os.path.join(TOOLS, folder, name)
    return os.path.join(TOOLS, name)
