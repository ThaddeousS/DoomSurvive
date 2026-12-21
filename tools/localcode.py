"""Text to code with a local model, for when Claude is unavailable (weekly limit or usage credits used up).

  python tools/localcode.py "write a ZScript actor that ..." [-f FILE ...] [--out FILE] [--project] [--think]
  python tools/localcode.py -f zscript/survival/actors/npc/npc.zs "explain SurvNPC.LeftEarly"
  echo "prompt" | python tools/localcode.py -
  python tools/localcode.py --export tools/workflows/text_to_code_api.json      the graph, for ComfyUI's UI (drag it in)
  python tools/localcode.py --edit "make the seated marine say a line when the player walks off" [-f FILE ...] [--check]

Runs Qwen3.5-9B (int8, Apache 2.0) in the local ComfyUI (tools/comfy.py text(): its core Generate Text node; ComfyUI must
be running, COMFY_URL, default http://127.0.0.1:8188). Nothing switches over by itself: Claude Code can't tell that the
limit is reached, so run this yourself then. Without --edit it only answers: it reads the files given with -f and writes only --out.

  -f FILE        include a file as context (repeatable; each cut to --max-file characters)
  --project      also include the start of CLAUDE.md (the project's layout and rules), cut to --max-file
  --out FILE     write the answer's code (its fenced blocks, joined) to FILE; the whole answer still prints
  --think        let the model reason first (slower; only the answer is printed)
  --tokens N     longest answer (default 4096); --temperature T (default 0.7, with --think 1.0; 0 = greedy); --seed N

Edit mode (--edit): the model changes the project's files itself, in steps. It starts with the request, the files given
with -f and the list of the project's text files; each step it may ask to READ a file, SEARCH the project's text files
(a regular expression) or LIST a folder, and the script answers (at most --steps steps). Then it writes its changes as
search / replace blocks (a file, its exact old text, the new text; an empty old text = a new file). The script checks that
every old text is found exactly once (no: the model is told why and tries again, --retries times), shows the changes as a
diff and asks before writing anything (--yes: don't ask). It only reads and writes text files inside the project, never
deletes a file and runs no command, except with --check: after writing, UZDoom's compile check (-norun) runs, and errors
in zscript/ go back to the model for one more round of fixes (asked about the same way). Undo with git restore.
  --steps N      READ / SEARCH / LIST rounds before it must edit (default 6)
  --yes          write without asking; --dry: show the diff, write nothing; --verbose: print the model's raw replies
  --budget N     characters of conversation kept (default 90000, ~25k tokens: what a 12 GB card runs well); older
                 READ results are dropped first when it grows past that
Pure stdlib. The model is ComfyUI's models/text_encoders/qwen3.5_9b_int8_convrot.safetensors (Comfy-Org/Qwen3.5).
"""
import argparse
import difflib
import fnmatch
import json
import os
import re
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comfy  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# engine facts the model gets wrong by itself (it guessed 60 tics a second; it doesn't know ZScript well, so: copy the project)
FACTS = ("Engine facts: UZDoom runs at 35 tics per second (1 s = 35 tics). ZScript identifiers are case-insensitive. Game "
         "state changes go through netevents (EventHandler.SendNetworkEvent -> SurvEvents.NetworkProcess); menus and HUD "
         "only read. Our classes start with Surv. You don't know ZScript's API well: use only functions and fields you have "
         "seen in this project's files, and READ or SEARCH for an example before using one. "
         "Tool scripts: a new Python script is named by its kind's prefix and goes in that kind's folder under tools/ "
         "(tools/toolpaths.py FOLDERS: make_ -> tools/make/, build_ -> tools/build/, import_ -> tools/import/, gen_ -> "
         "tools/generate/, redraw_ -> tools/redraw/, props_ -> tools/props/, clean_ -> tools/clean/); only a shared module "
         "with no prefix stays in tools/ itself. A script in a subfolder starts with sys.path.insert(0, "
         "os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) then import toolpaths, takes ROOT = toolpaths.ROOT, "
         "and imports other tool modules by plain name.")
SYSTEM = ("You are an expert programmer helping on a game made for the UZDoom engine (ZScript, plus Python tools that "
          "generate maps and assets). Answer with complete, working code in fenced code blocks with the language named, "
          "then at most a few short notes. Follow the style and names of any code you are shown. If something needed is "
          "missing, say what you assumed. " + FACTS)


def context(paths, project, limit):
    parts = []
    if project:
        paths = [os.path.join(ROOT, "CLAUDE.md")] + list(paths)
    for p in paths:
        with open(p, encoding="utf-8", errors="replace") as f:
            body = f.read()
        cut = "" if len(body) <= limit else "\n... (cut at %d of %d characters)" % (limit, len(body))
        parts.append("File %s:\n```\n%s%s\n```" % (os.path.relpath(p, ROOT) if p.startswith(ROOT) else p, body[:limit], cut))
    return "\n\n".join(parts)


def code_blocks(answer):
    return [m.group(1) for m in re.finditer(r"```[^\n]*\n(.*?)```", answer, re.S)]


def main():
    ap = argparse.ArgumentParser(description="Text to code with the local model in ComfyUI.")
    ap.add_argument("prompt", nargs="?", help="the request; - = read it from stdin")
    ap.add_argument("-f", "--file", action="append", default=[], help="a file to include as context")
    ap.add_argument("--project", action="store_true", help="include the start of CLAUDE.md")
    ap.add_argument("--max-file", type=int, default=24000, help="characters kept per file")
    ap.add_argument("--out", help="write the answer's code blocks here")
    ap.add_argument("--think", action="store_true")
    ap.add_argument("--tokens", type=int, default=4096)
    ap.add_argument("--temperature", type=float, default=None, help="default 0.7, with --think 1.0")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--system", default=SYSTEM)
    ap.add_argument("--export", help="write the graph (API format) here instead of running it")
    ap.add_argument("--edit", action="store_true", help="let the model read the project and change its files")
    ap.add_argument("--steps", type=int, default=6, help="edit mode: READ / SEARCH / LIST rounds")
    ap.add_argument("--retries", type=int, default=2, help="edit mode: tries after edits that don't apply")
    ap.add_argument("--yes", action="store_true", help="edit mode: write without asking")
    ap.add_argument("--dry", action="store_true", help="edit mode: show the diff, write nothing")
    ap.add_argument("--check", action="store_true", help="edit mode: run UZDoom's compile check after writing")
    ap.add_argument("--verbose", action="store_true", help="edit mode: print the model's raw replies")
    ap.add_argument("--budget", type=int, default=90000, help="edit mode: characters of conversation kept")
    a = ap.parse_args()

    request = sys.stdin.read() if a.prompt == "-" else (a.prompt or "")
    if not request and not a.export:
        ap.error("give a prompt (or - to read it from stdin)")
    files = context(a.file, a.project, a.max_file)
    prompt = (files + "\n\n" + request) if files else request
    options = dict(system=a.system, max_tokens=a.tokens,
                   temperature=a.temperature if a.temperature is not None else (1.0 if a.think else 0.7), seed=a.seed, thinking=a.think)
    if a.export:
        os.makedirs(os.path.dirname(os.path.abspath(a.export)), exist_ok=True)
        json.dump(comfy.text_graph(prompt or "Write a hello world in Python.", **options),
                  open(a.export, "w", encoding="utf-8"), indent=1)
        print("wrote", a.export)
        return

    if a.edit:
        edit_mode(a, request, options)
        return

    start = time.time()
    answer = comfy.text(prompt, **options)
    answer = answer.split("</think>")[-1].lstrip()      # Generate Text's first output is the answer alone: a safety net
    print(answer)
    print("\n[local model, %.0f s]" % (time.time() - start), file=sys.stderr)
    if a.out:
        blocks = code_blocks(answer)
        with open(a.out, "w", encoding="utf-8", newline="") as f:
            f.write("\n".join(blocks) if blocks else answer)
        print("[wrote %s: %s]" % (a.out, "%d code block(s)" % len(blocks) if blocks else "no code block, the whole answer"),
              file=sys.stderr)


# --- edit mode -------------------------------------------------------------------------------------------------------
TEXT_EXT = (".zs", ".txt", ".py", ".md", ".json", ".cs", ".ps1", ".fp", ".ini", ".cfg")
SKIP_DIRS = ("references", "dist", ".git", "__pycache__", "sprites", "textures", "meshes", "materials", "sounds", "music",
             "graphics", "fonts", "maps")
UZDOOM = os.environ.get("UZDOOM", "D:/UZDoom/uzdoom.exe")
IWAD = os.environ.get("FREEDOOM_WAD", "D:/Freedoom/freedoom2.wad")

EDIT_SYSTEM = """You are an expert programmer changing the files of a game project for the UZDoom engine (ZScript in
zscript/, data text files, Python tools in tools/). You can't open files yourself: you work in steps, and each of your
replies is EITHER requests OR edits.

Requests: one or more lines, each exactly one of
READ <path>              the whole file
SEARCH <regex> [<glob>]  lines matching a Python regular expression in the project's text files (glob e.g. *.zs)
LIST <folder>            the files in a folder
Ask for what you need, then wait for the results. Read every file you will change before changing it.

Edits: when you know enough, reply with edit blocks only, in exactly this form (no code fences around them):
FILE: <path>
<<<<<<< OLD
<the exact current text to replace, copied character for character from the file, a few whole lines,
 enough to be found exactly once>
=======
<the new text>
>>>>>>> NEW
Several blocks may follow each other, also several for one file. To make a new file, leave the OLD part empty. Change
only what the request needs, keep the file's style, indentation (tabs in .zs files) and names. After the blocks you may
add up to three short lines of notes starting with NOTE:.

""" + FACTS

# also the usual variants of the markers (SEARCH / REPLACE, ORIGINAL / UPDATED), which the model sometimes writes instead
EDIT_RE = re.compile(r"FILE:\s*(\S+)\s*\n<<<<<<< ?(?:OLD|SEARCH|ORIGINAL)[ \t]*\n(.*?)(?:^|\n)=======[ \t]*\n(.*?)(?:^|\n)"
                     r">>>>>>> ?(?:NEW|REPLACE|UPDATED)", re.S | re.M)
REQ_RE = re.compile(r"^\s*(READ|SEARCH|LIST)\s+(.+?)\s*$", re.M)


def inside(full):
    """full (a real path) is in the project (False on another drive too)."""
    root = os.path.realpath(ROOT)
    try:
        return os.path.commonpath([full, root]) == root
    except ValueError:
        return False


def safe_path(rel, must_exist=True):
    """The file's real path inside the project, or None."""
    full = os.path.realpath(os.path.join(ROOT, rel.strip().strip("`'\"")))
    if not inside(full) or (os.sep + ".git") in full[len(os.path.realpath(ROOT)):]:
        return None
    if must_exist and not os.path.isfile(full):
        return None
    return full


def project_files():
    out = []
    for d, dirs, files in os.walk(ROOT):
        rel = os.path.relpath(d, ROOT)
        if rel != "." and rel.split(os.sep)[0] in SKIP_DIRS:
            dirs[:] = []
            continue
        out += [os.path.relpath(os.path.join(d, f), ROOT).replace(os.sep, "/") for f in files if f.endswith(TEXT_EXT)]
    return sorted(out)


def read_text(full):
    with open(full, "rb") as f:
        raw = f.read()
    if b"\0" in raw:
        raise ValueError("not a text file")
    return raw.decode("utf-8", "replace")


def run_request(kind, arg, limit):
    if kind == "READ":
        full = safe_path(arg)
        if not full:
            return "READ %s: no such file in the project" % arg
        try:
            body = read_text(full)
        except ValueError as e:
            return "READ %s: %s" % (arg, e)
        body = body.replace("\r\n", "\n")
        cut = "" if len(body) <= limit else "\n... (cut: %d of %d characters shown)" % (limit, len(body))
        return "READ %s (the file's text is between the ``` lines):\n```\n%s\n```%s" % (arg, body[:limit].rstrip("\n"), cut)
    if kind == "LIST":
        full = os.path.realpath(os.path.join(ROOT, arg.strip().strip("/\\") or "."))
        if not inside(full) or not os.path.isdir(full):
            return "LIST %s: no such folder in the project" % arg
        names = sorted(n + ("/" if os.path.isdir(os.path.join(full, n)) else "") for n in os.listdir(full))
        return "LIST %s:\n%s" % (arg, "\n".join(names[:300]) + ("\n... (%d more)" % (len(names) - 300) if len(names) > 300 else ""))
    parts = arg.rsplit(None, 1)
    pattern, glob = (parts[0], parts[1]) if len(parts) == 2 and any(c in parts[1] for c in "*?") else (arg, None)
    # the model writes them as in the instructions' notation too: SEARCH "give_item" [*.zs]
    pattern = pattern.strip()
    if len(pattern) > 1 and pattern[0] == pattern[-1] and pattern[0] in "\"'`":
        pattern = pattern[1:-1]
    if glob:
        glob = glob.strip("[]<>\"'`")
        if glob in ("*", "*.*"):
            glob = None
    try:
        rx = re.compile(pattern)
    except re.error as e:
        return "SEARCH %s: bad regular expression (%s)" % (arg, e)
    hits = []
    for rel in project_files():
        if glob and not fnmatch.fnmatch(os.path.basename(rel), glob) and not fnmatch.fnmatch(rel, glob):
            continue
        try:
            lines = read_text(os.path.join(ROOT, rel)).splitlines()
        except (OSError, ValueError):
            continue
        hits += ["%s:%d: %s" % (rel, i + 1, line.strip()[:200]) for i, line in enumerate(lines) if rx.search(line)]
        if len(hits) > 60:
            break
    more = "\n... (more matches: search more narrowly)" if len(hits) > 60 else ""
    return "SEARCH %s:\n%s%s" % (arg, "\n".join(hits[:60]) or "(no matches)", more)


def loose_find(cur, old):
    """(start, end) of the one run of whole lines in cur that equal old's lines with their outer whitespace ignored
    (small models get tabs / spaces wrong), or None."""
    want = [l.strip() for l in old.strip("\n").split("\n")]
    while want and not want[-1]:
        want.pop()
    if not want:
        return None
    lines = cur.splitlines(True)
    strip = [l.strip() for l in lines]
    hits = [i for i in range(len(lines) - len(want) + 1) if strip[i:i + len(want)] == want]
    if len(hits) != 1:
        return None
    start = sum(len(l) for l in lines[:hits[0]])
    return start, start + sum(len(l) for l in lines[hits[0]:hits[0] + len(want)])


def unwrap(text):
    """An edit's text without what the model copies from the READ results around a file: ``` fences, END OF lines."""
    lines = [l for l in text.split("\n") if not re.match(r"\s*(END OF \S+|```\w*)\s*$", l)]
    return "\n".join(lines)


def mismatch(cur, old):
    """Where old stops matching the file, for the error: '' when its first line isn't there either."""
    want = [l.strip() for l in old.strip("\n").split("\n")]
    have = [l.strip() for l in cur.splitlines()]
    best = ""
    for i, line in enumerate(have):
        if line != want[0]:
            continue
        k = 0
        while k < len(want) and i + k < len(have) and have[i + k] == want[k]:
            k += 1
        got = have[i + k] if i + k < len(have) else "(end of file)"
        best = "; its line %d `%s` differs from the file's `%s`" % (k + 1, want[k][:80], got[:80]) if k < len(want) else best
        break
    return best


def plan_edits(blocks):
    """Applies the blocks in memory: ({path: (full, old file text or None, new text)}, [errors])."""
    files, errors = {}, []
    for rel, old, new in blocks:
        old, new = unwrap(old), unwrap(new)
        rel = rel.strip().strip("`'\"")
        full = safe_path(rel, must_exist=False)
        if not full:
            errors.append("FILE %s: outside the project" % rel)
            continue
        if not full.endswith(TEXT_EXT) and not os.path.isfile(full):
            errors.append("FILE %s: only text files (%s) can be made" % (rel, " ".join(TEXT_EXT)))
            continue
        if rel not in files:
            text = None
            if os.path.isfile(full):
                try:
                    text = read_text(full)
                except ValueError as e:
                    errors.append("FILE %s: %s" % (rel, e))
                    continue
            files[rel] = [full, text, text]
        entry = files[rel]
        cur = entry[2]
        crlf = cur is not None and "\r\n" in cur
        if crlf:
            old, new = old.replace("\n", "\r\n"), new.replace("\n", "\r\n")
        if not old.strip():
            if cur is not None and entry[1] is not None:
                errors.append("FILE %s: the file exists; give an OLD text to replace (empty OLD only makes new files)" % rel)
                continue
            entry[2] = new if new.endswith("\n") else new + "\n"
            continue
        if cur is None:
            errors.append("FILE %s: no such file (an empty OLD part makes a new file)" % rel)
            continue
        n = cur.count(old)
        if n == 0:
            span = loose_find(cur, old)
            if span:
                piece = cur[span[0]:span[1]]
                tail = piece[len(piece.rstrip("\r\n")):]           # keep the file's line end after the replaced lines
                entry[2] = cur[:span[0]] + new.rstrip("\r\n") + tail + cur[span[1]:]
                continue
        if n != 1:
            near = difflib.get_close_matches(old.strip().splitlines()[0], cur.splitlines(), 1, 0.6)
            first = (old.strip().splitlines() or [""])[0].strip()
            errors.append("FILE %s: the OLD text starting `%s` %s%s" % (rel, first[:80], "is not in the file" if n == 0 else "is there %d times: add lines to "
                          "make it unique" % n, (mismatch(cur, old) or ("; the closest line is: %s" % near[0].strip() if near else "")) if n == 0 else ""))
            continue
        entry[2] = cur.replace(old, new, 1)
    return {k: tuple(v) for k, v in files.items() if v[2] != v[1]}, errors


def show_diff(changes):
    color = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None
    paint = {"+": "\033[32m", "-": "\033[31m", "@": "\033[36m"}
    for rel, (full, old, new) in changes.items():
        print("=" * 8, rel, "(new file)" if old is None else "")
        for line in difflib.unified_diff((old or "").splitlines(), new.splitlines(), "a/" + rel, "b/" + rel, lineterm="", n=2):
            c = paint.get(line[:1]) if color and not line.startswith(("+++", "---")) else None
            print(c + line + "\033[0m" if c else line)


def write_changes(changes):
    for rel, (full, old, new) in changes.items():
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8", newline="") as f:
            f.write(new)
        print("wrote", rel)


def compile_errors():
    """UZDoom's compile check: the lines about our scripts, or '' when clean."""
    if not os.path.isfile(UZDOOM):
        return "(compile check skipped: no %s; set UZDOOM)" % UZDOOM
    cfg = os.path.join(tempfile.gettempdir(), "localcode_check.ini")
    try:
        out = subprocess.run([UZDOOM, "-iwad", IWAD, "-file", ROOT, "-norun", "-stdout", "-config", cfg],
                             capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300).stdout
    except subprocess.TimeoutExpired:
        return "(compile check timed out)"
    lines = out.splitlines()
    bad = [i for i, l in enumerate(lines) if re.search(r"error|zscript/", l, re.I) and "0 errors" not in l.lower()]
    keep = sorted({j for i in bad for j in (i, i + 1) if j < len(lines)})
    return "\n".join(lines[j] for j in keep)[:6000]


def ask(prompt):
    try:
        return input(prompt).strip().lower()
    except EOFError:
        return "n"


def edit_mode(a, request, options):
    options = dict(options, system=EDIT_SYSTEM if a.system == SYSTEM else a.system)
    head = ["Request: " + request.strip()]
    head.append("The project's text files:\n" + "\n".join(project_files()))
    if a.project:
        head.append(run_request("READ", "CLAUDE.md", a.max_file))
    for f in a.file:
        rel = os.path.relpath(os.path.realpath(f), os.path.realpath(ROOT))
        head.append(run_request("READ", rel, a.max_file))
    log = []                                   # (label, text, droppable)

    def conversation(final):
        parts = list(head)
        size = sum(len(p) for p in parts) + sum(len(t) for _, t, _ in log)
        out = []
        for label, text, droppable in log:
            if size > a.budget and droppable:
                size -= len(text)
                text = text.split("\n", 1)[0] + "\n(dropped for room: READ it again if you need it)"
            out.append(label + "\n" + text)
        parts += out
        parts.append(final)
        return "\n\n".join(parts)

    def turn(final):
        t0 = time.time()
        reply = comfy.text(conversation(final), **options).split("</think>")[-1].strip()
        print("[local model, %.0f s]" % (time.time() - t0), file=sys.stderr)
        if a.verbose:
            print("----- reply -----\n%s\n-----------------" % reply, file=sys.stderr)
        return reply

    steps, retries, fixed = 0, 0, False
    final = "Your reply (requests, or the edit blocks):"
    while True:
        reply = turn(final)
        blocks = EDIT_RE.findall(reply)
        reqs = REQ_RE.findall(reply)
        if not blocks:
            if reqs and steps < a.steps:
                steps += 1
                print("step %d: %s" % (steps, "; ".join("%s %s" % r for r in reqs)), file=sys.stderr)
                log.append(("Your reply:", reply, False))
                for kind, arg in reqs[:8]:
                    log.append(("Result:", run_request(kind, arg, a.max_file), kind == "READ"))
                final = ("Your reply (more requests, or the edit blocks; %d request rounds left):" % (a.steps - steps)
                         if steps < a.steps else "No more requests: reply with the edit blocks now.")
                continue
            if steps < a.steps + 1 and not reqs:
                print(reply)
                print("[no edit blocks in the answer: nothing changed]", file=sys.stderr)
                return
            log.append(("Your reply:", reply, False))
            final = "No more requests: reply with the edit blocks now, in the exact FILE / <<<<<<< OLD form."
            steps = a.steps + 1
            continue
        changes, errors = plan_edits(blocks)
        if errors:
            print("edits that don't apply:\n  " + "\n  ".join(errors), file=sys.stderr)
            if retries < a.retries:
                retries += 1
                log.append(("Your reply:", reply, False))
                log.append(("Result:", "These edits could not be applied, nothing was written:\n" + "\n".join(errors) +
                            "\nREAD the file again if needed and reply with ALL your edit blocks again, corrected.", False))
                final = "Your reply (READ requests, or all the edit blocks, corrected):"
                steps = min(steps, a.steps - 1)
                continue
            print("[giving up: no file was changed]", file=sys.stderr)
            return
        notes = [l for l in reply.splitlines() if l.startswith("NOTE:")]
        show_diff(changes)
        for n in notes:
            print(n)
        if not changes:
            print("[the edits change nothing]")
            return
        if a.dry:
            print("[--dry: nothing written]")
            return
        if not a.yes and ask("Write these changes to %d file(s)? [y/N] " % len(changes)) not in ("y", "yes"):
            print("[nothing written]")
            return
        write_changes(changes)
        if not a.check or fixed:
            return
        errs = compile_errors()
        print("compile check:", "clean" if not errs else "\n" + errs)
        if not errs or errs.startswith("("):
            return
        fixed, retries = True, 0
        log.append(("Your reply:", reply, False))
        log.append(("Result:", "Your edits were written. UZDoom's compile check then reported:\n" + errs +
                    "\nFix it: READ the files as they are now, then reply with edit blocks against their current text.", False))
        final = "Your reply (READ requests, or the edit blocks that fix the errors):"
        steps = max(0, a.steps - 3)


if __name__ == "__main__":
    main()
