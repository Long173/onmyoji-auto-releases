"""The whole of what the Kotlin side calls.

Text goes in and JSON text comes out, so no Python object is ever held over
there. The task list, its options and their defaults come from ``tasks.TASKS``,
the registry the PC app draws itself from: a task added there appears in the
phone's panel with nothing written for it.
"""
from __future__ import annotations

import json
import logging
import os
import sys
import threading
from pathlib import Path
from typing import Any, Dict, Optional
from i18n import tr

logger = logging.getLogger(__name__)

# The app-wide settings that mean something on a phone.
SHARED_KEYS = ("wanted_invite",)
STOP_WAIT_SECONDS = 3.0

_lock = threading.Lock()
_worker: Optional[Any] = None
_task_id = ""
_state: Dict[str, str] = {"outcome": "", "message": "", "notice": ""}


def setup(files_dir: str, language: str = "vi") -> None:
    """Point ``paths`` at the app's own folders. Before anything imports it.

    It already knows two roots, read-only and writable, for the packaged PC
    build; saying "packaged" here picks that branch. ``language`` is the
    phone's, as the Kotlin side decided it, so both halves speak the same one.
    """
    import i18n

    i18n.set_language(language)
    sys.frozen = True
    sys._MEIPASS = str(Path(__file__).resolve().parent)
    sys.executable = os.path.join(files_dir, "app")
    import logging_setup

    logging_setup.configure()
    import paths

    logger.info("Mobile start: %s", paths.describe())


def describe() -> str:
    """Every task and its options, as the panel needs them."""
    import tasks

    return json.dumps({
        "shared": [_field(f) for f in tasks.APP_FIELDS if f.key in SHARED_KEYS],
        "tasks": [{
            "id": spec.id,
            "name": tr(spec.name),
            "summary": tr(spec.summary),
            "progress": tr(spec.progress_label),
            "fields": [_field(f) for f in spec.fields],
        } for spec in tasks.available()],
    }, ensure_ascii=False)


def _field(field) -> Dict[str, Any]:
    return {
        "key": field.key, "kind": field.kind, "label": tr(field.label),
        # Options are kept as they are, shown as their labels.
        "options": list(field.options),
        "labels": [tr(option) for option in field.options],
        "default": field.default,
        "min": field.minimum, "max": field.maximum,
        "suffix": tr(field.suffix).strip(), "special": tr(field.special),
        "disabled_when": list(field.disabled_when),
    }


def reference_point(x: int, y: int, width: int, height: int) -> str:
    """A press on the phone's screen, in the coordinates settings are kept in.

    Undone by ``Geometry.picked``: a fraction of the screen, whatever its shape.
    """
    import geometry
    from mobile_control import picking_box

    reference = geometry.REFERENCE_CLIENT_SIZE
    left, top, inner_width, inner_height = picking_box(width, height)
    return "%d,%d" % (
        _within(round((x - left) * reference[0] / inner_width), reference[0]),
        _within(round((y - top) * reference[1] / inner_height), reference[1]))


def _within(value: int, size: int) -> int:
    return max(0, min(value, size - 1))


def start(task_id: str, options: str, screen) -> str:
    """Start a task. Empty when it is running, else why it is not."""
    global _worker, _task_id
    import tasks
    from mobile_control import MobileControl

    with _lock:
        if _worker is not None and _worker.is_alive():
            return tr("Đang có tác vụ chạy.")
        spec = tasks.get(task_id)
        if spec is None or not spec.is_available:
            return tr("Không có tác vụ này.")
        stored = json.loads(options)
        config = {**tasks.coerce_fields(tasks.APP_FIELDS, stored),
                  **spec.coerce(stored)}
        _state.update(outcome="", message="", notice="")
        try:
            control = MobileControl(screen)
            if not control.client_is_measurable:
                return tr("Chưa chụp được màn hình. Thử bấm Bắt đầu lại.")
            worker = spec.build(1, control, config, _ended("finished"),
                                _ended("error"))
        except Exception as exc:  # noqa: BLE001 - shown to the player
            logger.exception("Could not start %s", task_id)
            return str(exc)
        if hasattr(worker, "set_notice"):
            worker.set_notice(lambda text: _state.update(notice=str(text)))
        _worker, _task_id = worker, task_id
        worker.start()
        logger.info("Started %s with %s", task_id, config)
        return ""


def _ended(outcome: str):
    return lambda message="": _state.update(outcome=outcome, message=str(message))


def stop() -> None:
    worker = _worker
    if worker is not None:
        worker.stop()
        # So that a Start pressed straight after is not told one is running.
        worker.join(STOP_WAIT_SECONDS)


def set_paused(paused: bool) -> None:
    worker = _worker
    if worker is None or not worker.is_alive() or worker.is_paused == paused:
        return
    worker.pause() if paused else worker.resume()


def status() -> str:
    worker = _worker
    running = worker is not None and worker.is_alive()
    notice, _state["notice"] = _state["notice"], ""
    return json.dumps({
        "running": running,
        "task": _task_id,
        "progress": int(getattr(worker, "progress", 0) or 0) if worker else 0,
        "elapsed": int(worker.elapsed_seconds) if worker else 0,
        "outcome": "" if running else _state["outcome"],
        "message": _state["message"],
        "notice": notice,
    }, ensure_ascii=False)
