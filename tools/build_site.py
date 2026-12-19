"""Build the landing page into a folder of static files for GitHub Pages.

    python tools/build_site.py              # -> build/site/
    python tools/build_site.py --out DIR

The page describes the app, so as much of it as possible is read out of the
app rather than written twice: every task's name, summary, video, counter and
options (with their defaults and ranges) come from ``src/tasks.py``, the
version from ``src/theme.py``, the repository from ``src/updater.py``, the
contact and licence lines from ``src/contact.py``. ``site/content.toml`` holds
only the prose the app has no field for, and ``tests/test_site.py`` fails when
a task or an option is added without it.

No framework and no dependency beyond fonttools, which the repo already uses
for the app's own fonts, and the brotli it needs to write WOFF2: the templates are ``string.Template`` files and every
value that goes into them is escaped here.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import sys
import tomllib
from pathlib import Path
from string import Template
from typing import Any, Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src"
if str(SOURCE) not in sys.path:
    sys.path.insert(0, str(SOURCE))

import contact  # noqa: E402  (needs SOURCE on sys.path)
import tasks  # noqa: E402
import updater  # noqa: E402

SITE = ROOT / "site"
TEMPLATES = SITE / "templates"
CONTENT = SITE / "content.toml"
FONTS = ROOT / "assets" / "fonts"
ICON = ROOT / "assets" / "icon-256.png"
# What a shared link shows; drawn from site/share-card.html.
SHARE_CARD = SITE / "share-card.png"
DEFAULT_OUT = ROOT / "build" / "site"
TASK_DIR = "tac-vu"

# What people type into a search box, ahead of the app's own name.
HOME_TITLE = "Onmyoji Auto — Tool auto miễn phí cho Onmyoji PC (Windows)"

# The release asset's name, as tools/publish_release.py writes it.
ASSET_STEM = "OnmyojiTool"

# Latin, Latin-1, Latin Extended-A/B, combining marks, Vietnamese, punctuation,
# arrows and the play triangle — everything the page prints. The full fonts
# are up to 770 KB each.
FONT_UNICODES = (
    "U+0020-007E,U+00A0-00FF,U+0100-024F,U+0300-0323,U+1EA0-1EF9,"
    "U+2000-206F,U+2190-21FF,U+25B6"
)

FONT_FLAVORS = ("woff2", "woff")

# The fonts the site is set in: titles, the brand, the text, the labels. The
# app bundles more weights than the pages use. The first screen of every page
# needs all four, so the <head> asks for them and the browser does not have to
# read the stylesheet before it learns about them.
SITE_FONTS = ("CormorantGaramond-400", "CormorantGaramond-600",
              "Lora-400", "IBMPlexMono-400")

ROMAN = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X",
         "XI", "XII")
COUNT_WORDS = {1: "Một", 2: "Hai", 3: "Ba", 4: "Bốn", 5: "Năm", 6: "Sáu",
               7: "Bảy", 8: "Tám", 9: "Chín", 10: "Mười"}

# The hero's drawing of the task centre: (window title, task id, running,
# what the card shows). Task names are looked up, so a rename follows.
MOCK_CARDS = (
    ("陰陽師Onmyoji", "realm_raid", True, "00:42:10"),
    ("陰陽師Onmyoji", "souls", True, "18"),
    ("MuMu · 127.0.0.1:16384", "beans", False, ""),
)

e = html.escape


# ── what the page is built from ─────────────────────────────────────────────

def app_version() -> str:
    """APP_VERSION out of theme.py, read as text: importing it pulls in Qt."""
    text = (SOURCE / "theme.py").read_text(encoding="utf-8")
    match = re.search(r'^APP_VERSION\s*=\s*"([^"]+)"', text, re.MULTILINE)
    if not match:
        raise SystemExit("APP_VERSION not found in src/theme.py")
    return match.group(1)


def load_content(path: Path = CONTENT) -> Dict[str, Dict[str, Any]]:
    with path.open("rb") as handle:
        return tomllib.load(handle)["tasks"]


def load_faq(path: Path = CONTENT) -> List[Dict[str, str]]:
    with path.open("rb") as handle:
        return tomllib.load(handle)["faq"]


def load_android(path: Path = CONTENT) -> Dict[str, str]:
    """The Android app's version, video and video date. It is released on its own."""
    with path.open("rb") as handle:
        return tomllib.load(handle)["android"]


def apk_url(version: str) -> str:
    """Straight to the file: the Android release is never the latest one."""
    return "%s/releases/download/android-%s/%s-Android-%s.apk" % (
        updater.REPO_URL, version, ASSET_STEM, version)


# The site's own domain (registered at Mat Bao, DNS pointing at GitHub Pages;
# the custom domain is set in the repo's Pages settings, not by a CNAME file,
# because the site is deployed by Actions). The old address,
# long173.github.io/onmyoji-auto-releases/, redirects here.
SITE_DOMAIN = "onmyojitool.id.vn"


def site_url() -> str:
    return "https://%s/" % SITE_DOMAIN


def releases_url() -> str:
    return updater.REPO_URL + "/releases/latest"


def zip_url(version: str) -> str:
    """The .zip of ``version`` itself. The release page made people find the
    file under Assets, and many asked how. Named as publish_release names it;
    the page workflow checks the file is there before it deploys."""
    return "%s/releases/download/v%s/%s-%s.zip" % (
        updater.REPO_URL, version, ASSET_STEM, version)


def video_id(url: str) -> str:
    """'https://youtu.be/x82jNG8wTIk' -> 'x82jNG8wTIk'."""
    return url.rstrip("/").rsplit("/", 1)[-1].split("?", 1)[0]


def roman(index: int) -> str:
    return ROMAN[index] if index < len(ROMAN) else str(index + 1)


def count_word(count: int) -> str:
    return COUNT_WORDS.get(count, str(count))


def option_value(field: tasks.Field) -> Tuple[str, str]:
    """(the default as the app shows it, the other choices or the range)."""
    kind = field.kind
    if kind == tasks.TOGGLE:
        return ("Bật" if field.default else "Tắt"), ""
    if kind == tasks.NUMBER:
        return ("%s%s" % (field.default, field.suffix),
                "%s–%s%s" % (field.minimum, field.maximum, field.suffix))
    if kind == tasks.SEGMENTED:
        others = [o for o in field.options if o != field.default]
        return str(field.default), ("hoặc " + " · ".join(others)) if others else ""
    if kind == tasks.DROPDOWN:
        return str(field.default), "%s – %s" % (field.options[0], field.options[-1])
    if kind == tasks.POINT:
        return "Chọn trên ảnh cửa sổ", ""
    if kind == tasks.POINT_LIST:
        return ("Để trống" if not field.default else "Có sẵn"), ""
    return str(field.default), ""


def described_fields(spec: tasks.TaskSpec) -> List[tasks.Field]:
    """The options a task page lists: everything with a value and a key."""
    return [f for f in spec.fields if f.holds_value and f.key]


# ── fragments ───────────────────────────────────────────────────────────────

def render(template_name: str, /, **values: str) -> str:
    """Fill a template. A placeholder left unfilled raises, never ships."""
    template = Template((TEMPLATES / template_name).read_text(encoding="utf-8"))
    return template.substitute(values)


def task_cards(specs: Sequence[tasks.TaskSpec], content: Dict[str, Any]) -> str:
    """One card per task for the home page's sliding strip."""
    return "\n".join(
        '<a class="task-card" href="%s/%s.html">'
        '<span class="kanji" lang="ja" aria-hidden="true">%s</span>'
        '<span class="roman">%s · %s</span><h3>%s</h3><p>%s</p>'
        '<span class="more">CHI TIẾT →</span></a>'
        % (TASK_DIR, content[spec.id]["slug"], e(content[spec.id]["kanji"]),
           roman(i), e(spec.kicker.split("·")[-1].strip()), e(spec.name),
           e(spec.summary))
        for i, spec in enumerate(specs))


def task_links(specs: Sequence[tasks.TaskSpec], content: Dict[str, Any]) -> str:
    """The tasks' names in a sentence, each one a link to its page."""
    return ", ".join('<a href="%s/%s.html">%s</a>'
                     % (TASK_DIR, content[spec.id]["slug"], e(spec.name))
                     for spec in specs)


def mock_count(spec: tasks.TaskSpec, running: bool, count: str) -> str:
    """The figure under a card's pill, wired so the stylesheet can run it.

    A running clock ("00:42:10") ticks, a running tally ("18") climbs. The
    text inside stays the plain figure: it is what a browser that cannot
    animate a custom property shows, and what a screen reader reads.
    """
    if not count:
        return ""
    if running and count.isdigit() and spec.progress_label:
        return ('<span class="count tally" style="--from: %d" data-label="%s">'
                '<span class="still">%s %s</span></span>'
                % (int(count), e(spec.progress_label), e(count), e(spec.progress_label)))
    parts = count.split(":")
    if running and len(parts) == 3 and all(p.isdigit() for p in parts):
        seconds = int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
        return ('<span class="count clock" style="--from: %d">'
                '<span class="still">%s</span></span>' % (seconds, e(count)))
    return '<span class="count">%s</span>' % e(count)


def mock_card(window: str, spec: tasks.TaskSpec, running: bool, count: str) -> str:
    pill = ('<span class="pill run">ĐANG CHẠY</span>' if running
            else '<span class="pill idle">SẴN SÀNG</span>')
    shown = mock_count(spec, running, count)
    return ('<div class="mock-card"><span class="win">%s</span>'
            '<span class="task">%s</span><div class="meta">%s%s</div></div>'
            % (e(window), e(spec.name), pill, shown))


def mock_cards() -> str:
    """Fails loudly on a task id that is gone, rather than quietly drawing a
    shorter picture."""
    cards = []
    for window, task_id, running, count in MOCK_CARDS:
        spec = tasks.get(task_id)
        if spec is None or not spec.is_available:
            raise SystemExit("MOCK_CARDS names %r, which the app no longer "
                             "offers — pick another task" % task_id)
        cards.append(mock_card(window, spec, running, count))
    return "\n".join(cards)


def app_field(key: str) -> tasks.Field:
    """One of the app-wide settings, by its key."""
    for field in tasks.APP_FIELDS:
        if field.key == key:
            return field
    raise SystemExit("tasks.APP_FIELDS has no %s setting" % key)


def invite_field() -> tasks.Field:
    """The app-wide answer to a co-op Wanted Quest invite."""
    return app_field("wanted_invite")


def invite_answers() -> str:
    """'Từ chối hoặc Chấp nhận', default first, as the page words it."""
    field = invite_field()
    others = [o for o in field.options if o != field.default]
    return " hoặc ".join([str(field.default)] + [str(o) for o in others])


def faq_block(faq: Sequence[Dict[str, str]], version: str) -> str:
    """Questions that open on a click: <details> does it. One with an ``id`` can
    be linked to, and the page's script opens it then."""
    values = {
        "hover_setting": e(app_field("pause_while_hovering").label),
        "contact": contact_link(),
        "hash_command": "<code>Get-FileHash .\\%s-%s.zip -Algorithm SHA256</code>"
                        % (ASSET_STEM, e(version)),
        "manifest": '<a href="%s">latest-v2.json</a>' % e(updater.DEFAULT_MANIFEST_URL),
    }
    return "\n".join(
        '<details class="qa"%s><summary>%s</summary>%s</details>'
        % (' id="%s"' % e(entry["id"]) if "id" in entry else "", e(entry["q"]), "".join(
            "<p>%s</p>" % Template(e(part)).substitute(values)
            for part in entry["a"].strip().split("\n\n")))
        for entry in faq)


def contact_link() -> str:
    """Where to report a problem: the first contact that can be clicked."""
    for name, value in contact.rows():
        if contact.is_link(value):
            return '<a href="%s">%s</a>' % (e(value), e(name))
    return "liên hệ ở cuối trang"


def contacts_block() -> str:
    rows = contact.rows()
    if not rows:
        return ""
    items = "".join("<dt>%s</dt><dd>%s</dd>" % (e(name), contact_value(value))
                    for name, value in rows)
    return "<p>%s</p><dl>%s</dl>" % (e(contact.INTRO), items)


def contact_value(value: str) -> str:
    if contact.is_link(value):
        return '<a href="%s">%s</a>' % (e(value), e(contact.shown(value)))
    return e(value)


def free_notice() -> Tuple[str, str]:
    """FREE_NOTICE split so its sting can be set in gold."""
    head, sep, tail = contact.FREE_NOTICE.rpartition(" thì ")
    if not sep:
        return contact.FREE_NOTICE, ""
    return head + " thì ", tail


def tabs(specs: Sequence[tasks.TaskSpec], content: Dict[str, Any],
         current: str) -> str:
    return "\n".join(
        '<li><a class="tab" href="%s.html"%s><span>%s</span>%s</a></li>'
        % (content[spec.id]["slug"],
           ' aria-current="page"' if spec.id == current else "",
           roman(i), e(spec.name))
        for i, spec in enumerate(specs))


# What the video frame shows before it is clicked. It is a document of its own
# (the iframe's srcdoc), so the page's stylesheet does not reach it and the
# colours are written out; they are theme.py's PAGE / INSET / ACCENT.
VIDEO_POSTER = (
    "<style>"
    "*{margin:0;box-sizing:border-box}"
    "html,body{height:100%;background:#171513;overflow:hidden}"
    "a{position:absolute;inset:0;display:flex;align-items:center;"
    "justify-content:center;text-decoration:none}"
    "img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:.72}"
    "span{position:relative;width:72px;height:72px;border-radius:50%;"
    "border:1px solid #c9a15c;color:#c9a15c;background:rgba(16,15,14,.6);"
    "display:flex;align-items:center;justify-content:center;"
    "font:22px sans-serif;padding-left:4px;transition:background .2s,color .2s}"
    "a:hover span{background:#c9a15c;color:#100f0e}"
    "span::after{content:'';position:absolute;inset:-1px;border-radius:50%;"
    "border:1px solid #c9a15c;animation:ring 2.8s cubic-bezier(.2,.6,.3,1) 1s infinite}"
    "@keyframes ring{from{transform:scale(1);opacity:.75}to{transform:scale(1.8);opacity:0}}"
    "@media (prefers-reduced-motion:reduce){span::after{animation:none;opacity:0}}"
    "</style>"
    '<a href="{player}" aria-label="Phát video">'
    '<img src="https://i.ytimg.com/vi/{vid}/hqdefault.jpg" alt="Ảnh xem trước video {name}">'
    "<span>▶</span></a>"
)


# Captures of the screen each task starts from, one per task page, named by
# its slug. Taken at the reference client size with player names blurred.
SHOT_DIR = "shots"
SHOT_SIZE = (1122, 633)


def shot_block(slug: str, text: str) -> str:
    """The picture of the screen to open before pressing Start."""
    return (
        '<figure class="shot"><img src="../%s/%s.webp" alt="%s" width="%d" '
        'height="%d" loading="lazy" decoding="async"><figcaption>%s</figcaption>'
        '</figure>' % (SHOT_DIR, e(slug), e(text), SHOT_SIZE[0], SHOT_SIZE[1], e(text)))


def video_block(spec: tasks.TaskSpec) -> str:
    """The task's video, or nothing while it has none."""
    return video_player(spec.video, spec.name, "auto " + spec.name) if spec.video else ""


def video_player(url: str, name: str, poster_name: str) -> str:
    """A video, played right on the page.

    The frame opens on a poster (``srcdoc``) and only becomes YouTube's player
    when the poster is clicked — no script needed, and nobody pays for a 1 MB
    player they never start. ``youtube-nocookie`` sets no cookie until then
    either. A browser that ignores ``srcdoc`` loads the player straight away,
    which still works.
    """
    vid = video_id(url)
    player = "https://www.youtube-nocookie.com/embed/%s?autoplay=1&rel=0" % vid
    poster = (VIDEO_POSTER.replace("{player}", e(player)).replace("{vid}", e(vid))
              .replace("{name}", e("hướng dẫn " + poster_name)))
    return (
        '<div class="video"><div class="frame">'
        '<iframe src="%s" srcdoc="%s" title="Video hướng dẫn %s" loading="lazy" '
        'allow="autoplay; encrypted-media; picture-in-picture; fullscreen" '
        'allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe>'
        '</div><p class="video-alt"><a href="%s">Mở trên YouTube ↗</a></p></div>'
        % (e(player), e(poster), e(name), e(url)))


def options_block(spec: tasks.TaskSpec, notes: Dict[str, str]) -> str:
    rows = []
    for field in described_fields(spec):
        value, extra = option_value(field)
        extra_html = ' <span class="range">· %s</span>' % e(extra) if extra else ""
        rows.append('<div class="option"><div><p class="name">%s</p>'
                    '<p class="value">%s%s</p></div><p>%s</p></div>'
                    % (e(field.label), e(value), extra_html,
                       e(notes.get(field.key, ""))))
    return "\n".join(rows)


# ── pages ───────────────────────────────────────────────────────────────────

def task_menu(specs: Sequence[tasks.TaskSpec], content: Dict[str, Any],
              root: str, current: str = "") -> str:
    """The header's drop-down under TÁC VỤ: every task page, from any page."""
    return "\n".join(
        '<li><a href="%s%s/%s.html"%s><span>%s</span>%s</a></li>'
        % (root, TASK_DIR, content[spec.id]["slug"],
           ' aria-current="page"' if spec.id == current else "",
           roman(i), e(spec.name))
        for i, spec in enumerate(specs))


def font_preloads(root: str) -> str:
    return "\n".join(
        '<link rel="preload" href="%sfonts/%s.woff2" as="font" '
        'type="font/woff2" crossorigin>' % (root, name)
        for name in SITE_FONTS)


def software_schema(description: str, version: str) -> str:
    """schema.org's description of the app, for search engines.

    Only what the page itself says. No aggregateRating: nobody has rated the
    app anywhere, and an invented score is what gets a site penalised.
    """
    data = {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "name": "Onmyoji Tool",
        "description": description,
        "url": site_url(),
        "operatingSystem": "Windows 10, Windows 11",
        "applicationCategory": "GameApplication",
        "softwareVersion": version,
        "downloadUrl": zip_url(version),
        "image": site_url() + "icon.png",
        "inLanguage": "vi",
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "VND"},
    }
    return json_ld(data)


def website_schema() -> str:
    """The site's name for Google, which otherwise names a result after the
    host — "GitHub Pages documentation" while this was a github.io folder.
    Read only on the home page at the root of the domain."""
    return json_ld({
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": "Onmyoji Tool",
        "url": site_url(),
        "inLanguage": "vi",
    })


def video_schema(url: str, title: str, description: str, uploaded: str) -> str:
    """schema.org's description of a YouTube video shown on the page.

    The player only loads once clicked (see ``video_player``), so a crawler
    reading the page finds no video in it; this tells it there is one. Google
    lists a video in results only with ``uploadDate``, hence ``video_date``
    in content.toml.
    """
    vid = video_id(url)
    return json_ld({
        "@context": "https://schema.org",
        "@type": "VideoObject",
        "name": title,
        "description": description,
        "thumbnailUrl": "https://i.ytimg.com/vi/%s/hqdefault.jpg" % vid,
        "uploadDate": uploaded,
        "embedUrl": "https://www.youtube.com/embed/%s" % vid,
        "url": url,
        "inLanguage": "vi",
    })


def json_ld(data: Dict[str, Any]) -> str:
    # "</script>" inside a value would close the element; JSON reads the
    # escape back as the same character.
    text = json.dumps(data, ensure_ascii=False, indent=1).replace("<", "\\u003c")
    return '<script type="application/ld+json">\n%s\n</script>\n' % text


def page(*, root: str, title: str, description: str, path: str, body: str,
         version: str, menu: str, tasks_current: bool = False,
         structured_data: str = "") -> str:
    return render(
        "page.html",
        # Home is linked as its folder, the address Google keeps for it
        # (the canonical), never as index.html.
        root=root, home=root or "./", title=e(title), description=e(description), task_menu=menu,
        canonical=site_url() + path, site_url=site_url(), version=e(version),
        tasks_current=' aria-current="page"' if tasks_current else "",
        download=zip_url(version), repo=updater.REPO_URL, body=body,
        font_preloads=font_preloads(root),
        contacts=contacts_block(), structured_data=structured_data,
    )


def index_page(specs: Sequence[tasks.TaskSpec], content: Dict[str, Any],
               version: str) -> str:
    lead, tail = free_notice()
    names = ", ".join(spec.name for spec in specs)
    android = load_android()
    body = render(
        "index.html",
        version=e(version), download=zip_url(version), releases=releases_url(),
        repo=updater.REPO_URL,
        task_links=task_links(specs, content), task_count=count_word(len(specs)),
        task_cards=task_cards(specs, content), mock_cards=mock_cards(),
        free_lead=e(lead), free_tail=e(tail),
        licence_note=e(contact.LICENCE_NOTE), licence_name=e(contact.LICENCE_NAME),
        invite_answers=e(invite_answers()), faq=faq_block(load_faq(), version),
        apk=e(apk_url(android["version"])), apk_version=e(android["version"]),
        android_video=video_player(android["video"], "bản Android", "bản Android"),
    )
    description = ("Tool auto Onmyoji miễn phí cho PC Windows: %s. "
                   "Chạy nền nhiều cửa sổ." % names)
    android_video = video_schema(
        android["video"], "Hướng dẫn cài và dùng Onmyoji Tool bản Android",
        "Cài file APK Onmyoji Tool trên điện thoại, máy tính bảng Android, "
        "bật Trợ năng rồi chọn tác vụ auto từ bong bóng nổi trên game.",
        android["video_date"])
    return page(root="", title=HOME_TITLE, description=description,
                structured_data=(website_schema() + software_schema(description, version)
                         + android_video),
                path="", body=body, version=version,
                menu=task_menu(specs, content, ""))


def task_page(specs: Sequence[tasks.TaskSpec], content: Dict[str, Any],
              index: int, version: str) -> str:
    spec = specs[index]
    entry = content[spec.id]
    before = specs[index - 1]
    after = specs[(index + 1) % len(specs)]
    body = render(
        "task.html",
        task_count=count_word(len(specs)), tabs=tabs(specs, content, spec.id),
        roman=roman(index), kicker=e(spec.kicker.split("·")[-1].strip()),
        kanji=e(entry["kanji"]),
        name=e(spec.name), summary=e(spec.summary), repo=updater.REPO_URL,
        counter=e(spec.progress_label or "không đếm"), where=e(entry["where"]),
        tags="".join('<span class="chip">%s</span>\n' % e(tag)
                     for tag in entry.get("tags", [])),
        video=video_block(spec), start=e(entry["start"]),
        shot=shot_block(entry["slug"], entry["shot"]),
        steps="\n".join('<li><span>%02d</span><p>%s</p></li>' % (n, e(text))
                        for n, text in enumerate(entry["steps"], 1)),
        options=options_block(spec, entry.get("options", {})),
        limits="\n".join("<li>%s</li>" % e(text) for text in entry["limits"]),
        prev_href="%s.html" % content[before.id]["slug"], prev_name=e(before.name),
        next_href="%s.html" % content[after.id]["slug"], next_name=e(after.name),
        invite_answers=e(invite_answers()),
        invite_default=e(str(invite_field().default)),
    )
    video = (video_schema(spec.video, "Hướng dẫn auto %s Onmyoji PC" % spec.name,
                          entry["description"], entry["video_date"])
             if spec.video else "")
    return page(root="../", title="Auto %s Onmyoji PC — Onmyoji Tool" % spec.name,
                description=entry["description"], structured_data=video,
                path="%s/%s.html" % (TASK_DIR, entry["slug"]), body=body,
                version=version, tasks_current=True,
                menu=task_menu(specs, content, "../", spec.id))


# ── for crawlers ────────────────────────────────────────────────────────────

def sitemap(paths: Sequence[str]) -> str:
    """sitemap.xml over the given site-relative addresses ("" is the home page).

    No <lastmod>: the build does not know when a page's words last changed,
    and a date that moves on every build teaches a crawler to ignore it.
    """
    urls = "".join("  <url><loc>%s</loc></url>\n" % e(site_url() + path)
                   for path in paths)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            "%s</urlset>\n" % urls)


def robots() -> str:
    """Read by crawlers: the site sits at the root of its own domain, so this
    is the robots.txt of the host, and it names the sitemap."""
    return "User-agent: *\nAllow: /\n\nSitemap: %ssitemap.xml\n" % site_url()


# ── assets and the build ────────────────────────────────────────────────────

def subset_fonts(out: Path) -> None:
    """Cut each of the site's fonts down to the page's characters, as WOFF2 and WOFF.

    WOFF2 is what browsers download. The WOFF beside it keeps its old address
    working and serves a browser too old for the other.
    """
    import importlib.util
    import logging

    if importlib.util.find_spec("brotli") is None:
        raise SystemExit("WOFF2 needs brotli: pip install fonttools brotli")

    from fontTools import subset

    # It reports every table it drops ("meta NOT subset"); none matter here.
    logging.getLogger("fontTools.subset").setLevel(logging.ERROR)
    target = out / "fonts"
    target.mkdir(parents=True, exist_ok=True)
    for name in SITE_FONTS:
        source = FONTS / (name + ".ttf")
        options = subset.Options()
        font = subset.load_font(str(source), options)
        subsetter = subset.Subsetter(options)
        subsetter.populate(unicodes=subset.parse_unicodes(FONT_UNICODES))
        subsetter.subset(font)
        for flavor in FONT_FLAVORS:
            options.flavor = flavor
            subset.save_font(font, str(target / (source.stem + "." + flavor)), options)


def clear(out: Path) -> None:
    """Empty ``out`` but keep the folder itself.

    A local preview server (``python -m http.server`` run inside it) holds the
    folder open, and Windows refuses to remove a directory that is somebody's
    working directory — but it will let its contents go.

    Refuses a folder that holds anything but an earlier build: ``--out .``
    would otherwise empty the checkout. A build is recognised by the
    ``.nojekyll`` marker it always writes.
    """
    out.mkdir(parents=True, exist_ok=True)
    resolved = out.resolve()
    if resolved == ROOT or resolved in ROOT.parents:
        raise SystemExit("refusing to build into the checkout itself: %s" % out)
    children = list(out.iterdir())
    if children and not (out / ".nojekyll").exists():
        raise SystemExit("refusing to empty %s: it is not an earlier site "
                         "build (no .nojekyll). Pick an empty folder." % out)
    for child in children:
        if child.is_dir():
            shutil.rmtree(child)
        else:
            child.unlink()


def build(out: Path = DEFAULT_OUT, *, fonts: bool = True) -> List[Path]:
    """Write the whole site into ``out``. Returns the HTML files written.

    ``fonts=False`` skips the subsetting, which is the slow part, for tests
    that only look at the pages.
    """
    specs = tasks.available()
    content = load_content()
    version = app_version()

    clear(out)
    (out / TASK_DIR).mkdir(parents=True)

    written = [out / "index.html"]
    written[0].write_text(index_page(specs, content, version), encoding="utf-8")
    for i, spec in enumerate(specs):
        target = out / TASK_DIR / ("%s.html" % content[spec.id]["slug"])
        target.write_text(task_page(specs, content, i, version), encoding="utf-8")
        written.append(target)

    addresses = [""] + [page.relative_to(out).as_posix() for page in written[1:]]
    (out / "sitemap.xml").write_text(sitemap(addresses), encoding="utf-8")
    (out / "robots.txt").write_text(robots(), encoding="utf-8")
    shutil.copyfile(SITE / "style.css", out / "style.css")
    shutil.copyfile(ICON, out / "icon.png")
    shutil.copyfile(SHARE_CARD, out / SHARE_CARD.name)
    shutil.copytree(SITE / SHOT_DIR, out / SHOT_DIR)
    # GitHub Pages runs Jekyll over a published folder unless told not to.
    (out / ".nojekyll").write_text("", encoding="utf-8")
    if fonts:
        subset_fonts(out)
    return written


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT,
                        help="output folder (default: build/site)")
    args = parser.parse_args(argv)
    pages = build(args.out)
    # Relative where possible: the checkout usually sits under a path like
    # 陰陽師Onmyoji, which a cp1252 console cannot print.
    out = args.out.resolve()
    shown = out.relative_to(ROOT) if out.is_relative_to(ROOT) else out
    print("Wrote %d pages to %s" % (len(pages), shown.as_posix().encode("ascii", "replace").decode()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
