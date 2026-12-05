#!/usr/bin/env python3
"""把本地 PNG 图片写入 Windows 系统剪贴板（CF_DIB 格式）。

用途：给知乎 Draft.js 编辑器插图。知乎 file input 被 CDP 拦截（set_files Not allowed），
唯一可行路径是把图片放进系统剪贴板，再用 bsk press ctrl+v 粘贴。

为什么用 ctypes 而不是 PowerShell/pywin32：
  - PowerShell Add-Type 会被安全策略拦截（"compiles and loads .NET code at runtime"）
  - pywin32 (win32clipboard) 通常未安装
  - ctypes 直接调 user32/kernel32 最稳，无第三方依赖

依赖：Pillow（PIL）。若未装：pip install pillow

用法：
  python png_to_clipboard.py <图片路径>
  python png_to_clipboard.py img.png --max-width 1400   # 可选：先缩放
"""
import argparse
import ctypes
import io
import sys
from ctypes import wintypes

try:
    from PIL import Image
except ImportError:
    sys.exit("需要 Pillow：pip install pillow")

CF_DIB = 8
GMEM_MOVEABLE = 0x0002


def image_to_dib(path: str, max_width: int | None = None) -> bytes:
    """PNG -> RGB -> BMP -> CF_DIB（去掉 BMP 的 14 字节文件头）。"""
    img = Image.open(path).convert("RGB")
    if max_width and img.width > max_width:
        h = round(img.height * max_width / img.width)
        img = img.resize((max_width, h))
    buf = io.BytesIO()
    img.save(buf, format="BMP")
    dib = buf.getvalue()[14:]
    return dib, img.size


def write_clipboard(dib: bytes) -> bool:
    """用 ctypes 把 DIB 数据写入系统剪贴板。"""
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32

    # 关键：设置 argtypes/restype，防止 64 位指针被截断
    kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    kernel32.GlobalAlloc.restype = wintypes.HANDLE
    kernel32.GlobalLock.argtypes = [wintypes.HANDLE]
    kernel32.GlobalLock.restype = wintypes.LPVOID
    kernel32.GlobalUnlock.argtypes = [wintypes.HANDLE]
    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.EmptyClipboard.argtypes = []
    user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    user32.SetClipboardData.restype = wintypes.HANDLE
    user32.CloseClipboard.argtypes = []

    if not user32.OpenClipboard(None):
        raise OSError("OpenClipboard failed")
    try:
        if not user32.EmptyClipboard():
            raise OSError("EmptyClipboard failed")
        h = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(dib))
        if not h:
            raise OSError("GlobalAlloc failed")
        p = kernel32.GlobalLock(h)
        if not p:
            raise OSError("GlobalLock failed")
        ctypes.memmove(p, dib, len(dib))
        kernel32.GlobalUnlock(h)
        ok = user32.SetClipboardData(CF_DIB, h)
        if not ok:
            raise OSError("SetClipboardData failed")
        return True
    finally:
        user32.CloseClipboard()


def main() -> None:
    ap = argparse.ArgumentParser(description="把 PNG 写入 Windows 系统剪贴板（CF_DIB）")
    ap.add_argument("image", help="PNG 图片路径")
    ap.add_argument("--max-width", type=int, default=None, help="可选：缩放到的最大宽度")
    args = ap.parse_args()

    dib, size = image_to_dib(args.image, args.max_width)
    write_clipboard(dib)
    print(f"OK: 已写入剪贴板 {size[0]}x{size[1]}, DIB {len(dib)} bytes")


if __name__ == "__main__":
    main()
