# -*- coding: utf-8 -*-
"""把 HTML 片段写入系统剪贴板（CF_HTML 格式），供知乎编辑器粘贴成真实表格。"""
import sys
import ctypes
from ctypes import wintypes


def build_html_clipboard(fragment: str) -> bytes:
    prefix = "<html><body><!--StartFragment-->"
    suffix = "<!--EndFragment--></body></html>"
    header_tpl = (
        "Version:0.9\r\n"
        "StartHTML:{:08d}\r\n"
        "EndHTML:{:08d}\r\n"
        "StartFragment:{:08d}\r\n"
        "EndFragment:{:08d}\r\n"
        "SourceURL:about:blank\r\n"
    )
    hlen = len(header_tpl.format(0, 0, 0, 0, 0).encode("utf-8"))
    prefix_b = prefix.encode("utf-8")
    frag_b = fragment.encode("utf-8")
    suffix_b = suffix.encode("utf-8")
    start_html = hlen
    end_html = hlen + len(prefix_b) + len(frag_b) + len(suffix_b)
    start_fragment = hlen + len(prefix_b)
    end_fragment = start_fragment + len(frag_b)
    header = header_tpl.format(start_html, end_html, start_fragment, end_fragment)
    return header.encode("utf-8") + prefix_b + frag_b + suffix_b


def set_clipboard_html(data: bytes):
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    user32.RegisterClipboardFormatW.argtypes = [wintypes.LPCWSTR]
    user32.RegisterClipboardFormatW.restype = wintypes.UINT
    cf_html = user32.RegisterClipboardFormatW("HTML Format")

    GMEM_MOVEABLE = 0x0002
    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.OpenClipboard.restype = wintypes.BOOL
    kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
    kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    kernel32.GlobalLock.restype = wintypes.LPVOID
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalUnlock.restype = wintypes.BOOL
    user32.EmptyClipboard.restype = wintypes.BOOL
    user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    user32.SetClipboardData.restype = wintypes.HANDLE
    user32.CloseClipboard.argtypes = []
    user32.CloseClipboard.restype = wintypes.BOOL

    if not user32.OpenClipboard(0):
        raise RuntimeError("OpenClipboard failed")
    user32.EmptyClipboard()
    h = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
    ptr = kernel32.GlobalLock(h)
    ctypes.memmove(ptr, data, len(data))
    kernel32.GlobalUnlock(h)
    if not user32.SetClipboardData(cf_html, h):
        user32.CloseClipboard()
        raise RuntimeError("SetClipboardData failed")
    user32.CloseClipboard()
    print("CF_HTML clipboard set, bytes:", len(data), "fmt:", cf_html)


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        frag = f.read()
    set_clipboard_html(build_html_clipboard(frag))
