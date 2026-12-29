"""What the app can automate, declared in one place.

This module is the extension point. Adding an automation means adding a
:class:`TaskSpec` here plus a worker class it can build — the sidebar, the
config panel, the queue chips, the settings persistence and the start/stop
plumbing all read from this registry, so none of the UI files need touching.

A worker is any object with this shape (``realm_raid.RealmRaidWorker`` is the
reference implementation)::

    start()  stop()  join(timeout)  is_alive()
    pause()  resume()  is_paused
    elapsed_seconds   -> float  running time, excluding pauses
    latest_frame()    -> frame or None, for the window thumbnail

    progress          -> int    OPTIONAL. Units of work done. Declare it only
                                alongside a ``progress_label``, and only when
                                the number is actually trustworthy — a count
                                that quietly drifts from reality is worse than
                                no count. Realm Raid has none: it could only be
                                inferred from reward panels, which are missed
                                whenever one is skipped or matched late.

``build`` is what turns a config dict into one of those. A spec with no
``build`` is *declared but not implemented*: it shows in the sidebar so the
shape of the app is visible, and the UI refuses to start it rather than
pretending to run something.

Settings come in two layers, both declared as :class:`Field` tuples so both get
their controls generated for free:

* ``APP_FIELDS`` — things true of the whole app, whichever task is running. The
  reply to a co-op Wanted Quest invite lives here because that dialog blocks
  every task, not just the one that happened to open it.
* ``TaskSpec.fields`` — settings that only mean something to that task.

The manager hands a worker the app layer with the task layer merged on top, so
a builder just reads ``config[key]`` and does not care which layer it came
from. A task key must never shadow an app key; a test enforces that.

Nothing here imports Qt.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple

import game_client
import geometry
import i18n
import realm_raid

# ── field kinds ─────────────────────────────────────────────────────────────

SEGMENTED = "segmented"   # a row of mutually exclusive chips
DROPDOWN = "dropdown"     # one of many options, too many for a row of chips
TOGGLE = "toggle"         # a checkbox
NUMBER = "number"         # a spin box
POINT = "point"           # a click position, picked off a live screenshot
POINT_LIST = "point_list"  # click positions in order, each with its own wait
NOTE = "note"             # explanatory prose, no value
HOTKEY = "hotkey"         # a system-wide key combination


@dataclass(frozen=True)
class Field:
    """One control in a task's config panel."""

    key: str
    kind: str
    label: str
    options: Tuple[str, ...] = ()
    default: Any = None
    # NUMBER only. `special` is the text shown *instead of* the minimum value —
    # Qt's own idiom for "this end of the range means something else", which
    # avoids documenting a magic number the user cannot see.
    minimum: int = 0
    maximum: int = 999
    special: str = ""
    # NUMBER only. Drawn inside the box after the value, so the unit travels
    # with the number instead of having to be worked into the label.
    suffix: str = ""
    # Settings that differ per game window rather than per task. A co-op room
    # has exactly one leader, so "which role is this window" cannot be one value
    # shared by every window running the task. These render on each window's
    # card instead of the task's config panel.
    per_window: bool = False
    # ``(key, value)``: this control is greyed out while that other field holds
    # that value. Lets "run forever" switch off the count it would ignore,
    # rather than leaving a live-looking number that does nothing.
    disabled_when: Tuple[Any, ...] = ()

    @property
    def holds_value(self) -> bool:
        return self.kind != NOTE


Builder = Callable[..., Any]

TRUE_WORDS = ("1", "true", "yes", "on")


def as_bool(value: Any) -> bool:
    """Read a toggle from whatever the settings store handed back.

    QSettings answers differently per backend: an INI file returns a real
    ``bool``, but the Windows registry — which is what the packaged app uses —
    returns the string ``'false'``. Plain ``bool('false')`` is ``True``, so a
    setting the user turned *off* would come back *on* after a restart.
    """
    if isinstance(value, str):
        return value.strip().lower() in TRUE_WORDS
    return bool(value)


def as_point(value: Any, default: Tuple[int, int]) -> Tuple[int, int]:
    """Read a click position from whatever the settings store handed back.

    Three shapes have to be accepted, because the backends disagree: an INI
    file gives back a real list of ints, the Windows registry — which is what
    the packaged app uses — gives a list of *strings*, and a value it decided
    to flatten comes back as one comma-joined string. A point that fails to
    parse falls back to the default rather than to (0, 0), which would click
    the top-left corner of the game.

    Clamped to the reference client area on the way through. A point outside it
    could only come from a corrupted setting, and clicking off-window does
    nothing at all — silently, which is the worst way for this to fail.
    """
    parts: Any = value
    if isinstance(value, str):
        parts = value.replace("(", "").replace(")", "").split(",")
    try:
        x, y = (int(str(part).strip()) for part in tuple(parts)[:2])
    except (TypeError, ValueError):
        return default
    width, height = geometry.REFERENCE_CLIENT_SIZE
    return (max(0, min(width - 1, x)), max(0, min(height - 1, y)))


# ── click sequences ─────────────────────────────────────────────────────────
#
# A POINT_LIST is stored as plain text, "x,y,wait;x,y,wait", for the reason the
# single POINT is: QSettings pickles a tuple, and a pickle ties the setting to
# the PyQt version that wrote it. Text can also be read and fixed by hand.

Step = Tuple[int, int, float]

STEP_WAIT_DEFAULT = 2.0
# Half a second is the event clicker's floor too: below it a press can land
# while the game is still drawing the screen the previous press opened.
STEP_WAIT_RANGE = (0.5, 60.0)
MAX_STEPS = 20


def as_steps(value: Any) -> Tuple[Step, ...]:
    """Read a click sequence from whatever the settings store handed back.

    The registry can return a comma-separated value as a list of strings, the
    same flattening :func:`as_point` copes with, so a list is joined back into
    the text it came from before parsing. A step that does not parse is
    dropped, not defaulted: a made-up point in the middle of a sequence clicks
    somewhere nobody chose. Points are clamped to the reference client area and
    waits to :data:`STEP_WAIT_RANGE`.
    """
    if value is None:
        return ()
    if isinstance(value, (list, tuple)):
        if value and all(isinstance(v, (list, tuple)) for v in value):
            value = ";".join(",".join(str(p) for p in v) for v in value)
        else:
            value = ",".join(str(v) for v in value)
    width, height = geometry.REFERENCE_CLIENT_SIZE
    low, high = STEP_WAIT_RANGE
    steps = []
    for chunk in str(value).split(";"):
        parts = [p.strip() for p in chunk.replace("(", "").replace(")", "").split(",")]
        if len(parts) < 2 or not parts[0]:
            continue
        try:
            x, y = int(parts[0]), int(parts[1])
            wait = float(parts[2]) if len(parts) > 2 and parts[2] else STEP_WAIT_DEFAULT
        except ValueError:
            continue
        if wait != wait:  # NaN
            wait = STEP_WAIT_DEFAULT
        steps.append((max(0, min(width - 1, x)), max(0, min(height - 1, y)),
                      round(max(low, min(high, wait)), 1)))
        if len(steps) >= MAX_STEPS:
            break
    return tuple(steps)


def steps_text(steps: Any) -> str:
    """The stored form of a click sequence — see :func:`as_steps`."""
    return ";".join("%d,%d,%.1f" % step for step in as_steps(steps))


@dataclass(frozen=True)
class TaskSpec:
    """One automation: how it is described, configured and started."""

    id: str
    name: str
    kicker: str
    summary: str
    # Empty means this task reports no count, so no counter is shown for it.
    progress_label: str = ""
    fields: Tuple[Field, ...] = ()
    build: Optional[Builder] = None
    todo: str = ""
    # A tutorial for the task, linked from its page header. Hosted on YouTube
    # rather than shipped: a video in the bundle would add tens of MB to every
    # download, and a link can be re-recorded without a release.
    video: str = ""
    # True for a task that only ever finishes by reaching a target the user set
    # (Souls: "Dừng sau N"). Its finish is announced whatever the app-wide
    # "Thông báo khi xong" says — whoever set the count and walked away is
    # waiting to hear it is done. Stop is not a finish, so never announced.
    announces_finish: bool = False
    # True once the task has pictures of the Japanese client (screenshots/jp),
    # or reads no pictures at all. Without them it would sit in front of
    # screens it cannot recognise, so Start says so instead.
    on_japanese: bool = False
    # The same for the mainland Chinese client (screenshots/cn).
    on_chinese: bool = False

    def runs_on(self, client: str) -> bool:
        """Whether this task can read the screens of that server's client."""
        return {game_client.JAPAN: self.on_japanese,
                game_client.CHINA: self.on_chinese}.get(client, True)

    @property
    def is_available(self) -> bool:
        """False for a task that is declared but has no worker behind it."""
        return self.build is not None

    @property
    def counts_progress(self) -> bool:
        """Whether this task has a number worth putting on a card."""
        return bool(self.progress_label)

    @property
    def shared_fields(self) -> Tuple[Field, ...]:
        """Settings on the task's own panel — one value for every window."""
        return tuple(f for f in self.fields if not f.per_window)

    @property
    def window_fields(self) -> Tuple[Field, ...]:
        """Settings that live on each window's card, one value per window."""
        return tuple(f for f in self.fields if f.per_window and f.holds_value)

    def defaults(self) -> Dict[str, Any]:
        return defaults_for(self.fields)

    def coerce(self, stored: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        return coerce_fields(self.fields, stored)


def defaults_for(fields: Tuple[Field, ...]) -> Dict[str, Any]:
    return {f.key: f.default for f in fields if f.holds_value}


def coerce_fields(
    fields: Tuple[Field, ...], stored: Optional[Dict[str, Any]]
) -> Dict[str, Any]:
    """Merge saved settings over the defaults.

    Unknown keys are dropped and a value no longer offered falls back to the
    default, so a settings file written by an older build cannot feed a stale
    option into a worker.
    """
    config = defaults_for(fields)
    for f in fields:
        if not f.holds_value or not stored or f.key not in stored:
            continue
        value = stored[f.key]
        if f.kind in (SEGMENTED, DROPDOWN) and value not in f.options:
            continue
        if f.kind == HOTKEY:
            # Kept as typed rather than validated here. An unusable combination
            # is reported when it is registered, by the code that finds out —
            # quietly rewriting somebody's setting to the default would take
            # away the only clue about why their key stopped working.
            config[f.key] = str(value or "").strip()
            continue
        if f.kind == TOGGLE:
            value = as_bool(value)
        if f.kind == POINT:
            config[f.key] = as_point(value, f.default)
            continue
        if f.kind == POINT_LIST:
            config[f.key] = steps_text(value)
            continue
        if f.kind == NUMBER:
            try:
                value = int(value)
            except (TypeError, ValueError):
                continue
            # Clamped rather than rejected: a settings file naming 5000 rounds
            # means "a lot", and the worker should not see a number the control
            # could never have produced.
            value = max(f.minimum, min(f.maximum, value))
        config[f.key] = value
    return config


# ── Realm Raid ──────────────────────────────────────────────────────────────

ACCEPT = "Chấp nhận"
REFUSE = "Từ chối"

# ── settings that belong to the app, not to a task ───────────────────────────

# A co-op Wanted Quest invite is a dialog somebody else opens on your window.
# It covers whatever is on screen and blocks every task, not just Realm Raid,
# so the answer is an app-wide setting. There is deliberately no "leave it"
# choice: an unanswered dialog is exactly the problem being solved.
APP_FIELDS: Tuple[Field, ...] = (
    Field("wanted_invite", SEGMENTED, "Lời mời truy", (REFUSE, ACCEPT), REFUSE),
    Field("notify_on_finish", TOGGLE, "Thông báo khi xong", default=False),
    Field("pause_while_hovering", TOGGLE,
          "Ngừng bấm khi chuột ở trên cửa sổ game", default=True),
    Field("close_to_tray", TOGGLE, "Đóng thì thu xuống khay", default=True),
    Field("start_with_windows", TOGGLE, "Khởi động cùng Windows", default=False),
    Field("snapshot_hotkey", HOTKEY, "Phím chụp nhanh",
          default="Ctrl+Shift+S"),
    Field("text_size", SEGMENTED, "Cỡ chữ",
          ("100%", "110%", "125%", "150%"), "100%"),
    Field("record_fps", SEGMENTED, "Quay video",
          ("5 fps", "10 fps", "15 fps", "30 fps"), "10 fps"),
    # Each language named in itself, so either reader finds their own. The
    # default only matters to a store without a value, which app.py fills in
    # on the first launch: see i18n.
    Field("language", SEGMENTED, "Ngôn ngữ",
          tuple(i18n.OPTIONS.values()), i18n.OPTIONS[i18n.system_language()]),
)

# Explanations shown under each app setting in the dialog.
APP_FIELD_NOTES = {
    "language": "Đổi ngôn ngữ thì đóng tool rồi mở lại để áp dụng.",
    "snapshot_hotkey":
        "Chụp cửa sổ game đang ở trước mà không cần rời game. Để trống là tắt.",
    "wanted_invite": "Người khác mời co-op Truy nã: hộp thoại che màn hình và "
                     "chặn mọi tác vụ tới khi được trả lời, nên auto luôn trả "
                     "lời thay bạn.",
    "notify_on_finish": "Hiện thông báo của Windows khi một cửa sổ chạy xong "
                        "tác vụ. Phụ bản ngự hồn đánh đủ số trận đã chọn thì "
                        "luôn báo, kể cả khi tắt mục này.",
    "start_with_windows": "Bật máy là app tự chạy sẵn dưới khay, không hiện "
                          "cửa sổ. Không tự bắt đầu tác vụ nào — chỉ sẵn ở đó "
                          "để bạn mở lên dùng. Ghi vào mục Startup của Windows "
                          "cho riêng tài khoản này, nên bỏ được cả từ đây hoặc "
                          "từ tab Startup trong Task Manager; app đọc lại từ đó "
                          "nên hai bên không lệch nhau.",
    "text_size": "Phóng to chữ trong tool. Áp dụng ngay, không cần khởi động "
                 "lại.",
    "record_fps": "Số khung mỗi giây khi bấm Quay trên một cửa sổ. Cảnh ít "
                  "động thì 10 fps khoảng 6 MB/phút, 30 fps khoảng 20 MB/phút; "
                  "cảnh đánh nhau liên tục có thể lên 26 MB/phút — một đêm là "
                  "vài GB, nên nhớ bấm Dừng. "
                  "Tới 15 fps thì tác vụ đang chạy gần như không bị ảnh hưởng "
                  "(đo được: cú chụp của nó đi từ 16,7 lên 16,9 ms). Ở 30 fps "
                  "thì cả hai chia nhau đường chụp của Windows và cú chụp của "
                  "tác vụ chậm gấp đôi — còn 30 lần mỗi giây, vẫn nhiều hơn "
                  "mức mọi tác vụ trong app cần, nhưng máy yếu thì nên để 10.",
    "close_to_tray": "Bấm X thì cửa sổ ẩn xuống khay hệ thống chứ không thoát, "
                     "auto vẫn chạy tiếp. Mở lại bằng cách nhấn đúp vào biểu "
                     "tượng ở khay; thoát hẳn thì nhấn phải rồi chọn Thoát. Tắt "
                     "tuỳ chọn này thì X thoát luôn như trước.",
}


# The text sizes the setting may hold, outside which a stored value is ignored.
TEXT_SCALE_RANGE = (0.5, 3.0)


def text_scale(value: Any) -> float:
    """"125%" -> 1.25. Anything unreadable or absurd is 1.0, never an error."""
    try:
        scale = float(str(value).replace("%", "").strip()) / 100
    except (TypeError, ValueError):
        return 1.0
    low, high = TEXT_SCALE_RANGE
    return scale if low <= scale <= high else 1.0


def app_defaults() -> Dict[str, Any]:
    return defaults_for(APP_FIELDS)


def coerce_app(stored: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    return coerce_fields(APP_FIELDS, stored)


def merge_layers(app: Dict[str, Any], task: Dict[str, Any]) -> Dict[str, Any]:
    """App-wide settings with a task's own on top — the dict a builder receives.

    Defined here rather than inline in the manager so there is one description
    of the shape, and so a builder can be exercised against exactly it.
    """
    merged = dict(app)
    merged.update(task)
    return merged


# ── Realm Raid ──────────────────────────────────────────────────────────────

REALM_RAID_FIELDS = (
    Field("auto_refresh", TOGGLE, "Thua thì đổi danh sách đối thủ", default=True),
    Field("stop_when_out_of_tickets", TOGGLE, "Tự dừng khi hết vé", default=True),
    Field("then_guild", TOGGLE, "Hết vé thì phá kết giới hội", default=False),
    Field("stop_on_defeat", TOGGLE, "Thua thì dừng", default=False),
    Field("notify_on_defeat", TOGGLE, "Thua thì thông báo", default=False),
    Field("", NOTE, "Nhận diện bằng ảnh mẫu trong screenshots/RealmRaid; toạ độ "
                    "quy theo tỉ lệ cửa sổ nên không phụ thuộc độ phân giải."),
    Field("", NOTE, "\"Thua thì đổi danh sách\": thua một trận thì bấm Refresh "
                    "lấy bảng đối thủ mới. Thua là mất luôn lượt ở thẻ đó — thẻ "
                    "bị khoá y như đã đánh xong nhưng không tính là phá được "
                    "kết giới, nên bảng đó sẽ không bao giờ tự đổi. Tác vụ nhận "
                    "ra cả hai đường: bảng kết quả thua ngay sau trận, và dấu "
                    "thua còn lại trên thẻ khi về danh sách."),
    Field("", NOTE, "\"Hết vé thì phá kết giới hội\": hết vé cá nhân thì tác "
                    "vụ bấm sang tab Guild và đánh tiếp ở đó, hết lượt hội mới "
                    "dừng. Không vào được tab Guild (chưa có hội) thì dừng như "
                    "thường."),
    Field("", NOTE, "\"Thua thì dừng\": thua một trận là tác vụ đóng bảng thua "
                    "rồi dừng luôn, không tiêu thêm vé. \"Thua thì thông "
                    "báo\": mỗi trận thua hiện một thông báo của Windows, tác "
                    "vụ vẫn chạy tiếp (trừ khi bật cả \"Thua thì dừng\")."),
    Field("", NOTE, "Không phụ thuộc tuỳ chọn trên: khi trên bảng không còn kết "
                    "giới nào đánh được, tác vụ tự bấm Refresh — nếu không thì "
                    "nó đứng nhìn một bảng đã hết việc. Chỉ làm ở phá kết giới "
                    "cá nhân; bảng của hội không có nút Refresh nên tác vụ để "
                    "yên, không bấm gì."),
)


def build_realm_raid(hwnd, control, config, on_finished, on_error):
    # `config` is this task's own settings with the app-wide ones merged
    # underneath, which is where `wanted_invite` comes from.
    return realm_raid.RealmRaidWorker(
        hwnd=hwnd,
        auto_refresh=bool(config["auto_refresh"]),
        stop_when_out_of_tickets=bool(config["stop_when_out_of_tickets"]),
        stop_on_defeat=as_bool(config["stop_on_defeat"]),
        notify_on_defeat=as_bool(config["notify_on_defeat"]),
        then_guild=as_bool(config["then_guild"]),
        accept_wanted_quest=config["wanted_invite"] == ACCEPT,
        accuracy=realm_raid.DEFAULT_ACCURACY,
        control=control,
        on_finished=on_finished,
        on_error=on_error,
    )


# ── Souls dungeon ───────────────────────────────────────────────────────────

SOULS_FIELDS = (
    Field("rounds", NUMBER, "Dừng sau", default=30, minimum=1, maximum=999,
          disabled_when=("unlimited", True)),
    Field("unlimited", TOGGLE, "Chạy vĩnh viễn", default=False),
    Field("full_party", TOGGLE, "Đi 3 người", default=False),
    Field("", NOTE, "Bật \"Đi 3 người\" thì chủ phòng chỉ bấm Bắt đầu khi cả hai "
                    "chỗ trống đã có người (không còn ô dấu +). Tắt thì có một "
                    "đồng đội là bấm, như trước."),
    Field("", NOTE, "Không cần chọn chủ phòng hay thành viên: cửa sổ nào có "
                    "nút Bắt đầu thì bấm khi phòng đủ người, cửa sổ không có "
                    "nút đó chỉ bấm qua màn kết thúc. Nút Bắt đầu được nhận "
                    "biết bằng màu chứ không phải hình dạng — ngay sau mỗi "
                    "trận nó còn xám vài giây trong lúc đồng đội quay lại."),
    Field("", NOTE, "Hết trận đầu, game hỏi có mời lại đồng đội không: tick "
                    "\"Invite the teammate by default\" rồi bấm OK. Chỉ cần "
                    "làm một lần — từ đó game tự tạo lại phòng và mời sau mỗi "
                    "trận, tool không điều khiển việc mời."),
)


def build_souls_dungeon(hwnd, control, config, on_finished, on_error):
    import souls_dungeon

    return souls_dungeon.SoulsDungeonWorker(
        hwnd=hwnd,
        # The worker's own convention is 0 = keep going; the UI says it with a
        # checkbox instead, so the number never has to mean two things.
        rounds=0 if as_bool(config["unlimited"]) else int(config["rounds"]),
        accept_wanted_quest=config["wanted_invite"] == ACCEPT,
        full_party=as_bool(config["full_party"]),
        accuracy=souls_dungeon.DEFAULT_ACCURACY,
        control=control,
        on_finished=on_finished,
        on_error=on_error,
    )


BEANS_5 = "5 hạt"
BEANS_10 = "10 hạt"

# Rerolling (DemonParadeWorker's reroll_below) is not offered: the owner found
# a size threshold too hard to explain, so every line-up is played.
PARADE_FIELDS = (
    Field("beans", SEGMENTED, "Mỗi phát ném", (BEANS_5, BEANS_10), BEANS_10),
    Field("rounds", NUMBER, "Dừng sau", default=30, minimum=1, maximum=999,
          disabled_when=("unlimited", True)),
    Field("unlimited", TOGGLE, "Chạy vĩnh viễn", default=False),
    Field("", NOTE, "Mỗi lượt vào tốn một vé; hết vé thì tự dừng và báo. Bot "
                    "chọn quỷ vương có bóng to nhất (SSR/SP thường to hơn hẳn), "
                    "rồi dồn đậu vào nó khi nó ra sân."),
    # Off by default: it is other people who get the mail.
    Field("invite_friends", TOGGLE, "Mời bạn ném cùng", default=False),
    Field("", NOTE, "Mời bạn: trước mỗi vòng, tool mời lần lượt từng người trong "
                    "tab Friends rồi tới Guildmates. Bạn được thêm mảnh và dễ "
                    "trúng hơn, họ nhận vài mảnh qua thư. Mỗi người chỉ được mời "
                    "3 lần một ngày; hết người thì tool ném một mình."),
)


def build_demon_parade(hwnd, control, config, on_finished, on_error):
    import demon_parade

    return demon_parade.DemonParadeWorker(
        hwnd=hwnd,
        beans=5 if config["beans"] == BEANS_5 else 10,
        # 0 = keep going, said with a checkbox in the UI so the number never
        # has to mean two things.
        rounds=0 if as_bool(config["unlimited"]) else int(config["rounds"]),
        accept_wanted_quest=config["wanted_invite"] == ACCEPT,
        accuracy=demon_parade.DEFAULT_ACCURACY,
        invite_friends=as_bool(config["invite_friends"]),
        control=control,
        on_finished=on_finished,
        on_error=on_error,
    )


# ── Event ───────────────────────────────────────────────────────────────────

EVENT_FIELDS = (
    Field("click_point", POINT, "Chỗ tự nhấn", default=geometry.EVENT_CLICK_POINT),
    Field("interval", NUMBER, "Nhấn mỗi", default=2, minimum=1, maximum=10,
          suffix=" giây"),
    Field("extra_steps", POINT_LIST, "Nhấn thêm sau đó (tuỳ chọn)", default=""),
    Field("", NOTE, "Thêm điểm nếu màn event cần nhấn ở chỗ khác nữa (một tab, "
                    "một nút xác nhận…): tool nhấn chỗ chính, chờ, rồi lần lượt "
                    "từng điểm thêm, mỗi điểm chờ số giây riêng, xong lại từ "
                    "đầu. Để trống thì chỉ nhấn chỗ chính như trước."),
    Field("", NOTE, "Tác vụ này không đọc màn hình, chỉ nhấn những chỗ đã chọn "
                    "và lặp lại. Chữ trên nút bắt đầu mỗi event một khác "
                    "(Challenge, Fight…) nên không thể nhận diện theo chữ, còn "
                    "vị trí nút thì không đổi — ở màn event cú nhấn đó vào "
                    "trận, ở màn kết thúc nó là cú chạm tắt bảng, đang đánh "
                    "thì nó rơi vào chỗ vô hại. Nó không biết lúc nào hết vé. "
                    "Số đếm là số lần nhấn, không phải số trận."),
)


def build_event_clicker(hwnd, control, config, on_finished, on_error):
    import event_clicker

    return event_clicker.EventClickerWorker(
        hwnd=hwnd,
        point=as_point(config["click_point"], geometry.EVENT_CLICK_POINT),
        interval=float(config["interval"]),
        steps=as_steps(config["extra_steps"]),
        accept_wanted_quest=config["wanted_invite"] == ACCEPT,
        control=control,
        on_finished=on_finished,
        on_error=on_error,
    )


# ── Exploration ─────────────────────────────────────────────────────────────

# The chapters the list on the world map holds, as the dropdown shows them. The
# stored value is the option's text; chapter_number reads the number back out.
CHAPTER_OPTIONS: Tuple[str, ...] = tuple("Chương %d" % n for n in range(1, 29))


def chapter_number(option: Any) -> int:
    """The chapter an option names: "Chương 14" -> 14. Anything else -> 28."""
    try:
        return int(str(option).split()[-1])
    except (ValueError, IndexError):
        return 28


EXPLORATION_FIELDS = (
    Field("chapter", DROPDOWN, "Chương", CHAPTER_OPTIONS, CHAPTER_OPTIONS[-1]),
    Field("raid_relay", TOGGLE, "Đủ 30/30 vé thì đi phá kết giới",
          default=False),
    Field("", NOTE, "Tự đánh quái trong một chương: thấy quái thì nhấn "
                    "vào (nhấn là vào trận luôn, không qua bảng xếp đội), "
                    "không thấy thì kéo bản đồ ngang đi tìm — kéo mà cảnh "
                    "không nhích thì đã tới rìa, tự đổi chiều. Hiện boss là "
                    "đánh boss trước, không dọn hết quái thường, vì hạ boss là "
                    "xong chương. Đánh xong boss "
                    "game trả về màn chọn chương, tác vụ nhấn lại vào chương "
                    "cũ và chạy vòng mới. Độ khó (Normal/Hard) lấy theo cái "
                    "bạn chọn tay lần cuối, tác vụ không đổi. Chương được "
                    "tìm theo số trong danh sách bên phải bản đồ, tự cuộn "
                    "danh sách nếu chưa thấy. Nó không biết lúc nào hết sushi: hết thì nó cứ "
                    "nhấn mãi một con quái mà nó không mất, và ghi cảnh báo vào log. "
                    "Số đếm là số trận đã vào, không phải số trận thắng."),
    Field("", NOTE, "Bật \"đủ 30/30 vé\": mỗi lần quay về bảng chương, tác vụ "
                    "đọc ô vé phá kết giới ở thanh trên. Đúng 30/30 thì nó "
                    "chuyển sang phá kết giới ngay tại cửa sổ này, đánh tới khi "
                    "hết vé rồi tự quay lại farm map — lặp mãi cho tới khi bạn "
                    "bấm Dừng. Vé hồi theo giờ và ngừng cộng khi đầy, nên để "
                    "nguyên 30/30 là phí vé. Nó đọc từng chữ số chứ không so "
                    "ảnh cả ô, nên 0/30, 6/30 hay 20/30 không thể bị nhận nhầm "
                    "thành 30/30; đọc không ra thì nó coi như chưa đủ và cứ "
                    "farm tiếp. Bấm Bắt đầu lúc đang ở bảng phá kết giới "
                    "(kể cả khi đã hết vé) thì tác vụ tự đóng bảng rồi đi farm. "
                    "Lưu ý "
                    "nó vẫn không biết lúc nào hết sushi. Nếu raid "
                    "kẹt không thoát, sau 15 phút tác vụ tự lấy lại cửa sổ và "
                    "quay về farm."),
)


def build_exploration(hwnd, control, config, on_finished, on_error):
    import exploration

    return exploration.ExplorationWorker(
        hwnd=hwnd,
        chapter=chapter_number(config["chapter"]),
        accept_wanted_quest=config["wanted_invite"] == ACCEPT,
        raid_relay=as_bool(config["raid_relay"]),
        control=control,
        on_finished=on_finished,
        on_error=on_error,
    )


# ── Duel (Đấu PvP) ──────────────────────────────────────────────────────────

NO_TARGET = "Không"
DANH_SI = "Danh sĩ"
# What each choice means in points. Danh sĩ is reached at 3000.
DUEL_TARGETS = {NO_TARGET: 0, "2400": 2400, "2700": 2700, DANH_SI: 3000}

DUEL_FIELDS = (
    Field("target", SEGMENTED, "Dừng khi đạt", tuple(DUEL_TARGETS), NO_TARGET),
    Field("", NOTE, "Mở sảnh Đấu (Duel) rồi bấm Bắt đầu. Tác vụ bấm Battle, "
                    "chờ ghép trận, ở màn chọn thức thần thì bấm Ready (đội "
                    "hình lấy theo đội đã lưu) hoặc bật Auto Deploy nếu là màn "
                    "chọn theo lượt, vào trận thì chuyển Manual sang Auto, hết "
                    "trận thì chạm qua màn kết quả, màn lên bậc và bảng thành "
                    "tựu (phần thưởng 1/3/5 trận thắng đầu tuần), rồi lặp lại. "
                    "Thắng hay thua đều đánh tiếp, tụt hạng cũng mặc kệ."),
    Field("", NOTE, "Trước mỗi trận tác vụ đọc điểm dưới bậc ở sảnh (vd "
                    "1958/2000); đủ mục tiêu thì dừng. Lên Danh sĩ thì sảnh "
                    "đếm sao (vd 5/30) chứ không còn điểm 4 chữ số — thấy vậy "
                    "là biết đã lên Danh sĩ và dừng. Đọc không ra vài lần liền "
                    "(có bảng che) thì cũng dừng, để không lỡ đánh quá mục "
                    "tiêu. Hết giờ mở PvP "
                    "thì nút Battle thành Prac. và tác vụ tự dừng. Từ Danh sĩ "
                    "trở lên có cấm/chọn thức thần, tác vụ không làm thay được "
                    "nên nên đặt mục tiêu tối đa là Danh sĩ."),
)


def build_duel(hwnd, control, config, on_finished, on_error):
    import duel

    return duel.DuelWorker(
        hwnd=hwnd,
        target=DUEL_TARGETS.get(config["target"], 0),
        accept_wanted_quest=config["wanted_invite"] == ACCEPT,
        accuracy=duel.DEFAULT_ACCURACY,
        control=control,
        on_finished=on_finished,
        on_error=on_error,
    )


# ── Area Boss (Địa vực) ─────────────────────────────────────────────────────

NORMAL = "Normal"
ULTRA = "Ultra"

AREA_BOSS_FIELDS = (
    # Per window: two accounts of unequal strength run this side by side.
    Field("difficulty", SEGMENTED, "Độ khó", (NORMAL, ULTRA), NORMAL,
          per_window=True),
    Field("", NOTE, "Độ khó chọn riêng cho từng cửa sổ, ngay trên thẻ của nó, "
                    "nên mỗi acc đánh một độ khó được. Đang chạy thì phải dừng "
                    "mới đổi được."),
    Field("", NOTE, "Thêm boss muốn đánh vào mục Add trong Filter, chọn sẵn đội "
                    "hình và cấp độ, bật Auto trong trận. Mở Area Boss hoặc bản "
                    "đồ Thám hiểm rồi bấm Bắt đầu. Tác vụ đánh từ trên xuống, "
                    "thua thì đánh lại tới khi thắng, con nào hôm nay đã hạ thì "
                    "bỏ qua, đủ 3 con thì dừng."),
    Field("", NOTE, "Nút Difficulty trong game ghi chế độ sẽ chuyển sang, không "
                    "phải chế độ đang chọn: nút ghi \"Normal\" nghĩa là đang ở "
                    "Ultra. Ở đây bạn cứ chọn đúng độ khó muốn đánh."),
    Field("", NOTE, "Đánh Normal, có boss đòi điều kiện đội hình (ví dụ ít nhất "
                    "3 SSR). Không đạt thì game không cho vào trận và tác vụ "
                    "dừng ở con đó. Đã bấm Challenge là con đó tính vào 3 con "
                    "hôm nay, không đổi được, nên hãy xem dòng điều kiện dưới "
                    "tên boss trong mục Add trước khi bấm Bắt đầu."),
    Field("", NOTE, "Acc chưa đủ 10000 Fame mỗi ngày chỉ đánh được 2 con. Bạn để "
                    "đúng 2 con trong mục Add thì tác vụ đánh xong là dừng."),
    Field("", NOTE, "Thua thì thử lại không giới hạn, mỗi lần tốn sushi. Hết "
                    "sushi thì tác vụ dừng, không mua gì."),
)


def build_area_boss(hwnd, control, config, on_finished, on_error):
    import area_boss

    return area_boss.AreaBossWorker(
        hwnd=hwnd,
        ultra=config["difficulty"] == ULTRA,
        accept_wanted_quest=config["wanted_invite"] == ACCEPT,
        control=control,
        on_finished=on_finished,
        on_error=on_error,
    )


# ── Bondling (Khế linh) ─────────────────────────────────────────────────────

# Shown as "name · map", in the order the game draws them; bondling.BONDLINGS
# holds the same eight, and a test keeps the two lists in step. Kept here as
# text so this module needs neither OpenCV nor the worker to list them.
BONDLING_OPTIONS = (
    "Tomb Guard · Heian-Kyo",
    "Azure Basan · Heian-Kyo",
    "Snowball · Heian-Kyo",
    "Kuro · Heian-Kyo",
    "Seductress · Ominous Land",
    "Soul Edge · Ominous Land",
    "Lunar Lepus · Ominous Land",
    "Fox Fire · Ominous Land",
)

BONDLING_FIELDS = (
    Field("bondling", DROPDOWN, "Khế linh cần bắt", BONDLING_OPTIONS,
          "Lunar Lepus · Ominous Land"),
    Field("stock", NUMBER, "Tích đủ rồi mới bắt", default=10, minimum=1,
          maximum=99, suffix=" con"),
    Field("rounds", NUMBER, "Dừng sau", default=10, minimum=1, maximum=999,
          suffix=" con bắt được", disabled_when=("unlimited", True)),
    Field("unlimited", TOGGLE, "Chạy vĩnh viễn", default=True),
    Field("cancel_on_miss", TOGGLE, "Bắt hụt thì Cancel lấy quà", default=False),
    Field("", NOTE, "Tick \"Bắt hụt thì Cancel lấy quà\" khi muốn nhận quà mà giữ "
                    "con khế linh: tool tự mở Setting On, chọn Basic Disc và đặt "
                    "No cho cả hai mục để khó bắt trúng, mỗi lần hụt thì bấm "
                    "Cancel. Bỏ tick thì tool không đụng tới bảng này, bạn tự "
                    "chỉnh lại trong game."),
    Field("", NOTE, "Trước khi chạy, mở Setting On ở màn Pact-forming trong "
                    "game và BẬT \"Auto pact-form\" cùng \"Use Disc "
                    "continuously\". Tắt thì game dừng ở màn chọn đĩa sau mỗi "
                    "trận và tác vụ sẽ đứng chờ. Đã tick Cancel lấy quà thì "
                    "khỏi làm bước này."),
    Field("", NOTE, "Loại đĩa và Commune with Runes chọn trong game, game tự "
                    "nhớ; tool không đổi. Khoá đội hình (Line-up) thì game tự "
                    "Ready, không khoá thì tool bấm Ready giúp."),
    Field("", NOTE, "Mở màn Bondling Fairyland rồi bấm Bắt đầu. Tool bấm Search "
                    "(6 sushi mỗi lần, thắng thì thỉnh thoảng ra một con ngẫu "
                    "nhiên trong bản đồ) tới khi con đã chọn đủ số, rồi vào bắt "
                    "từng con tới khi hết, rồi lại Search. Mở sẵn màn "
                    "Pact-forming của con đã chọn thì tool đánh luôn."),
    Field("", NOTE, "Ô ghi dấu + (chưa có con nào) tool không bao giờ bấm: nó mở "
                    "Echo Pact, tốn Star Stone. Hết sushi thì tác vụ dừng, "
                    "không mua gì."),
)


def build_bondling(hwnd, control, config, on_finished, on_error):
    import bondling

    name = str(config["bondling"]).split(" · ")[0]
    return bondling.BondlingWorker(
        hwnd=hwnd,
        bondling=bondling.BY_NAME[name].id,
        stock=int(config["stock"]),
        # 0 = keep going, said with a checkbox in the UI.
        captures=0 if as_bool(config["unlimited"]) else int(config["rounds"]),
        cancel_on_miss=as_bool(config["cancel_on_miss"]),
        accept_wanted_quest=config["wanted_invite"] == ACCEPT,
        control=control,
        on_finished=on_finished,
        on_error=on_error,
    )


# ── Secret Zone (Phó bản bí mật) ────────────────────────────────────────────

SECRET_ZONE_FIELDS = (
    Field("", NOTE, "Mở màn Secret Zone của tuần rồi bấm Bắt đầu. Tác vụ đánh "
                    "tầng ghi Not cleared, thắng thì game tự sang tầng kế, qua "
                    "đủ 10 tầng thì dừng. Tầng đã qua thì bỏ qua."),
    Field("", NOTE, "Đội hình bạn chọn sẵn trong game. Khoá đội hình thì vào "
                    "trận luôn, không khoá thì tác vụ bấm Ready."),
    Field("", NOTE, "Thua thì đánh lại tầng đó không giới hạn, mỗi lượt tốn 3 "
                    "sushi. Hết sushi thì tác vụ dừng, không mua gì."),
)


def build_secret_zone(hwnd, control, config, on_finished, on_error):
    import secret_zone

    return secret_zone.SecretZoneWorker(
        hwnd=hwnd,
        accept_wanted_quest=config["wanted_invite"] == ACCEPT,
        control=control,
        on_finished=on_finished,
        on_error=on_error,
    )


# ── Demon Duel ──────────────────────────────────────────────────────────────

DEMON_DUEL_FIELDS = (
    Field("", NOTE, "Trong game vào Lineup > My Presets, để đội hình muốn đánh ở "
                    "dòng đầu tiên. Vào trận tác vụ bấm Use đúng dòng đầu đó."),
    Field("", NOTE, "Mở màn Demon Duel (có nút Battle) rồi bấm Bắt đầu. Thức thần "
                    "game ghi Suggested thì mua ngay; đầu trận chưa có thì mua "
                    "tạm con rẻ cho đủ quân, sau đó thay dần."),
    Field("stop_at_weekly_itachi", TOGGLE, "Dừng khi đủ Itachi tuần", default=True),
    Field("", NOTE, "Bỏ tick thì đánh hoài tới khi bạn bấm Dừng."),
)


def build_demon_duel(hwnd, control, config, on_finished, on_error):
    import demon_duel

    return demon_duel.DemonDuelWorker(
        hwnd=hwnd,
        stop_at_weekly_itachi=as_bool(config["stop_at_weekly_itachi"]),
        accept_wanted_quest=config["wanted_invite"] == ACCEPT,
        control=control,
        on_finished=on_finished,
        on_error=on_error,
    )


# ── the registry ────────────────────────────────────────────────────────────

# Every task here is implemented. A spec may also be *declared* without a
# `build`, carrying a `todo` instead: the UI then lists it and refuses to start
# it, showing what writing it would involve. That is the registry's extension
# point and the app still renders it — there is simply nothing waiting in it
# right now. "Nhiệm vụ truy nã" sat here until it was dropped, unbuilt: it
# needed OCR over Chinese shikigami names on a moving background, and it is not
# being written.
TASKS: Tuple[TaskSpec, ...] = (
    TaskSpec(
        id="realm_raid",
        name="Phá Kết Giới",
        kicker="Tác vụ · Realm Raid",
        summary="Phá kết giới của người chơi khác theo vị trí target đã chọn, "
                "tự dừng khi hết vé.",
        # No progress_label: see the worker protocol above for why this loop
        # reports no battle count.
        fields=REALM_RAID_FIELDS,
        build=build_realm_raid,
        on_japanese=True,
        on_chinese=True,
        video="https://youtu.be/x82jNG8wTIk",
    ),
    TaskSpec(
        id="beans",
        name="Ném đậu",
        kicker="Tác vụ · Demon Parade",
        summary="Chơi một mình: vào Demon Parade, chọn thức thần, rải đậu suốt "
                "vòng rồi đóng bảng kết quả. Hết vé thì dừng.",
        progress_label="vòng đã chơi",
        fields=PARADE_FIELDS,
        build=build_demon_parade,
        on_japanese=True,
        on_chinese=True,
        video="https://youtu.be/Te61UezEzU4",
    ),
    TaskSpec(
        id="event",
        name="Event",
        kicker="Tác vụ · Event",
        summary="Tự nhấn một chỗ để đánh event lặp lại, không phụ thuộc chữ "
                "trên nút bắt đầu.",
        progress_label="lần nhấn",
        fields=EVENT_FIELDS,
        build=build_event_clicker,
        on_japanese=True,
        on_chinese=True,
        video="https://youtu.be/Zut8jUeUx-k",
    ),
    TaskSpec(
        id="exploration",
        name="Thám hiểm chương",
        kicker="Tác vụ · Exploration",
        summary="Đánh quái trong một chương, hiện boss thì đánh boss ngay. "
                "Không thấy quái thì kéo bản đồ đi tìm. Xong thì vào lại chương.",
        progress_label="trận đã đánh",
        fields=EXPLORATION_FIELDS,
        build=build_exploration,
        on_japanese=True,
        on_chinese=True,
        video="https://youtu.be/2VhzkAez3JE",
    ),
    TaskSpec(
        id="souls",
        name="Phụ bản ngự hồn",
        kicker="Tác vụ · Souls",
        summary="Chạy phòng co-op ngự hồn: cửa sổ có nút Bắt đầu thì tự bấm, "
                "mọi cửa sổ tự bấm qua màn kết thúc.",
        progress_label="trận đã đánh",
        fields=SOULS_FIELDS,
        build=build_souls_dungeon,
        on_japanese=True,
        video="https://youtu.be/TF_BSg7yK6c",
        announces_finish=True,
    ),
    TaskSpec(
        id="duel",
        name="Đấu PvP",
        kicker="Tác vụ · Duel",
        summary="Tự vào trận Đấu, bật auto chọn thức thần và auto đánh, chạm "
                "qua kết quả rồi đánh tiếp tới khi đạt mục tiêu điểm.",
        progress_label="trận đã đánh",
        fields=DUEL_FIELDS,
        build=build_duel,
        on_japanese=True,
        video="https://youtu.be/4quBsuRE7nM",
    ),
    TaskSpec(
        id="area_boss",
        name="Địa vực",
        kicker="Tác vụ · Area Boss",
        summary="Đánh lần lượt các boss trong mục Add, thua thì đánh lại, hạ đủ "
                "3 con trong ngày thì dừng.",
        progress_label="boss đã hạ",
        fields=AREA_BOSS_FIELDS,
        build=build_area_boss,
        on_chinese=True,
        video="https://youtu.be/_p09fMMLpxo",
    ),
    TaskSpec(
        id="bondling",
        name="Khế linh",
        kicker="Tác vụ · Bondling",
        summary="Search tới khi khế linh đã chọn đủ số, rồi vào bắt từng con "
                "tới khi hết. Không bao giờ bấm Echo Pact.",
        progress_label="con đã bắt",
        fields=BONDLING_FIELDS,
        build=build_bondling,
        video="https://youtu.be/JYffCnnIXJM",
        announces_finish=True,
    ),
    TaskSpec(
        id="secret_zone",
        name="Phó bản bí mật",
        kicker="Tác vụ · Secret Zone",
        summary="Đánh lần lượt các tầng Secret Zone của tuần, thua thì đánh "
                "lại, qua đủ 10 tầng thì dừng.",
        progress_label="tầng đã qua",
        fields=SECRET_ZONE_FIELDS,
        build=build_secret_zone,
        video="https://youtu.be/6cyVMedL3Tk",
    ),
    TaskSpec(
        id="demon_duel",
        name="Demon Duel",
        kicker="Tác vụ · Demon Duel",
        summary="Tự đánh cờ Demon Duel theo đội hình đầu tiên trong My Presets, "
                "hết trận thì vào trận mới.",
        progress_label="trận đã đánh",
        on_chinese=True,
        fields=DEMON_DUEL_FIELDS,
        build=build_demon_duel,
        video="https://youtu.be/1zUCcXaCFjw",
    ),
)

BY_ID: Dict[str, TaskSpec] = {spec.id: spec for spec in TASKS}
DEFAULT_TASK_ID = TASKS[0].id


def get(task_id: str) -> Optional[TaskSpec]:
    return BY_ID.get(task_id)


def is_available(task_id: str) -> bool:
    """True only for a known task that has a worker behind it."""
    spec = BY_ID.get(task_id)
    return spec is not None and spec.is_available


def available() -> List[TaskSpec]:
    return [spec for spec in TASKS if spec.is_available]


def clean_task(value) -> Optional[str]:
    """The task id in ``value``, or None if there is not a usable one.

    Accepts a list as well as a single id, and takes the first entry it knows.
    Earlier versions ran a queue of tasks per window and saved that queue, so a
    settings file written by one of those holds a list where this now wants one
    id — reading it as "the task this window was set to" keeps a returning
    user's choice instead of silently resetting them to the default.
    """
    if isinstance(value, str):
        return value if value in BY_ID else None
    for task_id in value or ():
        if isinstance(task_id, str) and task_id in BY_ID:
            return task_id
    return None
