"""The welcome screen: the few settings everybody should have seen, once.

The app stops clicking while the cursor is over a game window, so the player
can use the game themselves. Nothing on screen said so, and people who had
left the mouse there took it for a broken tool. So that choice is put to
them, along with the language, the text size and the answer to co-op invites.

Once per installation: a new one on its first launch, an older one the first
time it runs a version that has this screen, filled in with what it uses now.
Normally :func:`ask` shows it before the main window is built, so the language
picked is the one the window is written in. Started by Windows into the tray,
the window already exists: see :meth:`ui.auto_window.AutoWindow._welcome_once`.
"""
from __future__ import annotations

import contextlib
from typing import Dict, Iterator, Mapping, Optional, Tuple

from PyQt5 import QtCore, QtGui, QtWidgets

import i18n
import theme
from i18n import tr
from ui import controls
from ui.primitives import body_text, hbox, label, text_width, vbox

# In the app's own settings store, set once the page has been closed.
SEEN_KEY = "welcome_seen"
SETTINGS = ("language", "text_size", "pause_while_hovering", "wanted_invite")

# Settings values as the store holds them, the default first. Repeated from ``tasks.APP_FIELDS``, which must not be imported before the
# language is chosen; a test holds the two together.
INVITE_ANSWERS = ("Từ chối", "Chấp nhận")
TEXT_SIZES = ("100%", "110%", "125%", "150%")

PAGE_WIDTH = 600
# Left free for the title bar and some air when the text is large.
SCREEN_MARGIN = 60
SCENE_HEIGHT = 112
TITLE_BAR = 14
RADIO_SIZE = 16

# The arrow cursor, tip at the origin.
_ARROW = ((0, 0), (0, 20), (4.6, 15.6), (8, 23), (11.4, 21.4), (8.2, 14.4),
          (14.4, 14.4))


def _one_of(options: Tuple[str, ...], value: object) -> str:
    return str(value) if value in options else options[0]


def _heading(text: str, size: int) -> QtWidgets.QLabel:
    heading = label(text, theme.display(size), theme.TEXT)
    heading.setWordWrap(True)
    return heading


class HoverScene(QtWidgets.QWidget):
    """A game window with the mouse over it, and the tool waiting or working."""

    def __init__(self, waits: bool, parent: Optional[QtWidgets.QWidget] = None) -> None:
        super().__init__(parent)
        self._waits = waits
        self._lit = False
        self.setFixedHeight(SCENE_HEIGHT)

    def set_lit(self, lit: bool) -> None:
        self._lit = lit
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802 - Qt's name
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        colour = QtGui.QColor(theme.ACCENT if self._lit else theme.TEXT_LABEL)

        game = QtCore.QRectF(self.rect()).adjusted(1, 1, -1, -1)
        painter.setPen(QtGui.QPen(colour, 1.2))
        painter.setBrush(QtGui.QColor(theme.INSET))
        painter.drawRoundedRect(game, theme.RADIUS, theme.RADIUS)
        bar = game.top() + TITLE_BAR
        painter.drawLine(QtCore.QPointF(game.left(), bar),
                         QtCore.QPointF(game.right(), bar))

        middle = QtCore.QPointF(game.center().x(), (bar + game.bottom()) / 2)
        painter.setPen(QtCore.Qt.NoPen)
        painter.setBrush(colour)
        if self._waits:
            for x in (-11, 4):
                painter.drawRect(QtCore.QRectF(middle.x() + x, middle.y() - 14, 7, 28))
        else:
            painter.drawPolygon(QtGui.QPolygonF([
                middle + QtCore.QPointF(-9, -14), middle + QtCore.QPointF(-9, 14),
                middle + QtCore.QPointF(14, 0)]))

        tip = middle + QtCore.QPointF(44, 2)
        painter.setPen(QtGui.QPen(QtGui.QColor(theme.WINDOW), 1.2))
        painter.setBrush(QtGui.QColor(theme.TEXT))
        painter.drawPolygon(QtGui.QPolygonF(
            [tip + QtCore.QPointF(x, y) for x, y in _ARROW]))


class ChoiceCard(QtWidgets.QAbstractButton):
    """One answer: a picture, its name and what it means. All of it clicks."""

    def __init__(self, waits: bool, title: str, note: str,
                 parent: Optional[QtWidgets.QWidget] = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setText(title)              # what a screen reader says
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.setAttribute(QtCore.Qt.WA_Hover)
        policy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Expanding,
                                       QtWidgets.QSizePolicy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)

        column = vbox(0, margins=(16, 16, 16, 16))
        self._scene = HoverScene(waits)
        column.addWidget(self._scene)
        column.addSpacing(14)
        row = hbox(0)
        row.addSpacing(RADIO_SIZE + 10)  # the radio is painted here
        self._name = label(title, theme.body(15, weight=600), theme.TEXT)
        self._name.setWordWrap(True)
        row.addWidget(self._name, 1)
        column.addLayout(row)
        column.addSpacing(6)
        column.addWidget(body_text(note, 13, theme.TEXT_SECONDARY))
        column.addStretch()
        self.setLayout(column)
        for child in self.findChildren(QtWidgets.QWidget):
            child.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents)
        self.toggled.connect(self._scene.set_lit)

    def sizeHint(self) -> QtCore.QSize:  # noqa: N802 - Qt's name
        return self.layout().sizeHint()

    def hasHeightForWidth(self) -> bool:  # noqa: N802 - Qt's name
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802 - Qt's name
        return self.layout().heightForWidth(width)

    def paintEvent(self, _event) -> None:  # noqa: N802 - Qt's name
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        lit = self.isChecked()
        # Gold only on the answer picked: keyboard focus in gold read as both.
        edge = (theme.ACCENT if lit else theme.CONTROL_HOVER
                if self.hasFocus() or self.underMouse() else theme.BORDER)
        painter.setPen(QtGui.QPen(QtGui.QColor(edge), 1.6 if lit else 1))
        painter.setBrush(QtGui.QColor(theme.CARD))
        painter.drawRoundedRect(QtCore.QRectF(self.rect()).adjusted(1, 1, -1, -1),
                                theme.RADIUS, theme.RADIUS)

        ring = QtCore.QRectF(16.5, self._name.geometry().center().y() - RADIO_SIZE / 2 + 2,
                             RADIO_SIZE - 1, RADIO_SIZE - 1)
        painter.setPen(QtGui.QPen(
            QtGui.QColor(theme.ACCENT if lit else theme.CONTROL_HOVER), 1.4))
        painter.setBrush(QtCore.Qt.NoBrush)
        painter.drawEllipse(ring)
        if lit:
            painter.setPen(QtCore.Qt.NoPen)
            painter.setBrush(QtGui.QColor(theme.ACCENT))
            painter.drawEllipse(ring.adjusted(4, 4, -4, -4))


class Welcome(QtWidgets.QDialog):
    """Asks everything on one page. :meth:`settings` holds the answers.

    Picking a language or a size rewrites the page in it, and only the page:
    a main window behind it keeps its own until the answers are applied.
    """

    def __init__(self, current: Mapping[str, object],
                 parent: Optional[QtWidgets.QWidget] = None) -> None:
        super().__init__(parent)
        self.language = i18n.code_for(current.get("language")) or i18n.language()
        self.text_size = _one_of(TEXT_SIZES, current.get("text_size"))
        self.invite_answer = _one_of(INVITE_ANSWERS, current.get("wanted_invite"))
        self.setWindowFlag(QtCore.Qt.WindowContextHelpButtonHint, False)
        # At 150% the page is taller than a small laptop's screen.
        self._scroll = QtWidgets.QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self._scroll.setFocusPolicy(QtCore.Qt.NoFocus)
        outer = vbox(0)
        outer.addWidget(self._scroll)
        self.setLayout(outer)
        # QSettings gives booleans back as the strings 'true' and 'false'.
        waits = str(current.get("pause_while_hovering", True)).lower() != "false"
        self._write_page(waits)

    def settings(self) -> Dict[str, object]:
        """What to store. Closed with the cross, only what was already visible:
        the language and the text size."""
        seen = {"language": i18n.OPTIONS[self.language], "text_size": self.text_size}
        if self.result() != QtWidgets.QDialog.Accepted:
            return seen
        return {**seen, "pause_while_hovering": self.waiting.isChecked(),
                "wanted_invite": self.invite_answer}

    @contextlib.contextmanager
    def _as_picked(self) -> Iterator[None]:
        """Text made in here is in the language and size picked on the page."""
        language, scale = i18n.language(), theme.text_scale()
        i18n.set_language(self.language)
        theme.set_text_scale(int(self.text_size.rstrip("%")) / 100)
        try:
            yield
        finally:
            i18n.set_language(language)
            theme.set_text_scale(scale)

    def _write_page(self, waits: bool) -> None:
        with self._as_picked():
            text_width(self, PAGE_WIDTH)
            self._build_page(waits)
        self._fit()

    def _build_page(self, waits: bool) -> None:
        self._page = QtWidgets.QWidget()
        self.setWindowTitle(tr("Trước khi chạy auto"))
        column = vbox(0, margins=(26, 24, 26, 22))
        column.addWidget(_heading(tr("Chào mừng bạn đến với Onmyoji Tool"), 27))
        column.addSpacing(16)
        column.addLayout(self._language_row())
        column.addSpacing(10)
        column.addLayout(self._size_row())
        column.addSpacing(22)
        column.addWidget(_heading(tr("Khi chuột nằm trên cửa sổ game"), 21))
        column.addSpacing(6)
        column.addWidget(body_text(tr("Bạn muốn tool làm gì?")))
        column.addSpacing(18)
        column.addLayout(self._answer_cards(waits))
        column.addSpacing(22)
        column.addLayout(self._invite_row())
        column.addSpacing(18)
        column.addLayout(self._bottom_row())
        self._page.setLayout(column)

        old = self._scroll.takeWidget()
        if old is not None:
            old.deleteLater()            # it holds the chip being clicked
        self._scroll.setWidget(self._page)
        (self.waiting if waits else self.working).setFocus()

    def _language_row(self) -> QtWidgets.QHBoxLayout:
        # In both languages: whoever needs it may not read the current one.
        return self._chip_row(body_text("Ngôn ngữ / Language"),
                              [(name, code) for code, name in i18n.OPTIONS.items()],
                              self.language, self._speak)

    def _size_row(self) -> QtWidgets.QHBoxLayout:
        return self._chip_row(body_text(tr("Cỡ chữ")),
                              [(size, size) for size in TEXT_SIZES],
                              self.text_size, self._resize_text)

    def _invite_row(self) -> QtWidgets.QHBoxLayout:
        words = QtWidgets.QWidget()
        column = vbox(6)
        column.addWidget(_heading(tr("Khi có người mời truy nã"), 21))
        column.addWidget(body_text(
            tr("Lời mời che màn hình game nên tool luôn trả lời thay bạn."),
            13, theme.TEXT_SECONDARY))
        words.setLayout(column)
        return self._chip_row(words, [(tr(a), a) for a in INVITE_ANSWERS],
                              self.invite_answer, self._answer_invites)

    def _chip_row(self, title: QtWidgets.QWidget, choices, current: str,
                  pick) -> QtWidgets.QHBoxLayout:
        """``title`` on the left, one chip per (text, value) on the right."""
        row = hbox(10)
        row.addWidget(title, 1, QtCore.Qt.AlignVCenter)
        group = QtWidgets.QButtonGroup(self._page)
        for text, value in choices:
            chip = controls.Chip(text)
            chip.setChecked(value == current)
            chip.clicked.connect(lambda _on, value=value: pick(value))
            group.addButton(chip)
            row.addWidget(chip, 0, QtCore.Qt.AlignVCenter)
        return row

    def _answer_invites(self, answer: str) -> None:
        self.invite_answer = answer

    def _resize_text(self, size: str) -> None:
        self.text_size = size
        self._write_page(self.waiting.isChecked())

    def _speak(self, code: str) -> None:
        self.language = code
        self._write_page(self.waiting.isChecked())

    def _answer_cards(self, waits: bool) -> QtWidgets.QHBoxLayout:
        self.waiting = ChoiceCard(
            True, tr("Ngừng bấm (khuyên dùng)"),
            tr("Để bạn tự thao tác trong game. Đưa chuột ra ngoài là tool bấm tiếp."))
        self.working = ChoiceCard(
            False, tr("Vẫn bấm"),
            tr("Để chuột đâu cũng được. Di chuột trong game lúc tool đang bấm "
               "có thể làm màn hình game bị kéo lệch."))
        group = QtWidgets.QButtonGroup(self._page)
        cards = hbox(16)
        for card in (self.waiting, self.working):
            group.addButton(card)
            cards.addWidget(card, 1)
        (self.waiting if waits else self.working).setChecked(True)
        return cards

    def _bottom_row(self) -> QtWidgets.QHBoxLayout:
        row = hbox(16)
        row.addWidget(body_text(tr("Đổi lại lúc nào cũng được trong Cài đặt."),
                                13, theme.TEXT_MUTED), 1, QtCore.Qt.AlignVCenter)
        done = controls.OutlineButton(tr("Bắt đầu"), controls.ACCENT)
        done.setDefault(True)
        done.clicked.connect(self.accept)
        row.addWidget(done)
        return row

    def _fit(self) -> None:
        """As tall as the page, or as the screen when the text is large."""
        # Asked of the layout: wrapped text hints at the height of a narrower
        # column than it gets, which left empty bands between the lines.
        screen = (self.screen() if hasattr(self, "screen")
                  else QtWidgets.QApplication.primaryScreen())
        room = screen.availableGeometry()
        most = room.height() - SCREEN_MARGIN
        layout = self._page.layout()
        tall = layout.heightForWidth(self.width())
        if tall > most:                  # the scroll bar takes some width
            tall = layout.heightForWidth(
                self.width() - self._scroll.verticalScrollBar().sizeHint().width())
        self._page.setFixedHeight(tall)
        self.setFixedHeight(min(tall, most))
        if self.isVisible():
            frame = self.frameGeometry()
            frame.moveCenter(room.center())   # it grows down off the screen
            self.move(frame.topLeft())

    def showEvent(self, event) -> None:  # noqa: N802 - Qt's name
        self._fit()
        super().showEvent(event)


def ask(store: QtCore.QSettings, woken=None) -> None:
    """Show it before the main window is built, and leave the answers in effect.

    ``woken`` is the signal of a second launch: the window it would bring back
    does not exist yet, so this page comes to the front instead.
    """
    page = Welcome({key: store.value(key) for key in SETTINGS
                    if store.value(key) is not None})
    if woken is not None:
        woken.connect(page.activateWindow)
    page.exec_()
    for key, value in page.settings().items():
        store.setValue(key, value)
    store.setValue(SEEN_KEY, True)
    i18n.set_language(page.language)
    page.deleteLater()


def seen(store: QtCore.QSettings) -> bool:
    return str(store.value(SEEN_KEY, False)).lower() == "true"
