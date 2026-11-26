"""Holds looks back from a release that are built but not yet approved.

    python tools/release_hold.py <staged release folder>

make-release.ps1 runs it on the staged Data folder before the installer is written. The repo, the dev deploy and
the test packs keep every held look; only the release zip loses them, so a held look ships later by emptying HELD,
with no repaint and no change to any row or seed.

Synthetic Skin (all its looks, and its face tints): PAUSED by alasdairn 2026-11-26 ("Synth skin isn't ready yet. Put
it on pause for now."): held out of every release until he brings it back up; 0.1.11 shipped without it.
"""
import json
import pathlib
import shutil
import sys

HELD = ('Complexion_Synth',)                      # template ids starting with these
HELD_TREES = ('F4SE/Plugins/F4EE/Tints/Complexion.esp',   # the synthetic skin face tints, all of them
              'Textures/Complexion/Face')                  # and their textures


def held(tid: str) -> bool:
    return tid.startswith(HELD)


def main(out: pathlib.Path) -> int:
    if not HELD:
        return 0
    gone = 0
    for tree in HELD_TREES:
        if (out / tree).exists():
            gone += sum(1 for f in (out / tree).rglob('*') if f.is_file())
            shutil.rmtree(out / tree)
    for tree in ('Textures/Overlays/Complexion', 'Materials/Overlays/Complexion'):
        for f in (out / tree).iterdir():
            if held(f.name):
                f.unlink()
                gone += 1
    ov = out / 'F4SE/Plugins/F4EE/Overlays/Complexion.esp/overlays.json'
    entries = json.loads(ov.read_text(encoding='utf-8'))
    kept = [e for e in entries if not held(e['id'])]
    ov.write_text(json.dumps(kept, indent=1), encoding='utf-8', newline='\n')   # as make_marks writes it
    tp = out / 'F4SE/Plugins/Complexion/tags.json'
    tags = json.loads(tp.read_text(encoding='utf-8'))
    tags_kept = {k: v for k, v in tags.items() if not held(k.split(':', 1)[1])}
    tp.write_text(json.dumps(tags_kept, indent=0, sort_keys=True), encoding='utf-8', newline='\n')   # as make_data
    # The window's pictures: a held look's cell stays painted in the atlas (unused), its entries go.
    th = out / 'F4SE/Plugins/Complexion/thumbs.json'
    thumbs = json.loads(th.read_text(encoding='utf-8'))
    for key in ('cells', 'focus'):
        thumbs[key] = {k: v for k, v in thumbs.get(key, {}).items() if not held(k.split(':', 1)[1])}
    th.write_text(json.dumps(thumbs, indent=0), encoding='utf-8', newline='\n')
    # Nothing left that names a held look (the signature looks never carried one).
    for name in ('F4SE/Plugins/Complexion/thumbs.json', 'F4SE/Plugins/Complexion/profiles.json',
                 'F4SE/Plugins/F4EE/Overlays/Complexion.esp/overlays.json', 'F4SE/Plugins/Complexion/tags.json'):
        text = (out / name).read_text(encoding='utf-8')
        if any(h in text for h in HELD):
            print(f'release_hold: {name} still names a held look', file=sys.stderr)
            return 1
    left = [f for f in out.rglob('*') if f.is_file() and held(f.name)]
    if left:
        print(f'release_hold: held files left: {left[:5]}', file=sys.stderr)
        return 1
    print(f'release_hold: held back {", ".join(HELD)}: {len(entries) - len(kept)} overlays, '
          f'{len(tags) - len(tags_kept)} tags, {gone} files; {len(kept)} overlays ship')
    return 0


if __name__ == '__main__':
    sys.exit(main(pathlib.Path(sys.argv[1])))
