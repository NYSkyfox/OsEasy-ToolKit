import ctypes, array, time, sys, os

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32

outdir = sys.argv[1] if len(sys.argv) > 1 else '.'
SW, SH = 1024, 768

class BITMAPINFOHEADER(ctypes.Structure):
    _fields_=[
        ("size",ctypes.c_uint32),("w",ctypes.c_int32),("h",ctypes.c_int32),
        ("planes",ctypes.c_uint16),("bpp",ctypes.c_uint16),("comp",ctypes.c_uint32),
        ("sz",ctypes.c_uint32),("xpm",ctypes.c_int32),("ypm",ctypes.c_int32),
        ("cu",ctypes.c_uint32),("ci",ctypes.c_uint32)]

def shoot(name):
    hds = user32.GetDC(None)
    hdm = gdi32.CreateCompatibleDC(hds)
    bm = gdi32.CreateCompatibleBitmap(hds, SW, SH)
    gdi32.SelectObject(hdm, bm)
    gdi32.BitBlt(hdm, 0, 0, SW, SH, hds, 0, 0, 0x00CC0020)
    buf = array.array("i", [0]*(SW*SH))
    bi = BITMAPINFOHEADER()
    bi.size = ctypes.sizeof(BITMAPINFOHEADER)
    bi.w = SW; bi.h = -SH; bi.planes = 1; bi.bpp = 32
    gdi32.GetDIBits(hdm, bm, 0, SH,
        ctypes.cast(buf, ctypes.POINTER(ctypes.c_int32)),
        ctypes.byref(bi), 0)
    raw = buf.tobytes()
    path = os.path.join(outdir, name)
    with open(path, "wb") as f:
        f.write(raw)
    gdi32.DeleteObject(bm)
    gdi32.DeleteDC(hdm)
    user32.ReleaseDC(None, hds)
    print("shot:", path, len(raw), "bytes")

def click(x, y):
    user32.SetCursorPos(x, y)
    time.sleep(0.5)
    user32.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(0.1)
    user32.mouse_event(0x0004, 0, 0, 0, 0)
    print("clicked:", x, y)

def type_text(text):
    import ctypes.wintypes
    for ch in text:
        vk = user32.VkKeyScanW(ord(ch)) & 0xFF
        user32.keybd_event(vk, 0, 0, 0)
        time.sleep(0.03)
        user32.keybd_event(vk, 0, 2, 0)
        time.sleep(0.03)
    print("typed:", text)

def key_enter():
    VK_RETURN = 0x0D
    user32.keybd_event(VK_RETURN, 0, 0, 0)
    time.sleep(0.1)
    user32.keybd_event(VK_RETURN, 0, 2, 0)
    print("key: enter")

def key_tab():
    VK_TAB = 0x09
    user32.keybd_event(VK_TAB, 0, 0, 0)
    time.sleep(0.1)
    user32.keybd_event(VK_TAB, 0, 2, 0)
    print("key: tab")

# === SCRIPT (pass actions as args) ===
# Usage: python auto.py <outdir> [action ...]
# Actions: click:x:y  shoot:name  type:text  enter  tab  sleep:sec

args = sys.argv[2:]
for a in args:
    if a.startswith("click:"):
        parts = a.split(":")
        click(int(parts[1]), int(parts[2]))
    elif a.startswith("shoot:"):
        shoot(a.split(":", 1)[1])
    elif a.startswith("type:"):
        type_text(a.split(":", 1)[1])
    elif a == "enter":
        key_enter()
    elif a == "tab":
        key_tab()
    elif a.startswith("sleep:"):
        time.sleep(float(a.split(":", 1)[1]))
    else:
        print("unknown action:", a)

print("DONE")
