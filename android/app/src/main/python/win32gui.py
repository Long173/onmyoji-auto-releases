"""Empty on purpose: ``src/`` imports it by name, and nothing here calls it.

The PC code reaches Windows only through ``GameControl`` and the window-resize
helper in ``realm_raid``, and neither runs on a phone — ``mobile_control``
replaces the first, and there is no window to resize.
"""
