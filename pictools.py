"""pic.tools - image converter."""
import os
import sys
import tempfile
import threading
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk
from PIL import Image, ImageGrab

import core

try:  # drag and drop
    from tkinterdnd2 import DND_FILES, TkinterDnD
except ImportError:
    TkinterDnD = None

BASE = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
ICON = BASE / "icon.ico"
FONT = BASE / "fonts" / "Roboto-Bold.ttf"
BG, SIDE, CARD, HOVER, LINE, WHITE = "#0b0b0b", "#101010", "#141414", "#1f1f1f", "#292929", "#f2f2f2"
DROP_TEXT = "Drop images here\nor click to browse"
INFO = """pic.tools  v1.0

A fast, offline image converter.
Your files never leave your computer.

FEATURES
•  PNG, JPEG, WEBP, AVIF, ICO, PDF, BMP, TIFF, GIF
•  Resize from 480p to 4K
•  File size limit in KB
•  Batch conversion and PDF merge

USAGE
•  Drag and drop, browse, or press Ctrl+V
•  Results are saved to your Downloads folder
•  Animated images keep only the first frame

Built with Python, Pillow, CustomTkinter, TkinterDnD2
Released under the MIT License"""


def font(size=14):
    return ("Roboto", -size, "bold")


def downloads():
    """The user's Downloads folder, even if it was moved."""
    path = Path.home() / "Downloads"
    if sys.platform == "win32":
        import winreg
        try:
            key = r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders"
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
                path = Path(winreg.QueryValueEx(k, "{374DE290-123F-4565-9164-39C4925E467B}")[0])
        except OSError:
            pass
    path.mkdir(parents=True, exist_ok=True)
    return str(path)


class App(ctk.CTk):
    def __init__(self):
        ctk.FontManager.load_font(str(FONT))
        super().__init__(fg_color=BG)
        ctk.set_appearance_mode("dark")
        self.title("pic.tools")
        self.geometry("920x660")
        self.minsize(860, 640)
        if sys.platform == "win32":
            self.after(250, lambda: self.iconbitmap(str(ICON)))
        self.files, self.busy = [], False
        v = ctk.StringVar
        self.format, self.resolution = v(value="JPEG"), v(value="Original")
        self.quality, self.max_kb = ctk.IntVar(value=90), v()
        self.rotate, self.background = v(value="0°"), v(value="White")
        self.flags = {k: ctk.BooleanVar(value=k == "sharpen") for k in
                      ("upscale", "sharpen", "gray", "lossless", "metadata", "merge", "open")}

        side = ctk.CTkFrame(self, width=132, corner_radius=0, fg_color=SIDE)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        self.pages, self.tabs = {}, {}
        for name in ("Convert", "Settings", "About"):
            b = self.button(side, name, lambda n=name: self.show(n), height=44)
            b.pack(padx=12, pady=(16 if name == "Convert" else 4, 4), fill="x",
                   side="bottom" if name == "About" else "top")
            self.tabs[name] = b
            self.pages[name] = ctk.CTkFrame(self, fg_color="transparent")
        self.build_main(self.pages["Convert"])
        self.build_settings(self.pages["Settings"])
        ctk.CTkLabel(self.pages["About"], text=INFO, font=font(14), justify="left",
                     text_color=WHITE).pack(expand=True)
        self.show("Convert")
        self.bind("<Control-v>", lambda e: self.paste())
        self.enable_drop()

    def enable_drop(self):
        try:
            TkinterDnD._require(self)
            # every widget must be registered: children do not pass drops to the window
            todo = [self]
            while todo:
                widget = todo.pop()
                todo += widget.winfo_children()
                self.tk.call("tkdnd::drop_target", "register", widget._w, DND_FILES)
                self.tk.call("bind", widget._w, "<<Drop:DND_Files>>",
                             self.register(self.dropped) + " %D")
        except Exception as e:
            self.status.configure(text=f"Drag and drop unavailable: {e}")

    def dropped(self, data):
        self.show("Convert")
        self.add(self.tk.splitlist(data))
        return "copy"

    def button(self, parent, text, command, **kw):
        style = dict(fg_color=CARD, hover_color=HOVER, text_color=WHITE, border_width=1,
                     border_color=LINE, corner_radius=20, height=40, font=font(14))
        style.update(kw)
        return ctk.CTkButton(parent, text=text, command=command, **style)

    def segments(self, parent, values, var):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(pady=5)
        chips = {}
        for value in values:
            chips[value] = self.button(row, value, lambda x=value: var.set(x), width=58,
                                       height=34, font=font(13))
            chips[value].pack(side="left", padx=3)

        def paint(*_):
            for value, chip in chips.items():
                on = value == var.get()
                chip.configure(fg_color=WHITE if on else CARD, text_color="#000000" if on else WHITE,
                               hover_color=WHITE if on else HOVER)

        var.trace_add("write", paint)
        paint()

    def show(self, name):
        for n, page in self.pages.items():
            page.pack_forget()
            active = n == name
            self.tabs[n].configure(fg_color=WHITE if active else SIDE,
                                   border_color=WHITE if active else SIDE,
                                   text_color="#000000" if active else WHITE,
                                   hover_color=WHITE if active else HOVER)
        self.pages[name].pack(side="left", fill="both", expand=True, padx=20, pady=16)

    def build_main(self, page):
        box = ctk.CTkFrame(page, fg_color="transparent")
        box.pack(expand=True, fill="x")
        logo = ctk.CTkImage(Image.open(ICON).convert("RGBA"), size=(80, 80))
        ctk.CTkLabel(box, text="", image=logo).pack()
        ctk.CTkLabel(box, text="pic.tools", font=font(30)).pack(pady=(4, 12))
        self.drop = self.button(box, DROP_TEXT, self.pick, height=130, corner_radius=24,
                                font=font(16))
        self.drop.pack(fill="x", padx=20, pady=8)
        self.segments(box, core.FORMATS, self.format)
        self.segments(box, core.RESOLUTIONS, self.resolution)
        row = ctk.CTkFrame(box, fg_color="transparent")
        row.pack(pady=10)
        self.button(row, "Paste", self.paste, width=100).pack(side="left", padx=4)
        self.button(row, "Clear", self.clear, width=100).pack(side="left", padx=4)
        self.button(row, "Convert  →", self.start, width=180, fg_color=WHITE,
                    hover_color="#ffffff", text_color="#000000").pack(side="left", padx=4)
        self.bar = ctk.CTkProgressBar(box, height=6, progress_color=WHITE, fg_color=CARD)
        self.bar.set(0)
        self.bar.pack(fill="x", padx=24, pady=8)
        self.status = ctk.CTkLabel(box, text="Saves to Downloads", font=font(13), wraplength=650)
        self.status.pack()

    def build_settings(self, page):
        f = ctk.CTkScrollableFrame(page, fg_color="transparent")
        f.pack(fill="both", expand=True)

        def title(text):
            label = ctk.CTkLabel(f, text=text, font=font(14))
            label.pack(anchor="w", pady=(12, 3))
            return label

        q = title("Quality: 90")
        ctk.CTkSlider(f, from_=10, to=100, number_of_steps=90, variable=self.quality,
                      fg_color=LINE, progress_color=WHITE, button_color=WHITE,
                      button_hover_color=WHITE,
                      command=lambda x: q.configure(text=f"Quality: {int(x)}")).pack(fill="x")
        title("Max file size in KB (empty = no limit)")
        ctk.CTkEntry(f, textvariable=self.max_kb, fg_color=CARD, border_color=LINE,
                     corner_radius=12, height=36, font=font(14)).pack(anchor="w")
        title("Rotate")
        self.segments(f, ("0°", "90°", "180°", "270°"), self.rotate)
        title("Background for transparency (JPEG, PDF, BMP)")
        self.segments(f, ("White", "Black"), self.background)
        for key, text in (("upscale", "Upscale small images"),
                          ("sharpen", "Sharpen after resize"), ("gray", "Grayscale"),
                          ("lossless", "Lossless WEBP"),
                          ("metadata", "Keep EXIF (may include location)"),
                          ("merge", "Merge everything into one PDF"),
                          ("open", "Open Downloads when done")):
            ctk.CTkSwitch(f, text=text, variable=self.flags[key], font=font(13),
                          fg_color=LINE, progress_color="#3b82f6",
                          button_color=WHITE).pack(anchor="w", pady=5)

    def add(self, names):
        for name in names:
            if os.path.isfile(name) and name not in self.files:
                self.files.append(name)
        if self.files:
            shown = "\n".join(Path(f).name for f in self.files[-3:])
            self.drop.configure(text=f"{len(self.files)} file(s) selected\n{shown}")

    def pick(self):
        self.add(filedialog.askopenfilenames(filetypes=[
            ("Images", "*.png *.jpg *.jpeg *.webp *.avif *.bmp *.gif *.tif *.tiff *.ico")]))

    def paste(self):
        try:
            data = ImageGrab.grabclipboard()
        except Exception:
            data = None
        if isinstance(data, list):
            self.add(data)
        elif data is not None:
            path = Path(tempfile.mkdtemp()) / "clipboard.png"
            data.save(path)
            self.add([str(path)])
        else:
            self.status.configure(text="No image in clipboard")

    def clear(self):
        self.files.clear()
        self.drop.configure(text=DROP_TEXT)
        self.bar.set(0)
        self.status.configure(text="Saves to Downloads")

    def start(self):
        if self.busy or not self.files:
            self.status.configure(text="Please wait…" if self.busy else "Add some images first")
            return
        limit = self.max_kb.get().strip()
        if limit and not limit.isdigit():
            self.status.configure(text="File size limit must be a whole number")
            return
        o = {k: var.get() for k, var in self.flags.items()}
        o.update(resolution=self.resolution.get(), quality=self.quality.get(),
                 max_kb=int(limit or 0), rotate=int(self.rotate.get()[:-1]),
                 background="white" if self.background.get() == "White" else "black")
        fmt, folder, files = self.format.get(), downloads(), list(self.files)
        self.busy = True
        self.result = {"done": 0, "total": len(files), "errors": [], "folder": None}
        threading.Thread(target=self.work, args=(files, folder, fmt, o), daemon=True).start()
        self.poll(o["open"])

    def work(self, files, folder, fmt, o):
        r = self.result
        if o["merge"] and fmt == "PDF":
            try:
                core.merge_pdf(files, folder, o)
                r["folder"] = folder
            except Exception as e:
                r["errors"].append(str(e))
            r["done"] = r["total"]
            return
        for file in files:
            try:
                core.convert(file, folder, fmt, o)
                r["folder"] = folder
            except Exception as e:
                r["errors"].append(f"{Path(file).name}: {e}")
            r["done"] += 1

    def poll(self, open_after):
        r = self.result
        self.bar.set(r["done"] / r["total"])
        if r["done"] < r["total"]:
            self.status.configure(text=f"{r['done']} of {r['total']}")
            self.after(100, lambda: self.poll(open_after))
            return
        self.busy = False
        self.status.configure(text="\n".join(r["errors"][:4]) or "Saved to Downloads ✓")
        if open_after and r["folder"] and sys.platform == "win32":
            os.startfile(r["folder"])


if __name__ == "__main__":
    App().mainloop()
