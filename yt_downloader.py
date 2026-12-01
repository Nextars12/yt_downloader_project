import os, re, shutil, sys, tempfile, threading, tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox
import customtkinter as ctk
import yt_dlp

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

def res_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent

def find_icon() -> Path | None:
    d = res_dir()
    for p in [d / "logo.ico", Path.cwd() / "logo.ico", d / "logo.png", Path.cwd() / "logo.png"]:
        if p.is_file():
            return p
    return None

def find_ffmpeg() -> str | None:
    d = res_dir()
    winget = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft/WinGet/Packages/Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe/ffmpeg-9.1-full_build/bin/ffmpeg.exe"
    for p in [d / "ffmpeg.exe", Path.cwd() / "ffmpeg.exe", winget]:
        if p.is_file():
            return str(p)
    return shutil.which("ffmpeg")

def clean_name(s: str) -> str:
    s = re.sub(r'[\\/*?:"<>|]+', "_", s).strip()
    return s[:120] if s else "video"

class GlassCard(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        kwargs.setdefault("corner_radius", 16)
        kwargs.setdefault("fg_color", ("#121824", "#121824"))
        kwargs.setdefault("border_width", 1)
        kwargs.setdefault("border_color", ("#2b3952", "#2b3952"))
        super().__init__(master, **kwargs)

class App(ctk.CTk):
    QUALITIES = ["Best available", "4K (2160p)", "1440p (2K)", "1080p (Full HD)", "720p (HD)", "Audio MP3 (320 kbps)"]

    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        self.title("YouTube Downloader")
        self.geometry("660x450")
        self.minsize(580, 420)
        self.configure(fg_color="#090d14")
        self.busy = False
        self.ffmpeg = find_ffmpeg()
        self.icon = find_icon()
        self._badge = None
        self._set_icon()
        self._ui()
        self._ff_status()

    def _set_icon(self):
        if not self.icon:
            return
        try:
            if self.icon.suffix.lower() == ".ico":
                self.iconbitmap(str(self.icon))
            elif HAS_PIL:
                ico = Path(tempfile.gettempdir()) / "yt_dl_icon.ico"
                Image.open(self.icon).convert("RGBA").save(ico, format="ICO", sizes=[(16, 16), (32, 32), (48, 48)])
                self.iconbitmap(str(ico))
        except Exception:
            pass

    def _ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        top = GlassCard(self, fg_color="#101622", border_color="#253248")
        top.grid(row=0, column=0, padx=18, pady=(18, 10), sticky="ew")
        top.grid_columnconfigure(1, weight=1)

        if HAS_PIL and self.icon:
            try:
                img = Image.open(self.icon).convert("RGBA")
                self._badge = ctk.CTkImage(light_image=img, dark_image=img, size=(36, 36))
                ctk.CTkLabel(top, text="", image=self._badge).grid(row=0, column=0, padx=(14, 10), pady=12)
            except Exception:
                pass

        ctk.CTkLabel(top, text="YouTube Downloader", font=ctk.CTkFont(size=19, weight="bold"), text_color="#f8fafc").grid(row=0, column=1, sticky="w", pady=12)
        self.ff_lbl = ctk.CTkLabel(top, text="FFmpeg: ...", font=ctk.CTkFont(size=11, weight="bold"), fg_color="#1a2436", corner_radius=8, padx=10, pady=4)
        self.ff_lbl.grid(row=0, column=2, padx=14, pady=12)

        card = GlassCard(self)
        card.grid(row=1, column=0, padx=18, pady=(0, 18), sticky="nsew")
        card.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(card, text="URL", font=ctk.CTkFont(size=11, weight="bold"), text_color="#93c5fd").grid(row=0, column=0, padx=18, pady=(16, 4), sticky="w")
        self.url_in = ctk.CTkEntry(card, placeholder_text="https://www.youtube.com/watch?v=...", height=38, corner_radius=10, fg_color="#0c111a", border_color="#29374f")
        self.url_in.grid(row=1, column=0, columnspan=2, padx=(18, 8), pady=(0, 12), sticky="ew")
        ctk.CTkButton(card, text="Paste", width=80, height=38, corner_radius=10, fg_color="#1a2436", hover_color="#25334c", command=self._paste).grid(row=1, column=2, padx=(0, 18), pady=(0, 12))

        ctk.CTkLabel(card, text="QUALITY", font=ctk.CTkFont(size=11, weight="bold"), text_color="#93c5fd").grid(row=2, column=0, padx=(18, 8), pady=(0, 4), sticky="w")
        ctk.CTkLabel(card, text="FOLDER", font=ctk.CTkFont(size=11, weight="bold"), text_color="#93c5fd").grid(row=2, column=1, columnspan=2, padx=(8, 18), pady=(0, 4), sticky="w")

        self.qual = ctk.CTkOptionMenu(card, values=self.QUALITIES, width=175, height=36, corner_radius=10, fg_color="#172030", button_color="#223047")
        self.qual.set("1080p (Full HD)")
        self.qual.grid(row=3, column=0, padx=(18, 8), pady=(0, 14), sticky="w")

        self.dir_in = ctk.CTkEntry(card, height=36, corner_radius=10, fg_color="#0c111a", border_color="#29374f")
        self.dir_in.insert(0, str(Path.home() / "Downloads"))
        self.dir_in.grid(row=3, column=1, padx=(8, 8), pady=(0, 14), sticky="ew")
        ctk.CTkButton(card, text="Browse", width=80, height=36, corner_radius=10, fg_color="#1a2436", hover_color="#25334c", command=self._browse).grid(row=3, column=2, padx=(0, 18), pady=(0, 14))

        box = ctk.CTkFrame(card, corner_radius=12, fg_color="#0c111a", border_width=1, border_color="#1f2a3d")
        box.grid(row=4, column=0, columnspan=3, padx=18, pady=(0, 14), sticky="ew")
        box.grid_columnconfigure(0, weight=1)

        self.status = ctk.CTkLabel(box, text="Ready.", text_color="#cbd5e1", font=ctk.CTkFont(size=12))
        self.status.grid(row=0, column=0, padx=12, pady=(8, 4), sticky="w")
        self.pct = ctk.CTkLabel(box, text="0%", text_color="#60a5fa", font=ctk.CTkFont(size=12, weight="bold"))
        self.pct.grid(row=0, column=1, padx=12, pady=(8, 4), sticky="e")
        self.bar = ctk.CTkProgressBar(box, height=9, corner_radius=5, fg_color="#182132", progress_color="#3b82f6")
        self.bar.set(0)
        self.bar.grid(row=1, column=0, columnspan=2, padx=12, pady=(0, 10), sticky="ew")

        self.btn = ctk.CTkButton(card, text="Download", height=42, corner_radius=12, fg_color="#2563eb", hover_color="#1d4ed8", font=ctk.CTkFont(size=14, weight="bold"), command=self._start)
        self.btn.grid(row=5, column=0, columnspan=3, padx=18, pady=(0, 16), sticky="ew")

    def _ff_status(self):
        if self.ffmpeg:
            self.ff_lbl.configure(text="FFmpeg: Ready", fg_color="#122b22", text_color="#4ade80")
        else:
            self.ff_lbl.configure(text="FFmpeg: Missing", fg_color="#2e161b", text_color="#f87171")

    def _paste(self):
        try:
            txt = self.clipboard_get().strip()
            if txt:
                self.url_in.delete(0, tk.END)
                self.url_in.insert(0, txt)
        except tk.TclError:
            pass

    def _browse(self):
        d = filedialog.askdirectory(initialdir=self.dir_in.get() or str(Path.home()))
        if d:
            self.dir_in.delete(0, tk.END)
            self.dir_in.insert(0, d)

    def _set_busy(self, b: bool):
        self.busy = b
        st = "disabled" if b else "normal"
        for w in (self.url_in, self.qual, self.dir_in, self.btn):
            w.configure(state=st)
        self.btn.configure(text="Downloading..." if b else "Download")

    def _prog(self, frac: float, pct: str, msg: str):
        self.after(0, lambda: (self.bar.set(max(0.0, min(1.0, frac))), self.pct.configure(text=pct), self.status.configure(text=msg)))

    def _opts(self, out_dir: Path, q: str) -> dict:
        opts = {
            "outtmpl": str(out_dir / "%(title)s.%(ext)s"),
            "noplaylist": True,
            "progress_hooks": [self._hook],
            "quiet": True,
            "no_warnings": True,
        }
        if self.ffmpeg:
            opts["ffmpeg_location"] = str(Path(self.ffmpeg).parent)

        if q == "Audio MP3 (320 kbps)":
            opts.update({"format": "bestaudio/best", "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "320"}]})
            return opts

        heights = {"4K (2160p)": 2160, "1440p (2K)": 1440, "1080p (Full HD)": 1080, "720p (HD)": 720}
        if q in heights:
            h = heights[q]
            fmt = f"bestvideo[height<={h}][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<={h}]+bestaudio/best[height<={h}]/best"
        else:
            fmt = "bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best"
        opts.update({"format": fmt, "merge_output_format": "mp4"})
        return opts

    def _hook(self, d: dict):
        st = d.get("status")
        if st == "downloading":
            tot = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            cur = d.get("downloaded_bytes") or 0
            spd = f" • {d['speed'] / (1024 * 1024):.1f} MB/s" if d.get("speed") else ""
            if tot > 0:
                self._prog(cur / tot, f"{cur / tot * 100:.1f}%", f"Downloading{spd}")
            else:
                self._prog(0.25, "...", f"Downloading{spd}")
        elif st == "finished":
            self._prog(0.95, "95%", "Merging / converting...")

    def _start(self):
        if self.busy:
            return
        url = self.url_in.get().strip()
        if not url:
            messagebox.showwarning("URL", "Enter a video URL.")
            return
        out_dir = Path(self.dir_in.get().strip() or (Path.home() / "Downloads"))
        out_dir.mkdir(parents=True, exist_ok=True)
        q = self.qual.get()
        if (q == "Audio MP3 (320 kbps)" or "best" not in q.lower()) and not self.ffmpeg:
            messagebox.showerror("FFmpeg", "FFmpeg not found.")
            return

        self._set_busy(True)
        self._prog(0.02, "0%", "Fetching info...")
        threading.Thread(target=self._run, args=(url, out_dir, q), daemon=True).start()

    def _run(self, url: str, out_dir: Path, q: str):
        try:
            with yt_dlp.YoutubeDL(self._opts(out_dir, q)) as ydl:
                info = ydl.extract_info(url, download=False)
                title = clean_name(info.get("title") if info else "video")
                ydl.download([url])
            self._prog(1.0, "100%", f"Done: {title}")
            self.after(0, lambda: messagebox.showinfo("Done", f"Saved to:\n{out_dir}"))
        except Exception as e:
            self._prog(0.0, "0%", "Failed.")
            msg = str(e)
            self.after(0, lambda m=msg: messagebox.showerror("Error", m))
        finally:
            self.after(0, lambda: self._set_busy(False))

if __name__ == "__main__":
    App().mainloop()
