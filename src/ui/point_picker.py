"""Choose a click position by clicking it on a picture of the game window.

Typing two numbers into a pair of spin boxes would have been a tenth of the
code, and would have been the wrong control: nobody knows that the button they
want is at (1030, 549). They know it is *that button, there*. So the picker
shows the window and takes a click.

Clicking a picture is only as precise as the picture is big, which is the whole
difficulty here. Three things make a single pixel selectable:

* a **loupe** that magnifies the pixels under the cursor, so the choice is made
  on what is actually there rather than on a smudge a mouse-width wide;
* **arrow keys** that nudge the chosen point one pixel at a time (ten with
  Shift), because past a certain precision a mouse is the wrong instrument;
* the frame drawn **1:1 whenever it fits**, so most of the time no scaling sits
  between the cursor and the pixel at all.

The frame is resized to the reference client size if it arrives at some other
size, so the number that gets saved means the same thing whatever window it was
picked on — the same convention every other coordinate in `geometry` follows.
"""
from __future__ import annotations

from typing import Any, Callable, Optional, Sequence, Tuple

from PyQt5 import QtCore, QtGui, QtWidgets

import geometry
import theme
from ui import controls, preview
from ui.primitives import Divider, body_text, hbox, label, section_label, vbox
from i18n import tr

# Game pixels the loupe samples, square, and how much bigger it draws them.
# Fifteen is enough context to recognise what you are pointing at; nine times
# is enough that one pixel is a comfortable target.
LOUPE_SOURCE = 15
LOUPE_ZOOM = 9

NUDGE = 1
NUDGE_FAST = 10

# A point already chosen, shown while the next one is picked: (label, point).
Mark = Tuple[str, Tuple[int, int]]
# The label of the task's main point among the marks, drawn in the accent
# colour so it reads apart from the numbered ones.
MAIN_MARK = "C"
BADGE_RADIUS = 11
BADGE_OFFSET = 15

# An open game window the picture can come from: (name as on its card, capture).
Window = Tuple[str, Callable[[], Optional[Any]]]


def first_capturable(windows: Sequence[Window]) -> int:
    """Index of the first window that gives a picture; 0 if none does.

    Minimised windows give nothing, and starting the picker on a blank one
    would make the player hunt for the window that works.
    """
    for index, (_name, source) in enumerate(windows):
        try:
            if source() is not None:
                return index
        except Exception:  # noqa: BLE001 - a dead window is just skipped
            continue
    return 0

# The picture is never drawn bigger than the frame itself — magnifying the whole
# thing would only blur it, and the loupe already covers close work.
MAX_CANVAS = (1122, 633)
# Room a bare canvas assumes around itself when nobody measured — only the
# fallback now. The picker measures what actually sits around its picture: a
# fixed guess here is what put "Dùng điểm này" off the bottom of the screen in
# "Thêm điểm", which carries a note and a window drop-down the guess never
# allowed for.
FURNITURE = (72, 280)
# Below this the picture is too small to aim on comfortably. Kept low on
# purpose: a small picture still works — the arrow keys reach every pixel —
# while a dialog whose buttons are off the screen does not work at all.
MIN_CANVAS = (320, 180)
# What Windows adds outside the layout: the title bar and the frame. Not part
# of the dialog's own size hint, but on the screen all the same.
WINDOW_FRAME = (16, 40)
# What the frame around the picture adds on each side: its 1px layout margin
# plus its 1px style-sheet border. Counted as one, it left the dialog 2px over.
PICTURE_BORDER = 2
# Sizing the picture and wrapping the text depend on each other — a narrower
# picture wraps the text onto more lines — so they are settled in turns. Two or
# three is all it ever takes; the cap only stops a pathological case spinning.
FIT_PASSES = 6


def screen_area() -> Optional[Tuple[int, int]]:
    """The usable desktop — minus the taskbar — of the primary screen."""
    screen = QtWidgets.QApplication.primaryScreen()
    if screen is None:
        return None
    area = screen.availableGeometry()
    return (area.width(), area.height())


def canvas_cap() -> Tuple[int, int]:
    """How big the picture may be drawn, given the screen it has to fit on."""
    area = screen_area()
    if area is None:
        return MAX_CANVAS
    return (max(MIN_CANVAS[0], min(MAX_CANVAS[0], area[0] - FURNITURE[0])),
            max(MIN_CANVAS[1], min(MAX_CANVAS[1], area[1] - FURNITURE[1])))


def loupe_origin(point: Tuple[int, int],
                 frame_size: Tuple[int, int]) -> Tuple[int, int]:
    """Top-left game pixel of the magnified box, kept inside the frame.

    Clamped rather than shrunk, so the loupe is always the same size — which
    means that near an edge the pixel being pointed at is *not* the middle of
    the loupe. Whoever draws the highlight has to position it from this origin
    rather than assume the centre; getting that wrong points the highlight at
    the wrong pixel exactly where the picture runs out, which is where the
    interesting buttons tend to be.
    """
    half = LOUPE_SOURCE // 2
    width, height = frame_size
    return (max(0, min(width - LOUPE_SOURCE, point[0] - half)),
            max(0, min(height - LOUPE_SOURCE, point[1] - half)))


def loupe_corner(anchor: Tuple[float, float], canvas_size: Tuple[int, int],
                 size: int) -> Tuple[int, int]:
    """Which corner of the picture to park the loupe in, as a top-left.

    Pinned to a corner rather than trailing the cursor, and to the corner
    *furthest* from it. A loupe that follows the mouse sits on top of what is
    being aimed at, and the thing being aimed at here is a button in the bottom
    right of the game screen — so the standard eyedropper behaviour covered the
    target every time it mattered. Parking it opposite means it is never in the
    way, and always in the same few places, which is easier to read than
    something that moves with every twitch.
    """
    width, height = canvas_size
    left = 0 if anchor[0] > width / 2 else max(0, width - size)
    top = 0 if anchor[1] > height / 2 else max(0, height - size)
    return (left, top)


class _Canvas(QtWidgets.QWidget):
    """The frame, a crosshair, the chosen point, and a loupe."""

    hovered = QtCore.pyqtSignal(int, int)
    picked = QtCore.pyqtSignal(int, int)
    left = QtCore.pyqtSignal()

    def __init__(self, pixmap: QtGui.QPixmap, point: Tuple[int, int],
                 max_size: Optional[Tuple[int, int]] = None,
                 parent: Optional[QtWidgets.QWidget] = None,
                 marks: Sequence[Mark] = (),
                 label: str = "") -> None:
        super().__init__(parent)
        self._pixmap = pixmap
        self._point = point
        # Points already chosen, each with the label it goes by in the list —
        # so a sequence is built against what is already in it, not from memory.
        self._marks = tuple(marks)
        self._label = label
        self._hover: Optional[Tuple[int, int]] = None
        self.setMouseTracking(True)
        self.setCursor(QtCore.Qt.CrossCursor)
        # Focusable so the arrow-key nudge reaches here rather than being eaten
        # by a button moving focus.
        self.setFocusPolicy(QtCore.Qt.StrongFocus)

        source = pixmap.size()
        cap = max_size if max_size is not None else canvas_cap()
        scale = min(1.0,
                    cap[0] / max(1, source.width()),
                    cap[1] / max(1, source.height()))
        self._scale = scale
        self.setFixedSize(max(1, round(source.width() * scale)),
                          max(1, round(source.height() * scale)))

    # ── coordinates ─────────────────────────────────────────────────────────

    def _to_game(self, position: QtCore.QPoint) -> Tuple[int, int]:
        x = int(position.x() / self._scale)
        y = int(position.y() / self._scale)
        return (max(0, min(self._pixmap.width() - 1, x)),
                max(0, min(self._pixmap.height() - 1, y)))

    def _to_widget(self, point: Tuple[int, int]) -> QtCore.QPointF:
        """Centre of that game pixel, in widget coordinates."""
        return QtCore.QPointF((point[0] + 0.5) * self._scale,
                              (point[1] + 0.5) * self._scale)

    @property
    def point(self) -> Tuple[int, int]:
        return self._point

    def set_point(self, point: Tuple[int, int]) -> None:
        self._point = (max(0, min(self._pixmap.width() - 1, point[0])),
                       max(0, min(self._pixmap.height() - 1, point[1])))
        self.update()

    def nudge(self, dx: int, dy: int) -> None:
        self.set_point((self._point[0] + dx, self._point[1] + dy))
        self.picked.emit(*self._point)

    # ── events ──────────────────────────────────────────────────────────────

    def mouseMoveEvent(self, event: QtGui.QMouseEvent) -> None:
        self._hover = self._to_game(event.pos())
        self.hovered.emit(*self._hover)
        self.update()

    def mousePressEvent(self, event: QtGui.QMouseEvent) -> None:
        if event.button() != QtCore.Qt.LeftButton:
            return
        self.setFocus()
        self.set_point(self._to_game(event.pos()))
        self.picked.emit(*self._point)

    def leaveEvent(self, event: QtCore.QEvent) -> None:
        self._hover = None
        self.left.emit()
        self.update()

    def keyPressEvent(self, event: QtGui.QKeyEvent) -> None:
        step = NUDGE_FAST if event.modifiers() & QtCore.Qt.ShiftModifier else NUDGE
        moves = {
            QtCore.Qt.Key_Left: (-step, 0),
            QtCore.Qt.Key_Right: (step, 0),
            QtCore.Qt.Key_Up: (0, -step),
            QtCore.Qt.Key_Down: (0, step),
        }
        move = moves.get(event.key())
        if move is None:
            super().keyPressEvent(event)
            return
        self.nudge(*move)

    # ── painting ────────────────────────────────────────────────────────────

    def paintEvent(self, event: QtGui.QPaintEvent) -> None:
        painter = QtGui.QPainter(self)
        painter.drawPixmap(self.rect(), self._pixmap)
        for text, point in self._marks:
            self._draw_mark(painter, point, text, main=text == MAIN_MARK)
        if self._hover is not None:
            self._draw_crosshair(painter, self._hover)
        self._draw_marker(painter, self._point)
        if self._label:
            self._draw_badge(painter, self._point, self._label,
                             QtGui.QColor(theme.ACCENT))
        if self._hover is not None:
            self._draw_loupe(painter, self._hover)
        painter.end()

    def _draw_crosshair(self, painter: QtGui.QPainter, point: Tuple[int, int]) -> None:
        centre = self._to_widget(point)
        pen = QtGui.QPen(QtGui.QColor(255, 255, 255, 110), 1)
        painter.setPen(pen)
        painter.drawLine(QtCore.QPointF(0, centre.y()),
                         QtCore.QPointF(self.width(), centre.y()))
        painter.drawLine(QtCore.QPointF(centre.x(), 0),
                         QtCore.QPointF(centre.x(), self.height()))

    def _draw_marker(self, painter: QtGui.QPainter, point: Tuple[int, int]) -> None:
        centre = self._to_widget(point)
        painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
        # Black under white, not the app's gold. The game's own furniture is
        # gold and the start button is cream parchment, so a gold marker
        # vanishes precisely where this point is meant to go — and a marker you
        # cannot see is a coordinate you cannot check. Two tones means one of
        # them always shows, whatever it lands on.
        for colour, width in ((QtGui.QColor(0, 0, 0, 200), 3.0),
                              (QtGui.QColor(255, 255, 255), 1.4)):
            painter.setPen(QtGui.QPen(colour, width))
            painter.drawEllipse(centre, 9, 9)
            for a, b in ((-15, -5), (5, 15)):
                painter.drawLine(centre + QtCore.QPointF(a, 0),
                                 centre + QtCore.QPointF(b, 0))
                painter.drawLine(centre + QtCore.QPointF(0, a),
                                 centre + QtCore.QPointF(0, b))
        painter.setRenderHint(QtGui.QPainter.Antialiasing, False)

    def _draw_mark(self, painter: QtGui.QPainter, point: Tuple[int, int],
                   text: str, main: bool = False) -> None:
        """A point already in the sequence: a dot where it lands, and its number.

        The number sits beside the dot, not on it, so it never hides what the
        point is pressing.
        """
        centre = self._to_widget(point)
        painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
        painter.setPen(QtGui.QPen(QtGui.QColor(0, 0, 0, 200), 2.0))
        painter.setBrush(QtGui.QColor(255, 255, 255))
        painter.drawEllipse(centre, 3.5, 3.5)
        painter.setBrush(QtCore.Qt.NoBrush)
        painter.setRenderHint(QtGui.QPainter.Antialiasing, False)
        fill = QtGui.QColor(theme.ACCENT) if main else QtGui.QColor(20, 20, 24, 225)
        self._draw_badge(painter, point, text, fill)

    def _draw_badge(self, painter: QtGui.QPainter, point: Tuple[int, int],
                    text: str, fill: QtGui.QColor) -> None:
        centre = self._to_widget(point) + QtCore.QPointF(BADGE_OFFSET, -BADGE_OFFSET)
        painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
        painter.setPen(QtGui.QPen(QtGui.QColor(255, 255, 255), 1.4))
        painter.setBrush(fill)
        painter.drawEllipse(centre, BADGE_RADIUS, BADGE_RADIUS)
        painter.setBrush(QtCore.Qt.NoBrush)
        font = theme.tabular(11)
        font.setBold(True)
        painter.setFont(font)
        box = QtCore.QRectF(centre.x() - BADGE_RADIUS, centre.y() - BADGE_RADIUS,
                            2 * BADGE_RADIUS, 2 * BADGE_RADIUS)
        painter.drawText(box, QtCore.Qt.AlignCenter, text)
        painter.setRenderHint(QtGui.QPainter.Antialiasing, False)

    def _draw_loupe(self, painter: QtGui.QPainter, point: Tuple[int, int]) -> None:
        x0, y0 = loupe_origin(point, (self._pixmap.width(), self._pixmap.height()))
        source = QtCore.QRect(x0, y0, LOUPE_SOURCE, LOUPE_SOURCE)
        size = LOUPE_SOURCE * LOUPE_ZOOM

        anchor = self._to_widget(point)
        left, top = loupe_corner((anchor.x(), anchor.y()),
                                 (self.width(), self.height()), size)
        target = QtCore.QRect(left, top, size, size)

        painter.fillRect(target.adjusted(-1, -1, 1, 1), QtGui.QColor(0, 0, 0, 220))
        # FastTransformation: nearest-neighbour, so a magnified pixel is a
        # crisp square. Smoothing here would defeat the point of magnifying.
        painter.setRenderHint(QtGui.QPainter.SmoothPixmapTransform, False)
        painter.drawPixmap(target, self._pixmap, source)
        painter.setPen(QtGui.QPen(QtGui.QColor(theme.BORDER_HOVER), 1))
        painter.drawRect(target)

        cell = QtCore.QRect(
            target.left() + (point[0] - x0) * LOUPE_ZOOM,
            target.top() + (point[1] - y0) * LOUPE_ZOOM,
            LOUPE_ZOOM, LOUPE_ZOOM,
        )
        painter.setPen(QtGui.QPen(QtGui.QColor(0, 0, 0, 200), 3))
        painter.drawRect(cell)
        painter.setPen(QtGui.QPen(QtGui.QColor(theme.ACCENT_HOVER), 1))
        painter.drawRect(cell)


class PointPicker(QtWidgets.QDialog):
    """Modal that returns a click position, or nothing if it was cancelled."""

    def __init__(self, point: Tuple[int, int],
                 frame_source: Callable[[], Optional[Any]],
                 default: Tuple[int, int],
                 parent: Optional[QtWidgets.QWidget] = None,
                 title: str = tr("Chọn chỗ tự nhấn"),
                 marks: Sequence[Mark] = (),
                 label: str = "",
                 windows: Sequence[Window] = ()) -> None:
        super().__init__(parent)
        self._marks = tuple(marks)
        self._label = label
        self.setWindowTitle(title)
        self.setModal(True)
        self.setStyleSheet("QDialog { background: %s; }" % theme.WINDOW)

        # Which game window the picture comes from. With several open, the
        # first that can be photographed is where it starts — what the picker
        # always did — and the player can switch to any other. Every window is
        # resized to the same client size before a task runs, so a point picked
        # on one presses the same place on all of them.
        self._windows = tuple(windows)
        self._window_index = first_capturable(self._windows)
        if self._windows:
            frame_source = self._windows[self._window_index][1]
        self._frame_source = frame_source
        self._default = default
        self._point = point
        self._canvas: Optional[_Canvas] = None

        # The wrapped paragraphs above the picture. Kept so their height can be
        # set for the width they will really have — see _fit_notes.
        self._notes: list = []
        self._column = vbox(0, margins=(22, 20, 22, 18))
        self._column.addWidget(section_label(tr("Chọn chỗ tự nhấn")))
        self._column.addSpacing(10)
        self._notes.append(body_text(
            tr("Bấm vào đúng chỗ muốn auto nhấn — thường là nút bắt đầu của event. "
            "Kính lúp phóng to chỗ con trỏ đang chỉ; mũi tên trên bàn phím dịch "
            "từng điểm một, giữ Shift để dịch mười điểm. Nếu màn hình nhỏ, ảnh "
            "bị thu lại nên chuột không trỏ tới được từng điểm — dùng mũi tên "
            "để chỉnh nốt."),
            13, theme.TEXT_BODY, justify=True,
        ))
        self._column.addWidget(self._notes[-1])
        if self._marks:
            self._column.addSpacing(8)
            self._notes.append(body_text(
                tr("Các điểm đã chọn hiện trên ảnh kèm số thứ tự — C là chỗ tự "
                "nhấn chính, tool nhấn nó trước rồi tới 1, 2, 3…"),
                12.5, theme.TEXT_MUTED, justify=True,
            ))
            self._column.addWidget(self._notes[-1])
        self._column.addSpacing(14)
        if len(self._windows) > 1:
            self._column.addLayout(self._build_window_choice())
            self._column.addSpacing(12)

        self._holder = QtWidgets.QWidget()
        self._holder_box = vbox(0)
        self._holder.setLayout(self._holder_box)
        self._column.addWidget(self._holder)

        self._column.addSpacing(14)
        self._column.addWidget(self._build_readout())
        self._column.addSpacing(16)
        self._column.addWidget(Divider())
        self._column.addSpacing(14)
        self._column.addLayout(self._build_buttons())
        self.setLayout(self._column)

        # The readout first: the picture is sized from the height of everything
        # around it, and an empty readout line measures a pixel shorter than one
        # with digits in it — enough, with the real fonts, to push the dialog a
        # pixel past the screen.
        self._show_point(*self._point)
        self._load_frame()

    # ── construction ────────────────────────────────────────────────────────

    def _build_window_choice(self) -> QtWidgets.QHBoxLayout:
        """"Cửa sổ" and a drop-down of the open game windows, named as on their cards."""
        row = hbox(10)
        row.addWidget(label(tr("CỬA SỔ"), theme.mono(10, tracking=0.18), theme.TEXT_LABEL))
        box = QtWidgets.QComboBox()
        box.setObjectName("windowChoice")
        box.addItems([name for name, _source in self._windows])
        box.setCurrentIndex(self._window_index)
        box.setFont(theme.body(13))
        box.setFixedHeight(32)
        box.setStyleSheet(
            "QComboBox { background: %s; border: 1px solid %s; border-radius: %dpx;"
            " padding: 0 8px; color: %s; }"
            "QComboBox:focus { border-color: %s; }"
            "QComboBox QAbstractItemView { background: %s; color: %s;"
            " selection-background-color: %s; outline: 0; }"
            % (theme.INSET, theme.CONTROL, theme.RADIUS, theme.TEXT, theme.ACCENT,
               theme.CARD, theme.TEXT, theme.ACCENT_FILL)
        )
        box.currentIndexChanged.connect(self._switch_window)
        row.addWidget(box, 1)
        self._window_box = box
        return row

    def _switch_window(self, index: int) -> None:
        """Photograph the chosen window instead. The point picked so far stays."""
        if not 0 <= index < len(self._windows):
            return
        self._window_index = index
        self._frame_source = self._windows[index][1]
        self._recapture()

    def _build_readout(self) -> QtWidgets.QWidget:
        holder = QtWidgets.QWidget()
        block = vbox(6)

        row = hbox(18)
        self._chosen = label("", theme.tabular(15), theme.TEXT)
        row.addWidget(label(tr("ĐÃ CHỌN"), theme.mono(10, tracking=0.18), theme.TEXT_LABEL))
        row.addWidget(self._chosen)
        row.addSpacing(10)
        self._under = label("", theme.tabular(12), theme.TEXT_FAINT)
        row.addWidget(self._under)
        row.addStretch()
        block.addLayout(row)


        holder.setLayout(block)
        return holder

    def _build_buttons(self) -> QtWidgets.QHBoxLayout:
        row = hbox(9)
        again = controls.OutlineButton(tr("Chụp lại"), padding="9px 14px")
        again.setToolTip(tr("Chụp lại cửa sổ game — dùng khi đã chuyển sang màn hình khác"))
        again.clicked.connect(self._recapture)
        row.addWidget(again)

        restore = controls.OutlineButton(tr("Về mặc định"), padding="9px 14px")
        restore.setToolTip(tr("Quay lại điểm %d, %d") % self._default)
        restore.clicked.connect(lambda: self._set_point(self._default))
        row.addWidget(restore)

        row.addStretch()
        cancel = controls.OutlineButton(tr("Huỷ"), padding="9px 16px")
        cancel.clicked.connect(self.reject)
        row.addWidget(cancel)
        use = controls.OutlineButton(tr("Dùng điểm này"), controls.ACCENT, padding="9px 16px")
        use.clicked.connect(self.accept)
        row.addWidget(use)
        return row

    # ── frame ───────────────────────────────────────────────────────────────

    def _load_frame(self) -> None:
        while self._holder_box.count():
            item = self._holder_box.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self._canvas = None

        pixmap = self._grab()
        if pixmap is None:
            self._fit_notes(0)
            self._holder_box.addWidget(body_text(
                tr("Chưa chụp được cửa sổ game. Mở game lên rồi bấm “Chụp lại” — "
                "hoặc bấm Huỷ và giữ nguyên điểm đang có."),
                13, theme.TEXT_MUTED, justify=True,
            ))
            return

        canvas = _Canvas(pixmap, self._point, max_size=self._canvas_cap(),
                         marks=self._marks, label=self._label)
        canvas.hovered.connect(self._on_hover)
        canvas.picked.connect(self._show_point)
        canvas.left.connect(lambda: self._under.setText(""))
        self._canvas = canvas

        frame = QtWidgets.QFrame()
        frame.setObjectName("pickFrame")
        frame.setStyleSheet(
            "#pickFrame { background: %s; border: 1px solid %s; border-radius: %dpx; }"
            % (theme.INSET, theme.BORDER, theme.RADIUS_SMALL)
        )
        box = vbox(0, margins=(1, 1, 1, 1))
        box.addWidget(canvas, 0, QtCore.Qt.AlignCenter)
        frame.setLayout(box)
        self._holder_box.addWidget(frame, 0, QtCore.Qt.AlignCenter)
        canvas.setFocus()

    def _fit_notes(self, picture_width: int) -> None:
        """Give each wrapped paragraph exactly the height it needs.

        A word-wrapped QLabel cannot know its width when asked for its size, so
        it guesses one — narrow — and answers with the height of that: the
        help text here claimed 165px and needed 90. The dialog sizes itself
        from those answers, so it came out ~130px taller than its contents,
        with gaps between the paragraphs, and on a laptop screen the buttons
        went off the bottom. Pinned to the height at the real width, the
        dialog is as tall as what it shows and nothing more.
        """
        margins = self._column.contentsMargins()
        others = self._column.totalSizeHint().width() - margins.left() - margins.right()
        width = max(picture_width + 2 * PICTURE_BORDER, others)
        for note in self._notes:
            note.setFixedHeight(note.heightForWidth(width))
        self._column.invalidate()

    def _canvas_cap(self) -> Tuple[int, int]:
        """Room left for the picture once everything else in the dialog is laid out.

        Measured with the picture slot empty, so it counts whatever this
        particular picker carries — the marks note, the window drop-down — and
        the help text at the width it will really wrap to. Two passes, because
        a narrower picture makes a narrower dialog, which wraps the text onto
        more lines and leaves less height.
        """
        area = screen_area()
        margins = self._column.contentsMargins()
        side = margins.left() + margins.right() + 2 * PICTURE_BORDER
        if area is None:
            self._fit_notes(MAX_CANVAS[0])
            return MAX_CANVAS
        # Style sheets — the buttons' padding, the drop-down's height — only
        # size a widget once it is polished, which normally waits for show().
        self.ensurePolished()
        room_w = area[0] - WINDOW_FRAME[0] - side
        cap = (max(MIN_CANVAS[0], min(MAX_CANVAS[0], room_w)), MAX_CANVAS[1])
        for _ in range(FIT_PASSES):
            scale = min(1.0, cap[0] / MAX_CANVAS[0], cap[1] / MAX_CANVAS[1])
            self._fit_notes(round(MAX_CANVAS[0] * scale))
            others = self._column.totalSizeHint().height()
            room_h = area[1] - WINDOW_FRAME[1] - others - 2 * PICTURE_BORDER
            fitted = (cap[0], max(MIN_CANVAS[1], min(MAX_CANVAS[1], room_h)))
            if fitted == cap:
                break
            cap = fitted
        return cap

    def _grab(self) -> Optional[QtGui.QPixmap]:
        """The game window, normalised to the reference client size.

        Resized rather than refused when it comes back some other size: the
        saved number has to mean the same thing on every window, and every task
        resizes the window to the reference size before it runs anyway.
        """
        try:
            frame = self._frame_source()
        except Exception:
            frame = None
        pixmap = preview.to_pixmap(frame)
        if pixmap is None:
            return None
        want = QtCore.QSize(*geometry.REFERENCE_CLIENT_SIZE)
        if pixmap.size() != want:
            pixmap = pixmap.scaled(want, QtCore.Qt.IgnoreAspectRatio,
                                   QtCore.Qt.SmoothTransformation)
        return pixmap

    def _recapture(self) -> None:
        if self._canvas is not None:
            self._point = self._canvas.point
        self._load_frame()
        self._show_point(*self._point)

    # ── readout ─────────────────────────────────────────────────────────────

    def _set_point(self, point: Tuple[int, int]) -> None:
        self._point = point
        if self._canvas is not None:
            self._canvas.set_point(point)
        self._show_point(*point)

    def _on_hover(self, x: int, y: int) -> None:
        self._under.setText(tr("con trỏ  %d, %d") % (x, y))

    def _show_point(self, x: int, y: int) -> None:
        self._point = (x, y)
        self._chosen.setText("%d , %d" % (x, y))

    # ── result ──────────────────────────────────────────────────────────────

    def keyPressEvent(self, event: QtGui.QKeyEvent) -> None:
        if event.key() in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter):
            self.accept()
            return
        super().keyPressEvent(event)

    def point(self) -> Tuple[int, int]:
        if self._canvas is not None:
            return self._canvas.point
        return self._point


def choose_point(point: Tuple[int, int],
                 frame_source: Callable[[], Optional[Any]],
                 default: Tuple[int, int],
                 parent: Optional[QtWidgets.QWidget] = None,
                 title: str = tr("Chọn chỗ tự nhấn"),
                 marks: Sequence[Mark] = (),
                 label: str = "",
                 windows: Sequence[Window] = ()
                 ) -> Optional[Tuple[int, int]]:
    """Run the picker. Returns the chosen point, or None if cancelled.

    ``marks`` are points already chosen, drawn numbered on the frame;
    ``label`` is the number the point being picked will go by. ``windows``
    are the open game windows to choose the picture from; with none,
    ``frame_source`` is the picture.
    """
    dialog = PointPicker(point, frame_source, default, parent,
                         title, marks, label, windows)
    if dialog.exec_() != QtWidgets.QDialog.Accepted:
        return None
    return dialog.point()
