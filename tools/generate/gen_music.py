"""Music from text in the local ComfyUI (ACE-Step 1.5: MIT, its text encoders Apache 2.0; output usable commercially).

  python tools/generate/gen_music.py "dark ambient, low drones, distant metallic hits, tense" --seconds 90 --out references/music/night.flac
  python tools/generate/gen_music.py "..." --lyrics lyrics.txt          lines with [verse] / [chorus] markers (default: instrumental)
  python tools/generate/gen_music.py "..." --takes 4                     four seeds: <out>_1.flac ... (pick the best)
  python tools/generate/gen_music.py --export tools/workflows/text_to_music_api.json   the graph, for ComfyUI's UI (drag it in)

Other options: --bpm 120, --key "E minor", --meter 4, --seed 1, --steps 8, --language en, --no-lm (skip the LM's song plan:
faster, weaker). Writes FLAC (the engine plays FLAC / OGG as music). Needs ComfyUI running with the files in
comfy.MUSIC_MODELS; don't run it while TRELLIS.2 is working (video memory).
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (the other tool folders on the path too)
import comfy  # noqa: E402
from sprite_dirs import ROOT  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("tags", nargs="?", default="", help="the style: genre, instruments, mood")
    ap.add_argument("--lyrics", help="a text file of lyrics (default: instrumental)")
    ap.add_argument("--seconds", type=float, default=60)
    ap.add_argument("--bpm", type=int, default=120)
    ap.add_argument("--key", default="E minor")
    ap.add_argument("--meter", type=int, default=4, choices=(2, 3, 4, 6))
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--steps", type=int, default=8)
    ap.add_argument("--language", default="en")
    ap.add_argument("--no-lm", action="store_true")
    ap.add_argument("--takes", type=int, default=1)
    ap.add_argument("--out", default=os.path.join(ROOT, "references", "music", "music.flac"))
    ap.add_argument("--export", help="write the graph (API format) here instead of running it")
    a = ap.parse_args()
    lyrics = open(a.lyrics, encoding="utf-8").read() if a.lyrics else ""
    opts = dict(lyrics=lyrics, seconds=a.seconds, bpm=a.bpm, key=a.key, meter=a.meter, steps=a.steps, language=a.language,
                lm=not a.no_lm)
    if a.export:
        g = comfy.music_graph(a.tags or "dark ambient, low drones, tense", seed=a.seed, **opts)
        os.makedirs(os.path.dirname(os.path.abspath(a.export)), exist_ok=True)
        json.dump(g, open(a.export, "w", encoding="utf-8"), indent=1)
        print("wrote", a.export)
        return
    if not a.tags:
        ap.error("say what music to make")
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    stem, ext = os.path.splitext(a.out)
    for k in range(a.takes):
        out = a.out if a.takes == 1 else "%s_%d%s" % (stem, k + 1, ext or ".flac")
        t = time.time()
        open(out, "wb").write(comfy.music(a.tags, seed=a.seed + k, **opts))
        print("wrote %s (%d s)" % (out, time.time() - t), flush=True)


if __name__ == "__main__":
    main()
