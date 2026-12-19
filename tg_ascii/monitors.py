"""Work area of the monitor under a point, for placing windows and menus.

Tk only reports the size of the main screen. Clamping to ``0..screenwidth``
moved menus, pop-overs and windows shown on a second monitor to the main one.
"""
import sys


def _windows_area(x, y):
    import ctypes
    from ctypes import wintypes

    class MONITORINFO(ctypes.Structure):
        _fields_ = [('cbSize', wintypes.DWORD), ('rcMonitor', wintypes.RECT),
                    ('rcWork', wintypes.RECT), ('dwFlags', wintypes.DWORD)]

    user32 = ctypes.windll.user32
    user32.MonitorFromPoint.restype = wintypes.HMONITOR
    user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
    user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MONITORINFO)]
    monitor = user32.MonitorFromPoint(wintypes.POINT(int(x), int(y)), 2)  # MONITOR_DEFAULTTONEAREST
    info = MONITORINFO()
    info.cbSize = ctypes.sizeof(MONITORINFO)
    if not monitor or not user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
        return None
    rect = info.rcWork
    return rect.left, rect.top, rect.right, rect.bottom


def area(widget, x, y):
    """(left, top, right, bottom) of the monitor that holds the point x, y."""
    if sys.platform == 'win32':
        try:
            found = _windows_area(x, y)
        except Exception:
            found = None  # Any failure falls back to Tk's own measures.
        if found and found[2] > found[0] and found[3] > found[1]:
            return found
    width, height = max(1, widget.winfo_screenwidth()), max(1, widget.winfo_screenheight())
    # Outside the main screen: another monitor. Without its size, assume the
    # main screen's, tiled from it, so the point stays on its own monitor.
    left, top = (int(x) // width) * width, (int(y) // height) * height
    return left, top, left + width, top + height


def window_area(window):
    """Work area of the monitor holding the middle of a window."""
    try:
        x = window.winfo_rootx() + max(1, window.winfo_width()) // 2
        y = window.winfo_rooty() + max(1, window.winfo_height()) // 2
    except Exception:
        x = y = 0
    return area(window, x, y)
