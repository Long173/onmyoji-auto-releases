"""The landing page: it must describe the app as it is, and build cleanly.

Most of the page is read out of the task registry, so the checks that matter
are that the hand-written part (site/content.toml) keeps up with it, and that
a build leaves no unfilled placeholder and no link to a page that is not there.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import build_site  # noqa: E402
import tasks  # noqa: E402

CONTENT = build_site.load_content()
SPECS = tasks.available()
SLUG = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


# ── content.toml keeps up with the registry ─────────────────────────────────

@pytest.mark.parametrize("spec", SPECS, ids=lambda s: s.id)
def test_every_task_has_a_page_entry(spec):
    entry = CONTENT.get(spec.id)
    assert entry, "add [tasks.%s] to site/content.toml" % spec.id
    for key in ("slug", "description", "where", "start"):
        assert str(entry.get(key, "")).strip(), "%s needs a %s" % (spec.id, key)
    assert entry.get("steps"), "%s needs steps" % spec.id
    assert entry.get("limits"), "%s needs limits" % spec.id


@pytest.mark.parametrize("spec", SPECS, ids=lambda s: s.id)
def test_every_option_has_a_sentence(spec):
    notes = CONTENT[spec.id].get("options", {})
    for field in build_site.described_fields(spec):
        assert notes.get(field.key, "").strip(), (
            "describe option %r of %s in site/content.toml" % (field.key, spec.id))


@pytest.mark.parametrize("task_id", sorted(CONTENT))
def test_content_names_nothing_the_app_does_not_have(task_id):
    spec = tasks.get(task_id)
    assert spec is not None and spec.is_available, (
        "site/content.toml describes %r, which the app does not offer" % task_id)
    keys = {f.key for f in build_site.described_fields(spec)}
    stale = set(CONTENT[task_id].get("options", {})) - keys
    assert not stale, "%s has notes for options it no longer has: %s" % (task_id, stale)


def test_slugs_are_unique_and_url_safe():
    slugs = [CONTENT[spec.id]["slug"] for spec in SPECS]
    assert len(set(slugs)) == len(slugs)
    assert all(SLUG.match(slug) for slug in slugs), slugs


# ── how options are shown ───────────────────────────────────────────────────

def test_a_toggle_shows_its_default_in_words():
    on = tasks.Field("x", tasks.TOGGLE, "X", default=True)
    off = tasks.Field("x", tasks.TOGGLE, "X", default=False)
    assert build_site.option_value(on) == ("Bật", "")
    assert build_site.option_value(off) == ("Tắt", "")


def test_a_number_shows_its_range_with_the_unit():
    field = tasks.Field("i", tasks.NUMBER, "I", default=2, minimum=1,
                        maximum=10, suffix=" giây")
    assert build_site.option_value(field) == ("2 giây", "1–10 giây")


def test_a_choice_names_the_alternatives_but_not_the_default_twice():
    field = tasks.Field("b", tasks.SEGMENTED, "B", ("5 hạt", "10 hạt"), "10 hạt")
    assert build_site.option_value(field) == ("10 hạt", "hoặc 5 hạt")


def test_a_dropdown_shows_its_first_and_last_choice():
    field = tasks.Field("c", tasks.DROPDOWN, "C",
                        ("Chương 1", "Chương 2", "Chương 3"), "Chương 3")
    assert build_site.option_value(field) == ("Chương 3", "Chương 1 – Chương 3")


def test_notes_and_keyless_rows_are_not_listed_as_options():
    listed = build_site.described_fields(tasks.get("realm_raid"))
    assert listed and all(f.kind != tasks.NOTE and f.key for f in listed)


# ── small helpers ───────────────────────────────────────────────────────────

def test_a_task_video_plays_on_the_page():
    spec = next(s for s in SPECS if s.video)
    block = build_site.video_block(spec)
    vid = build_site.video_id(spec.video)
    # The player itself, privacy-enhanced, as the frame's real source...
    assert 'src="https://www.youtube-nocookie.com/embed/%s?autoplay=1' % vid in block
    # ...but only a poster until it is clicked: no player loads on page open.
    assert "srcdoc=" in block and "hqdefault.jpg" in block
    assert "allowfullscreen" in block
    # And a way out for anybody whose browser will not play it here.
    assert 'href="%s"' % spec.video in block


def test_the_poster_cannot_break_out_of_its_attribute():
    spec = next(s for s in SPECS if s.video)
    srcdoc = re.search(r'srcdoc="([^"]*)"', build_site.video_block(spec)).group(1)
    assert "<" not in srcdoc and '"' not in srcdoc


def test_every_image_says_what_it_shows(site):
    from html import unescape

    _, pages = site
    for page in pages:
        # Unescaped so the poster inside the video frame's srcdoc counts too.
        images = re.findall(r"<img [^>]*>", unescape(page.read_text(encoding="utf-8")))
        assert images
        for image in images:
            assert re.search(r'alt="[^"]+"', image), (page.name, image)


def test_video_id_from_a_short_link():
    assert build_site.video_id("https://youtu.be/x82jNG8wTIk") == "x82jNG8wTIk"
    assert build_site.video_id("https://youtu.be/abc?t=4") == "abc"


def test_free_notice_keeps_every_word(monkeypatch):
    lead, tail = build_site.free_notice()
    assert lead + tail == build_site.contact.FREE_NOTICE
    monkeypatch.setattr(build_site.contact, "FREE_NOTICE", "Không có chỗ tách.")
    assert build_site.free_notice() == ("Không có chỗ tách.", "")


def test_version_is_the_apps_own():
    import theme

    assert build_site.app_version() == theme.APP_VERSION


def test_text_from_the_registry_is_escaped():
    spec = tasks.TaskSpec(id="realm_raid", name="<b>x</b>", kicker="K",
                          summary="a & b")
    html = build_site.task_cards([spec], CONTENT)
    assert "<b>x</b>" not in html and "&lt;b&gt;x&lt;/b&gt;" in html
    assert "a &amp; b" in html


def test_a_contact_address_is_a_link_on_the_page(monkeypatch):
    url = "https://www.facebook.com/someone"
    monkeypatch.setattr(build_site.contact, "CONTACTS",
                        (("Facebook", url), ("Code", "<1>")))
    block = build_site.contacts_block()
    assert '<a href="%s">facebook.com/someone</a>' % url in block
    assert "&lt;1&gt;" in block


def test_contacts_left_empty_render_nothing(monkeypatch):
    monkeypatch.setattr(build_site.contact, "CONTACTS", (("Tên", " "),))
    assert build_site.contacts_block() == ""


# ── the build ───────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("site")
    pages = build_site.build(out, fonts=False)
    return out, pages


def language_of(out, page):
    """'en' for a page under en/, 'vi' for the rest."""
    return "en" if page.relative_to(out).parts[0] == build_site.EN_DIR else "vi"


def content_of(language):
    with build_site.speaking(language):
        return build_site.load_content()


def test_one_page_per_task_and_a_home_page(site):
    out, pages = site
    assert out / "index.html" in pages and out / "en" / "index.html" in pages
    # Each language: a home page and a page per task.
    assert len(pages) == 2 * (1 + len(SPECS))
    for spec in SPECS:
        page = out / "tac-vu" / ("%s.html" % CONTENT[spec.id]["slug"])
        text = page.read_text(encoding="utf-8")
        assert spec.name in text and 'aria-current="page"' in text


def test_no_placeholder_survives(site):
    _, pages = site
    for page in pages:
        assert "${" not in page.read_text(encoding="utf-8"), page.name


def served(path):
    """The file a web server answers a link with: a folder means its index.html."""
    return path / "index.html" if path.is_dir() else path


def test_every_local_link_points_at_a_file(site):
    out, pages = site
    built_only_with_fonts = {"fonts"}
    for page in pages:
        text = page.read_text(encoding="utf-8")
        for target in re.findall(r'(?:href|src)="([^"]+)"', text):
            if target.startswith(("http://", "https://", "#", "data:")):
                continue
            path = served((page.parent / target.split("#", 1)[0]).resolve())
            if path.relative_to(out.resolve()).parts[0] in built_only_with_fonts:
                continue
            assert path.exists(), "%s links to missing %s" % (page.name, target)


def test_every_task_page_is_on_the_home_page(site):
    out, _ = site
    home = (out / "index.html").read_text(encoding="utf-8")
    for spec in SPECS:
        assert 'href="tac-vu/%s.html"' % CONTENT[spec.id]["slug"] in home


def head_of(page):
    return page.read_text(encoding="utf-8").split("</head>", 1)[0]


def meta(head, name):
    found = re.findall(r'<meta (?:name|property)="%s" content="([^"]*)">' % re.escape(name), head)
    assert len(found) == 1, "%s appears %d times" % (name, len(found))
    return found[0]


def test_every_page_has_its_own_title_and_description(site):
    _, pages = site
    heads = [head_of(page) for page in pages]
    titles = [re.search(r"<title>(.*?)</title>", head).group(1) for head in heads]
    descriptions = [meta(head, "description") for head in heads]
    assert len(set(titles)) == len(pages) and len(set(descriptions)) == len(pages)
    for title, description in zip(titles, descriptions):
        assert "auto" in title.lower() and "onmyoji" in title.lower(), title
        assert "auto onmyoji" in description.lower(), description
        # Longer is cut off in a search result, shorter wastes the line.
        assert 120 <= len(description) <= 160, (len(description), description)


def test_every_page_names_its_own_address_and_share_card(site):
    out, pages = site
    for page in pages:
        head = head_of(page)
        path = page.relative_to(out).as_posix().removesuffix("index.html")
        url = build_site.site_url() + path
        assert '<link rel="canonical" href="%s">' % url in head
        assert meta(head, "og:url") == url
        for name in ("title", "description", "image"):
            assert meta(head, "og:" + name) == meta(head, "twitter:" + name)
        assert meta(head, "twitter:card") == "summary_large_image"
        assert meta(head, "og:image") == build_site.site_url() + "share-card.png"
        assert '<html lang="%s">' % language_of(out, page) in head


def test_the_share_image_is_the_size_the_page_says(site):
    from struct import unpack

    out, pages = site
    width, height = unpack(">II", (out / "share-card.png").read_bytes()[16:24])
    head = head_of(pages[0])
    assert meta(head, "og:image:width") == str(width)
    assert meta(head, "og:image:height") == str(height)


def test_every_page_has_one_h1_and_names_the_game_in_vietnamese(site):
    out, pages = site
    for page in pages:
        body = page.read_text(encoding="utf-8").split("<body>", 1)[1]
        assert len(re.findall(r"<h1[ >]", body)) == 1, page.name
        assert "auto Onmyoji" in body, page.name
        if language_of(out, page) == "vi":
            assert "Âm Dương Sư" in body, page.name


def test_the_home_title_says_what_the_page_is_about(site):
    out, _ = site
    home = (out / "index.html").read_text(encoding="utf-8")
    title = re.sub(r"<[^>]+>", "", re.search(r"<h1.*?</h1>", home, re.DOTALL).group(0))
    assert "Auto Onmyoji PC" in title and "Game tự cày." in title


def test_every_task_card_has_a_heading(site):
    out, _ = site
    home = (out / "index.html").read_text(encoding="utf-8")
    cards = re.findall(r'<a class="task-card".*?</a>', home, re.DOTALL)
    assert len(cards) == len(SPECS)
    for spec, card in zip(SPECS, cards):
        assert "<h3>%s</h3>" % build_site.e(spec.name) in card


def test_the_home_page_describes_the_app_to_search_engines(site):
    out, pages = site
    [data] = [d for d in structured(out / "index.html")
              if d["@type"] == "SoftwareApplication"]
    assert data["applicationCategory"] == "GameApplication"
    assert "Windows" in data["operatingSystem"]
    assert data["softwareVersion"] == build_site.app_version()
    assert data["url"] == build_site.site_url()
    assert data["offers"]["price"] == "0"
    # Nobody has rated it, so the page must not say so.
    assert "aggregateRating" not in data and "review" not in data


def test_the_download_button_hands_over_the_zip_itself(site):
    """The release page asked people to find the .zip under Assets, and many
    asked how. Every download button is the file of the version described."""
    out, pages = site
    version = build_site.app_version()
    url = build_site.zip_url(version)
    assert url == "%s/releases/download/v%s/OnmyojiTool-%s.zip" % (
        build_site.updater.REPO_URL, version, version)
    for page in pages:
        text = page.read_text(encoding="utf-8")
        buttons = re.findall(r'<a class="btn[^"]*" href="([^"]*)">(?:T\u1ea3i (?:v\u1ec1|b\u1ea3n)|Download(?! APK))', text)
        assert buttons and set(buttons) == {url}, page.name
        assert "/releases/latest\"" not in text.split("<main", 1)[0], page.name


def test_the_zip_is_named_as_the_release_tool_names_it():
    import publish_release

    version = build_site.app_version()
    owner, repo = build_site.updater.GITHUB_OWNER, build_site.updater.GITHUB_REPO
    assert build_site.zip_url(version) == publish_release.guessed_url(
        owner, repo, "v" + version, "%s-%s.zip" % (publish_release.ASSET_STEM, version))


def test_the_site_lives_at_its_own_domain():
    """A folder of long173.github.io was named "GitHub Pages documentation" on
    Google: a site name is only ever read at the root of a domain."""
    assert build_site.site_url() == "https://onmyojitool.id.vn/"


def test_the_home_page_tells_search_engines_the_site_name(site):
    out, _ = site
    [data] = [d for d in structured(out / "index.html") if d["@type"] == "WebSite"]
    assert data["name"] == "Onmyoji Tool"
    assert data["url"] == build_site.site_url()
    for page in (out / "tac-vu").glob("*.html"):
        assert not [d for d in structured(page) if d["@type"] == "WebSite"], page.name


def structured(path):
    import json

    return [json.loads(block) for block in re.findall(
        r'<script type="application/ld\+json">(.*?)</script>', head_of(path), re.DOTALL)]


def videos_in(path):
    return [data for data in structured(path) if data["@type"] == "VideoObject"]


def assert_video(data, url):
    from datetime import datetime

    vid = build_site.video_id(url)
    assert data["embedUrl"] == "https://www.youtube.com/embed/%s" % vid
    assert vid in data["thumbnailUrl"] and data["url"] == url
    assert data["name"].strip() and data["description"].strip()
    # Google lists no video without a date, and wants one with its zone.
    assert datetime.fromisoformat(data["uploadDate"]).tzinfo is not None


@pytest.mark.parametrize("spec", [s for s in SPECS if s.video], ids=lambda s: s.id)
def test_every_task_video_has_its_upload_date(spec):
    assert CONTENT[spec.id].get("video_date"), (
        "copy the upload date of %s into [tasks.%s] video_date" % (spec.video, spec.id))


def test_every_task_page_tells_search_engines_about_its_video(site):
    out, _ = site
    for spec in SPECS:
        page = out / build_site.TASK_DIR / ("%s.html" % CONTENT[spec.id]["slug"])
        found = videos_in(page)
        if not spec.video:
            assert not found, spec.id
            continue
        assert len(found) == 1, spec.id
        assert_video(found[0], spec.video)
        assert spec.name in found[0]["name"]


def test_the_home_page_tells_search_engines_about_the_android_video(site):
    out, _ = site
    found = videos_in(out / "index.html")
    assert len(found) == 1
    assert_video(found[0], build_site.load_android()["video"])


@pytest.mark.parametrize("spec", SPECS, ids=lambda s: s.id)
def test_every_task_has_a_picture_of_its_screen(spec):
    entry = CONTENT[spec.id]
    assert str(entry.get("shot", "")).strip(), "%s needs a shot caption" % spec.id
    assert (build_site.SITE / build_site.SHOT_DIR / ("%s.webp" % entry["slug"])).exists(), (
        "capture site/shots/%s.webp" % entry["slug"])


def test_every_task_page_shows_its_screen_with_a_description(site):
    out, _ = site
    for spec in SPECS:
        entry = CONTENT[spec.id]
        text = (out / build_site.TASK_DIR / ("%s.html" % entry["slug"])).read_text(encoding="utf-8")
        img = re.search(r'<img src="\.\./shots/%s\.webp"[^>]*>' % re.escape(entry["slug"]), text)
        assert img, spec.id
        assert 'alt="%s"' % build_site.e(entry["shot"]) in img.group(0)
        # Sized, so the page does not jump when it arrives; lazy, as it sits
        # below the fold.
        assert 'width="' in img.group(0) and 'loading="lazy"' in img.group(0)


def test_no_page_links_home_as_index_html(site):
    """Home's address is its folder; index.html is the same page by another name."""
    _, pages = site
    for page in pages:
        assert 'index.html"' not in page.read_text(encoding="utf-8"), page.name
        assert "index.html#" not in page.read_text(encoding="utf-8"), page.name


def test_every_page_is_counted_without_cookies(site):
    """GoatCounter: page views only, no cookie, so no consent banner is needed.
    Loaded async at the end of the body, so it never holds the page up."""
    _, pages = site
    tag = ('<script data-goatcounter="https://onmyoji-tool.goatcounter.com/count" '
           'async src="https://gc.zgo.at/count.js"></script>')
    for page in pages:
        text = page.read_text(encoding="utf-8")
        assert text.count(tag) == 1, page.name
        assert text.index(tag) > text.index("</main>"), page.name


def test_structured_data_cannot_close_its_own_element():
    block = build_site.software_schema("a</script><b>", "1")
    assert block.count("</script>") == 1 and block.rstrip().endswith("</script>")


def test_the_sitemap_lists_every_page_by_its_canonical_address(site):
    from xml.etree import ElementTree

    out, pages = site
    root = ElementTree.parse(out / "sitemap.xml").getroot()
    space = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
    listed = [loc.text for loc in root.iter(space + "loc")]
    canonical = [re.search(r'<link rel="canonical" href="([^"]+)"', head_of(page)).group(1)
                 for page in pages]
    assert root.tag == space + "urlset"
    assert listed == canonical


def test_robots_points_at_the_sitemap(site):
    out, _ = site
    lines = (out / "robots.txt").read_text(encoding="utf-8").splitlines()
    assert "Sitemap: %ssitemap.xml" % build_site.site_url() in lines
    assert "User-agent: *" in lines and not any(l.startswith("Disallow") for l in lines)


def test_every_page_body_links_home_or_to_the_tasks_and_to_the_repo(site):
    out, pages = site
    repo = build_site.updater.REPO_URL
    for page in pages:
        main = page.read_text(encoding="utf-8").split("<main", 1)[1].split("</main>", 1)[0]
        assert re.search(r'<a [^>]*href="%s">[^<]*GitHub' % re.escape(repo), main), page.name
        if page.name != "index.html":
            assert 'href="../"' in main, page.name


def test_the_home_page_names_each_task_as_a_link():
    links = build_site.task_links(SPECS, CONTENT)
    for spec in SPECS:
        assert '<a href="tac-vu/%s.html">%s</a>' % (
            CONTENT[spec.id]["slug"], build_site.e(spec.name)) in links


def test_the_readme_links_to_the_site():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "](%s)" % build_site.site_url() in readme
    for spec in SPECS:
        assert "](%stac-vu/%s.html)" % (build_site.site_url(), CONTENT[spec.id]["slug"]) in readme


def test_the_home_page_offers_the_android_app_with_its_video(site):
    out, _ = site
    text = (out / "index.html").read_text(encoding="utf-8")
    android = build_site.load_android()
    section = text.split('<section id="android"')[1].split("</section>")[0]
    assert 'href="%s"' % build_site.apk_url(android["version"]) in section
    assert build_site.video_id(android["video"]) in section
    assert 'href="./#android"' in text


def test_the_apk_address_is_the_one_that_was_published():
    # The Android app has a release of its own, never marked latest, so its
    # address carries its own version and not the Windows app's.
    assert build_site.apk_url("3.40") == (
        build_site.updater.REPO_URL
        + "/releases/download/android-3.40/OnmyojiTool-Android-3.40.apk")


def test_the_readme_offers_the_same_apk_as_the_site():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    android = build_site.load_android()
    assert build_site.apk_url(android["version"]) in readme
    assert android["video"] in readme


def test_the_home_page_keeps_its_search_console_tag(site):
    # Google re-checks it: without the tag the site's owner loses access to
    # its Search Console property.
    out, _ = site
    assert meta(head_of(out / "index.html"), "google-site-verification")


def test_pages_jekyll_is_switched_off(site):
    out, _ = site
    assert (out / ".nojekyll").exists()


def test_every_anchor_link_lands_on_an_id(site):
    out, pages = site
    for page in pages:
        text = page.read_text(encoding="utf-8")
        for target, anchor in re.findall(r'href="([^"#]*)#([^"]+)"', text):
            if target.startswith(("http://", "https://")):
                continue
            landing = served(page.parent / target) if target else page
            assert 'id="%s"' % anchor in landing.read_text(encoding="utf-8"), (
                "%s links to #%s, which %s does not have" % (page.name, anchor, landing.name))


def fonts_made():
    """What a build puts in fonts/."""
    return {"%s.%s" % (name, flavor) for name in build_site.SITE_FONTS
            for flavor in build_site.FONT_FLAVORS}


def test_the_stylesheet_asks_only_for_fonts_the_build_makes():
    css = (build_site.SITE / "style.css").read_text(encoding="utf-8")
    wanted = set(re.findall(r'url\("fonts/([^"]+)"\)', css))
    wanted |= set(re.findall(r'fonts/([^"]+)"', build_site.font_preloads("")))
    # Equal, not a subset: a font built but never asked for is dead weight.
    assert wanted == fonts_made(), wanted ^ fonts_made()


def test_the_stylesheet_asks_for_no_weight_the_site_does_not_ship():
    # A weight without its own file is faked by the browser. The Mincho marks
    # are exempt: they are set in the system's font, not one of the site's.
    css = (build_site.SITE / "style.css").read_text(encoding="utf-8")
    rules = css.split(":root {", 1)[1]
    for rule in re.findall(r"\{[^{}]*\}", rules):
        if "font-weight: 400" in rule or "font-weight" not in rule or "--mincho" in rule:
            continue
        assert "font-weight: 600" in rule and "--serif-display" in rule, rule


def test_every_font_face_swaps_and_offers_woff2_first():
    css = (build_site.SITE / "style.css").read_text(encoding="utf-8")
    faces = re.findall(r"@font-face \{[^}]*\}", css)
    assert faces
    for face in faces:
        assert "font-display: swap" in face, face
        assert re.search(r'src: url\("fonts/([^"]+)\.woff2"\) format\("woff2"\), '
                         r'url\("fonts/\1\.woff"\) format\("woff"\)', face), face


def test_every_page_preloads_the_first_screens_fonts(site):
    out, pages = site
    for page in pages:
        links = re.findall(r'<link rel="preload" href="([^"]+)" as="font" '
                           r'type="font/woff2" crossorigin>', head_of(page))
        # Resolved from the page itself: a task page sits one folder down.
        assert [(page.parent / link).resolve() for link in links] == [
            (out / "fonts" / (name + ".woff2")).resolve()
            for name in build_site.SITE_FONTS]


def test_the_home_page_answers_every_question(site):
    out, _ = site
    text = (out / "index.html").read_text(encoding="utf-8")
    faq = build_site.load_faq()
    assert faq and text.count('<details class="qa"') == len(faq)
    for entry in faq:
        assert "<summary>%s</summary>" % build_site.e(entry["q"]) in text


@pytest.mark.parametrize("language", list(build_site.i18n.OPTIONS))
def test_a_task_page_answers_its_own_questions(site, language):
    out, _ = site
    with build_site.speaking(language):
        content = build_site.load_content()
        asked = {t: entry["faq"] for t, entry in content.items() if entry.get("faq")}
        assert set(asked) >= {"duel", "secret_zone", "demon_duel"}
        for task_id, entry in content.items():
            text = (out / build_site.task_path(entry["slug"])).read_text(encoding="utf-8")
            questions = asked.get(task_id, [])
            assert text.count('<details class="qa"') == len(questions), task_id
            for question in questions:
                assert "<summary>%s</summary>" % build_site.e(question["q"]) in text


def test_both_languages_ask_the_same_number_of_task_questions():
    counts = []
    for language in build_site.i18n.OPTIONS:
        with build_site.speaking(language):
            counts.append({t: len(entry.get("faq", []))
                           for t, entry in build_site.load_content().items()})
    assert counts[0] == counts[1]


def test_the_install_note_links_to_the_question_that_answers_it(site):
    # An id nobody has would leave the reader where they were, with no error.
    out, _ = site
    text = (out / "index.html").read_text(encoding="utf-8")
    question = next(entry for entry in build_site.load_faq() if entry.get("id") == "cai-apk")
    assert '<a href="#%s">Xem cách làm</a>' % question["id"] in text
    assert '<details class="qa" id="%s"><summary>%s' % (
        question["id"], build_site.e(question["q"])) in text


def test_an_answer_quotes_the_setting_by_the_apps_own_label(site):
    out, _ = site
    label = next(f.label for f in tasks.APP_FIELDS if f.key == "pause_while_hovering")
    assert build_site.e(label) in (out / "index.html").read_text(encoding="utf-8")


def test_the_file_check_names_this_version_and_the_manifest(site):
    out, _ = site
    text = (out / "index.html").read_text(encoding="utf-8")
    assert r"Get-FileHash .\%s-%s.zip" % (build_site.ASSET_STEM, build_site.app_version()) in text
    assert 'href="%s"' % build_site.updater.DEFAULT_MANIFEST_URL in text


def test_a_problem_is_reported_through_a_contact_that_can_be_clicked(monkeypatch):
    entry = [{"q": "?", "a": "qua ${contact}."}]
    url = "https://www.facebook.com/someone"
    monkeypatch.setattr(build_site.contact, "CONTACTS", (("Code", "1"), ("Facebook", url)))
    assert 'qua <a href="%s">Facebook</a>.' % url in build_site.faq_block(entry, "9.9")
    monkeypatch.setattr(build_site.contact, "CONTACTS", (("Code", "1"),))
    assert "qua liên hệ ở cuối trang." in build_site.faq_block(entry, "9.9")


def test_a_question_is_escaped_and_an_unknown_placeholder_stops_the_build():
    html = build_site.faq_block([{"q": "<b>?", "a": "a & b"}], "9.9")
    assert "&lt;b&gt;?" in html and "a &amp; b" in html
    with pytest.raises(KeyError):
        build_site.faq_block([{"q": "?", "a": "${nothing}"}], "9.9")


def test_the_hotkeys_the_page_names_are_the_apps():
    # The page promises F1 pauses and F2 stops every window. They are bound in
    # the main window, not declared anywhere the build could read them from.
    source = (ROOT / "src" / "ui" / "auto_window.py").read_text(encoding="utf-8")
    assert 'QKeySequence("F1"), self, self._toggle_pause_all' in source
    assert 'QKeySequence("F2"), self, self._on_stop_all' in source


def test_the_invite_default_comes_from_the_app(site):
    out, _ = site
    page = out / "tac-vu" / ("%s.html" % CONTENT[SPECS[0].id]["slug"])
    text = page.read_text(encoding="utf-8")
    assert "mặc định %s" % tasks.REFUSE in text
    assert tasks.ACCEPT in text, "the page should say the invite can be accepted"


def test_the_hero_drawing_only_shows_tasks_the_app_has():
    for _, task_id, _, _ in build_site.MOCK_CARDS:
        assert tasks.is_available(task_id), task_id


def test_a_missing_hero_task_stops_the_build(monkeypatch):
    monkeypatch.setattr(build_site, "MOCK_CARDS", (("w", "da_xoa", True, ""),))
    with pytest.raises(SystemExit):
        build_site.mock_cards()


# A folder of its own: tmp_path already holds the isolated settings file.

def test_a_rebuild_replaces_the_previous_one(tmp_path):
    out = tmp_path / "site"
    build_site.build(out, fonts=False)
    stale = out / "tac-vu" / "da-xoa.html"
    stale.write_text("old", encoding="utf-8")
    build_site.build(out, fonts=False)
    assert not stale.exists()
    assert (out / "index.html").exists()


def test_a_folder_that_is_not_a_build_is_never_emptied(tmp_path):
    out = tmp_path / "site"
    out.mkdir()
    keep = out / "ghi-chu.txt"
    keep.write_text("của người dùng", encoding="utf-8")
    with pytest.raises(SystemExit):
        build_site.build(out, fonts=False)
    assert keep.exists()


def test_the_checkout_itself_is_never_emptied():
    with pytest.raises(SystemExit):
        build_site.clear(ROOT)
    with pytest.raises(SystemExit):
        build_site.clear(ROOT.parent)


def test_fonts_are_cut_down_to_the_page(tmp_path):
    pytest.importorskip("fontTools")
    pytest.importorskip("brotli")
    build_site.subset_fonts(tmp_path)
    fonts = list((tmp_path / "fonts").iterdir())
    assert {p.name for p in fonts} == fonts_made()
    signatures = {".woff2": b"wOF2", ".woff": b"wOFF"}
    for font in fonts:
        source = build_site.FONTS / (font.stem + ".ttf")
        assert font.stat().st_size < source.stat().st_size
        assert font.read_bytes()[:4] == signatures[font.suffix], font.name
    for name in build_site.SITE_FONTS:
        small, large = (tmp_path / "fonts" / (name + ext) for ext in (".woff2", ".woff"))
        assert small.stat().st_size < large.stat().st_size


def test_fonts_without_brotli_stop_the_build(tmp_path, monkeypatch):
    import importlib.util

    monkeypatch.setattr(importlib.util, "find_spec", lambda name: None)
    with pytest.raises(SystemExit):
        build_site.subset_fonts(tmp_path)


def test_every_page_says_it_runs_on_steam_and_on_emulators(site):
    # Every task runs on both; a visitor on either should not have to guess.
    out, pages = site
    for page in pages:
        text = page.read_text(encoding="utf-8")
        emulator = "emulator" if language_of(out, page) == "en" else "giả lập"
        assert "Steam" in text and emulator in text, page.name


def test_the_home_page_says_invites_are_answered_either_way(site):
    out, _ = site
    text = (out / "index.html").read_text(encoding="utf-8")
    assert "lời mời truy" in text.lower()
    assert tasks.ACCEPT in text and tasks.REFUSE in text


def test_a_task_shows_its_extra_tags(site):
    out, _ = site
    text = (out / "tac-vu" / "event.html").read_text(encoding="utf-8")
    assert '<span class="chip">Auto Click</span>' in text


def test_every_page_header_lists_every_task(site):
    out, pages = site
    for page in pages:
        language = language_of(out, page)
        content = content_of(language)
        header = page.read_text(encoding="utf-8").split("</header>", 1)[0]
        for spec in SPECS:
            slug = content[spec.id]["slug"]
            with build_site.speaking(language):
                name = build_site.e(build_site.tr(spec.name))
            assert "%s.html\"" % slug in header and name in header, (page.name, spec.id)


@pytest.mark.parametrize("task_id", [s.id for s in SPECS])
def test_every_task_has_its_name_in_kanji(task_id):
    # The page's Japanese marks are the game's own names for each mode.
    kanji = CONTENT[task_id].get("kanji", "")
    assert kanji and all("\u3040" <= ch <= "\u9fff" for ch in kanji), task_id


def test_the_kanji_marks_are_decoration_not_text(site):
    # A screen reader would spell them out one character at a time.
    _, pages = site
    for page in pages:
        for mark in re.findall(r'<span class="(?:kanji-mark|seal)"[^>]*>', page.read_text(encoding="utf-8")):
            assert 'aria-hidden="true"' in mark, page.name


def test_a_running_clock_carries_its_seconds_and_a_plain_fallback():
    spec = tasks.get("realm_raid")
    html = build_site.mock_count(spec, True, "00:42:10")
    assert 'class="count clock"' in html and "--from: 2530" in html
    assert '<span class="still">00:42:10</span>' in html


def test_a_running_tally_carries_its_start_and_label():
    spec = tasks.get("souls")
    html = build_site.mock_count(spec, True, "18")
    assert "--from: 18" in html and 'data-label="%s"' % spec.progress_label in html
    assert "18 %s" % spec.progress_label in html


def test_an_idle_card_shows_nothing_moving():
    assert build_site.mock_count(tasks.get("beans"), False, "") == ""


def contrast(one, other):
    """WCAG's contrast ratio between two #rrggbb colours."""
    def luminance(colour):
        parts = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        linear = [p / 12.92 if p <= 0.03928 else ((p + 0.055) / 1.055) ** 2.4 for p in parts]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]
    light, dark = sorted((luminance(one), luminance(other)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def test_small_text_stands_out_from_every_ground():
    css = (build_site.SITE / "style.css").read_text(encoding="utf-8")
    colour = dict(re.findall(r"--([\w-]+): (#[0-9a-f]{6});", css))
    for text in ("text-label", "text-dim", "text-muted", "text-nav", "accent"):
        for ground in ("page", "chrome", "inset", "card"):
            ratio = contrast(colour[text], colour[ground])
            assert ratio >= 4.5, "%s on %s is %.2f:1" % (text, ground, ratio)


def test_every_animation_stops_for_reduced_motion():
    css = (build_site.SITE / "style.css").read_text(encoding="utf-8")
    block = css.split("prefers-reduced-motion: reduce", 1)[1].split("}", 2)
    assert "animation: none" in "".join(block[:2])


# ── the English pages ───────────────────────────────────────────────────────

CONTENT_EN = content_of("en")


@pytest.mark.parametrize("spec", SPECS, ids=lambda s: s.id)
def test_every_task_has_an_english_entry(spec):
    entry = CONTENT_EN.get(spec.id)
    assert entry, "add [tasks.%s] to site/content.en.toml" % spec.id
    for key in ("slug", "description", "where", "start", "shot", "kanji"):
        assert str(entry.get(key, "")).strip(), "%s needs a %s" % (spec.id, key)
    assert entry.get("steps") and entry.get("limits"), spec.id
    if spec.video:
        assert entry.get("video_date") == CONTENT[spec.id]["video_date"]


@pytest.mark.parametrize("spec", SPECS, ids=lambda s: s.id)
def test_every_option_has_an_english_sentence(spec):
    notes = CONTENT_EN[spec.id].get("options", {})
    keys = {f.key for f in build_site.described_fields(spec)}
    assert keys == {k for k, v in notes.items() if v.strip()}, spec.id


def test_english_content_names_nothing_the_app_does_not_have():
    assert set(CONTENT_EN) == set(CONTENT)


def test_english_slugs_are_unique_and_url_safe():
    slugs = [CONTENT_EN[spec.id]["slug"] for spec in SPECS]
    assert len(set(slugs)) == len(slugs)
    assert all(SLUG.match(slug) for slug in slugs), slugs


def test_both_languages_ask_the_same_questions():
    with build_site.speaking("en"):
        english = build_site.load_faq()
    vietnamese = build_site.load_faq()
    assert len(english) == len(vietnamese)
    assert [bool(q.get("id")) for q in english] == [bool(q.get("id")) for q in vietnamese]


def test_both_languages_fill_the_same_templates():
    for name in ("page.html", "index.html", "task.html"):
        mine = set(re.findall(r"\$\{(\w+)\}", (build_site.TEMPLATES / name).read_text(encoding="utf-8")))
        theirs = set(re.findall(r"\$\{(\w+)\}",
                                (build_site.TEMPLATES / "en" / name).read_text(encoding="utf-8")))
        assert mine == theirs, (name, mine ^ theirs)


def alternates_of(page):
    return dict(re.findall(r'<link rel="alternate" hreflang="([\w-]+)" href="([^"]+)">',
                           head_of(page)))


def canonical_of(page):
    return re.search(r'<link rel="canonical" href="([^"]+)"', head_of(page)).group(1)


def test_every_page_names_itself_and_its_translation_both_ways(site):
    out, pages = site
    by_url = {canonical_of(page): page for page in pages}
    for page in pages:
        found = alternates_of(page)
        assert set(found) == {"vi", "en", "x-default"}, page
        assert found[language_of(out, page)] == canonical_of(page)
        assert found["x-default"] == found["vi"]
        # The other page says the same, or Google ignores both.
        other = by_url[found["en" if language_of(out, page) == "vi" else "vi"]]
        assert alternates_of(other) == found


def test_every_page_links_to_its_translation(site):
    out, pages = site
    for page in pages:
        header = page.read_text(encoding="utf-8").split("</header>", 1)[0]
        other = "vi" if language_of(out, page) == "en" else "en"
        href = re.search(r'<a href="([^"]+)" hreflang="%s"' % other, header).group(1)
        target = served((page.parent / href).resolve())
        assert canonical_of(target) == alternates_of(page)[other], page


def test_the_english_pages_are_in_english(site):
    out, pages = site
    vietnamese = re.compile("[ăâđêôơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]",
                            re.IGNORECASE)
    for page in pages:
        if language_of(out, page) != "en":
            continue
        text = re.sub(r"<script.*?</script>", "", page.read_text(encoding="utf-8"), flags=re.S)
        text = text.replace("TIẾNG VIỆT", "")
        assert not vietnamese.search(text), (page, vietnamese.search(text))


def test_the_english_task_pages_show_the_same_pictures(site):
    out, _ = site
    for spec in SPECS:
        page = out / "en" / "tasks" / ("%s.html" % CONTENT_EN[spec.id]["slug"])
        text = page.read_text(encoding="utf-8")
        assert '<img src="../../shots/%s.webp"' % CONTENT[spec.id]["slug"] in text
