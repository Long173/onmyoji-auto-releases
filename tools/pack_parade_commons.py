"""Build screenshots/DemonParade/common.npz from candidates known to be common.

    python tools/pack_parade_commons.py FOLDER [FOLDER ...]

FOLDER holds lit candidates as the parade loop saves them (cache/parade-pick,
cache/parade-common). Look through them first: an SSR/SP left in is an SSR/SP
the pick will pass over from then on. Any that looks like a picture in the SSR/SP
library is left out here and named, and near-copies are packed once.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import parade_common  # noqa: E402
import parade_rare  # noqa: E402

# Closer than this and a second picture teaches nothing the first did not.
COPY_ACCURACY = 0.985
# Closer than this to a known SSR/SP and that SSR/SP would be passed over.
RARE_ACCURACY = parade_common.MATCH_ACCURACY


def main(folders) -> int:
    if not folders:
        print(__doc__)
        return 2
    rares = parade_common._stack(
        parade_common.mark(s.image, s.mask) for s in parade_rare.library())
    kept, left_out, total = [], [], 0
    for path in (p for folder in folders for p in sorted(Path(folder).glob("*.png"))):
        sample = parade_rare.read_sample(path)
        if sample is None or not sample.mask.any():
            continue
        total += 1
        seen = parade_common.mark(sample.image, sample.mask)
        if parade_common.likeness(seen, rares) >= RARE_ACCURACY:
            left_out.append(path.name)
        elif parade_common.likeness(seen, parade_common._stack(kept)) < COPY_ACCURACY:
            kept.append(seen)
    if not kept:
        print("Nothing to pack in %s; the library is left as it was" % ", ".join(folders))
        return 1
    target = parade_common.packed_path()
    parade_common.pack(kept, target)
    print("%d pictures, %d packed: %s (%.0f KB)" % (
        total, len(kept), target.name, target.stat().st_size / 1e3))
    print("Left out as SSR/SP (%d): %s" % (len(left_out), ", ".join(left_out)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
