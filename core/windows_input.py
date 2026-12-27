"""Send Unicode and Air Mouse events through the Windows input queue."""

import ctypes
from ctypes import wintypes


class _Key(ctypes.Structure):
    _fields_ = [("vk", wintypes.WORD), ("scan", wintypes.WORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("extra", ctypes.c_size_t)]


class _Mouse(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG), ("data", wintypes.DWORD),
                ("flags", wintypes.DWORD), ("time", wintypes.DWORD), ("extra", ctypes.c_size_t)]


class _InputData(ctypes.Union):
    _fields_ = [("key", _Key), ("mouse", _Mouse)]


class _Input(ctypes.Structure):
    _fields_ = [("kind", wintypes.DWORD), ("data", _InputData)]


def mouse_input(flags, x=0, y=0, data=0):
    event = _Input(0, _InputData(mouse=_Mouse(x, y, data, flags, 0, 0)))
    send = ctypes.WinDLL("user32", use_last_error=True).SendInput
    send.argtypes = [wintypes.UINT, ctypes.POINTER(_Input), ctypes.c_int]
    send.restype = wintypes.UINT
    if send(1, ctypes.byref(event), ctypes.sizeof(event)) != 1:
        raise OSError("Windows rejected the mouse input.")


def left_button(down):
    """Keep the native cursor position, including negative monitor coordinates."""
    mouse_input(0x0002 if down else 0x0004)  # MOUSEEVENTF_LEFTDOWN / LEFTUP


def type_unicode(text):
    """Send UTF-16 keyboard events without changing the clipboard."""
    keyboard_input, unicode_key, key_up = 1, 0x0004, 0x0002
    encoded = text.encode("utf-16-le")
    inputs = []
    for offset in range(0, len(encoded), 2):
        unit = int.from_bytes(encoded[offset:offset + 2], "little")
        for transition in (0, key_up):
            inputs.append(_Input(keyboard_input, _InputData(key=_Key(0, unit, unicode_key | transition, 0, 0))))
    if inputs:
        send = ctypes.WinDLL("user32", use_last_error=True).SendInput
        send.argtypes = [wintypes.UINT, ctypes.POINTER(_Input), ctypes.c_int]
        send.restype = wintypes.UINT
        batch = (_Input * len(inputs))(*inputs)
        accepted = send(len(inputs), batch, ctypes.sizeof(_Input))
        if accepted != len(inputs):
            if accepted % 2:  # Release the last UTF-16 unit without retyping the accepted prefix.
                send(1, ctypes.byref(inputs[accepted]), ctypes.sizeof(_Input))
            raise OSError("Windows did not accept all keyboard input. Check the focused window.")
