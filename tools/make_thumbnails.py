"""Draw the YouTube thumbnails for the tutorial videos: one per task, one for Android.

    python tools/make_thumbnails.py            # all of them
    python tools/make_thumbnails.py souls duel

Writes 1280x720 PNGs to ``build/thumbnails/``, uploaded by hand in YouTube
Studio. The type and colours are the app's own, as on the site's share card.

Each one needs two pictures cut from the game, in ``recordings/thumbnails/``:
``<task>.png``, the scene, and ``<task>-icon.png``, the feature's own icon.
They are screenshots of the game, so they stay out of the repository. Leave
player names out of them, and keep the subject right of centre: the left of the
scene fades into the words.

The words are few and huge on purpose: most people meet a thumbnail about 170 px
wide. The bottom-right corner stays empty, since YouTube puts the length there.

Needs Chrome or Edge to turn the page into a picture.
"""
from __future__ import annotations

import argparse
import html
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path
from typing import Dict, NamedTuple, Tuple

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "recordings" / "thumbnails"
OUT = ROOT / "build" / "thumbnails"
SIZE = (1280, 720)
BROWSERS = (
    Path("C:/Program Files/Google/Chrome/Application/chrome.exe"),
    Path("C:/Program Files (x86)/Google/Chrome/Application/chrome.exe"),
    Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"),
    Path("C:/Program Files/Microsoft/Edge/Application/msedge.exe"),
)
RENDER_TIMEOUT_SECONDS = 60
# A name longer than this on one line is set smaller, to clear the scene.
LONG_LINE = 5


class Thumb(NamedTuple):
    """What differs between one thumbnail and the next."""

    lines: Tuple[str, ...]      # the task, broken where it reads best
    english: str                # what the game itself calls it
    position: str = "50% 50%"   # which part of the scene to keep
    kanji: str = ""             # the seal, for one that is not a task on the site


THUMBS: Dict[str, Thumb] = {
    "realm_raid": Thumb(("PHÁ", "KẾT GIỚI"), "Realm Raid"),
    "beans": Thumb(("NÉM", "ĐẬU"), "Demon Parade"),
    "event": Thumb(("EVENT",), "Auto Click"),
    "exploration": Thumb(("THÁM", "HIỂM"), "Exploration", "80% 50%"),
    "souls": Thumb(("NGỰ", "HỒN"), "Souls", "60% 50%"),
    "duel": Thumb(("ĐẤU", "PVP"), "Duel", "94% 50%"),
    "area_boss": Thumb(("ĐỊA", "VỰC"), "Area Boss"),
    "bondling": Thumb(("KHẾ", "LINH"), "Bondling"),
    "secret_zone": Thumb(("PHÓ BẢN", "BÍ MẬT"), "Secret Zone", "62% 50%"),
    "demon_duel": Thumb(("DEMON", "DUEL"), "Demon Duel"),
    "android": Thumb(("TRÊN", "ANDROID"), "Không cần máy tính", kanji="陰陽師"),
}

PAGE = """<!doctype html><html lang="vi"><meta charset="utf-8"><style>
@font-face {{ font-family: Lora; font-weight: 600; src: url("{fonts}/Lora-600.ttf"); }}
@font-face {{ font-family: Cormorant; font-weight: 600; src: url("{fonts}/CormorantGaramond-600.ttf"); }}
@font-face {{ font-family: Plex; font-weight: 500; src: url("{fonts}/IBMPlexMono-500.ttf"); }}
* {{ margin: 0; box-sizing: border-box; }}
body {{ position: relative; width: 1280px; height: 720px; overflow: hidden; background: #100f0e;
  color: #fbf3e2; font-family: Lora, serif; font-weight: 600; }}
.scene {{ position: absolute; inset: 0 0 0 auto; width: 940px; background: url("{scene}") {position} / cover;
  filter: saturate(1.18) contrast(1.06);
  -webkit-mask-image: linear-gradient(90deg, transparent 2%, rgba(0,0,0,.5) 24%, #000 44%); }}
.shade {{ position: absolute; inset: 0; background:
  linear-gradient(90deg, #100f0e 26%, rgba(16,15,14,.62) 44%, transparent 62%),
  linear-gradient(0deg, rgba(16,15,14,.72), transparent 26%); }}
.frame {{ position: absolute; inset: 18px; border: 3px solid rgba(217,176,106,.62); }}
.brand {{ position: absolute; left: 56px; top: 46px; display: flex; align-items: center; gap: 14px;
  font: 600 36px Cormorant, serif; }}
.brand img {{ width: 48px; height: 48px; }}
.words {{ position: absolute; left: 54px; bottom: 124px; text-shadow: 0 5px 22px #000, 0 2px 5px #000; }}
.auto {{ display: flex; align-items: center; gap: 22px; font-size: 88px; line-height: 1;
  letter-spacing: .04em; color: #e8bd70; }}
.auto img {{ width: 116px; height: 116px; border-radius: 50%; border: 5px solid #e8bd70;
  box-shadow: 0 6px 22px #000; }}
.name {{ font-size: {size}px; line-height: 1.13; letter-spacing: -.01em; white-space: nowrap; }}
.foot {{ position: absolute; left: 56px; bottom: 50px; display: flex; align-items: center; gap: 22px;
  font: 500 34px Plex, monospace; text-shadow: 0 2px 6px #000; }}
.free {{ background: #c8482f; color: #fff; padding: 7px 18px 9px; text-shadow: none; }}
.seal {{ position: absolute; right: 44px; top: 44px; padding: 14px 9px; background: #c8482f; color: #fbf3e2;
  writing-mode: vertical-rl; font: 600 42px "Yu Mincho", YuMincho, serif; letter-spacing: .08em; line-height: 1;
  box-shadow: 0 6px 20px rgba(0,0,0,.6); }}
</style><body><div class="scene"></div><div class="shade"></div><div class="frame"></div>
<p class="seal" lang="ja">{kanji}</p>
<p class="brand"><img src="{logo}" alt="">Onmyoji Tool</p>
<div class="words"><p class="auto"><img src="{icon}" alt="">AUTO</p>{name}</div>
<p class="foot"><span class="free">MIỄN PHÍ</span>{english}</p></body></html>"""


def picture(name: str) -> str:
    path = ART / name
    if not path.is_file():
        raise SystemExit("Thiếu ảnh cắt từ game: %s" % path)
    return path.as_uri()


def page(task_id: str, kanji: str) -> str:
    thumb = THUMBS[task_id]
    is_long = max(len(line) for line in thumb.lines) > LONG_LINE
    return PAGE.format(
        fonts=(ROOT / "assets" / "fonts").as_uri(),
        logo=(ROOT / "assets" / "icon-256.png").as_uri(),
        scene=picture(task_id + ".png"), icon=picture(task_id + "-icon.png"),
        position=thumb.position, kanji=html.escape(kanji),
        english=html.escape(thumb.english), size=130 if is_long else 150,
        name="".join('<p class="name">%s</p>' % html.escape(line)
                     for line in thumb.lines))


def browser() -> Path:
    for path in BROWSERS:
        if path.is_file():
            return path
    raise SystemExit("Cần Chrome hoặc Edge để vẽ thumbnail.")


def draw(task_id: str, kanji: str, chrome: Path) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / (task_id + ".png")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        source = Path(folder) / "thumb.html"
        source.write_text(page(task_id, kanji), encoding="utf-8")
        subprocess.run(
            [str(chrome), "--headless=new", "--disable-gpu", "--hide-scrollbars",
             "--allow-file-access-from-files", "--force-device-scale-factor=1",
             "--user-data-dir=" + str(Path(folder) / "profile"),
             "--window-size=%d,%d" % SIZE, "--screenshot=" + str(target),
             source.as_uri()],
            check=True, capture_output=True, timeout=RENDER_TIMEOUT_SECONDS)
    return target


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Draw the YouTube thumbnails")
    parser.add_argument("tasks", nargs="*", help="task ids (default: all)")
    args = parser.parse_args(argv)
    unknown = set(args.tasks) - set(THUMBS)
    if unknown:
        parser.error("không có tác vụ: %s" % ", ".join(sorted(unknown)))
    content = tomllib.loads((ROOT / "site" / "content.toml").read_text(encoding="utf-8"))
    chrome = browser()
    for task_id in args.tasks or THUMBS:
        kanji = THUMBS[task_id].kanji or content["tasks"][task_id]["kanji"]
        print(draw(task_id, kanji, chrome))
    return 0


if __name__ == "__main__":
    sys.exit(main())
