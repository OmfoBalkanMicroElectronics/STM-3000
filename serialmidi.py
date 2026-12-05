import ctypes
from ctypes import wintypes
import json
import math
import os
import threading
import time
import tkinter as tk
from tkinter import ttk
import serial
import serial.tools.list_ports

TE_VM_FLAGS_PARSE_RX = 1

try:
    vmidi = ctypes.WinDLL("teVirtualMIDI64.dll")
except OSError:
    vmidi = ctypes.WinDLL("teVirtualMIDI32.dll")

vmidi.virtualMIDICreatePortEx2.argtypes = [
    ctypes.c_wchar_p,
    ctypes.c_void_p,
    ctypes.c_void_p,
    ctypes.c_uint32,
    ctypes.c_uint32,
]
vmidi.virtualMIDICreatePortEx2.restype = ctypes.c_void_p
vmidi.virtualMIDISendData.argtypes = [
    ctypes.c_void_p,
    ctypes.POINTER(ctypes.c_ubyte),
    ctypes.c_uint32,
]
vmidi.virtualMIDISendData.restype = ctypes.c_bool
vmidi.virtualMIDIGetData.argtypes = [
    ctypes.c_void_p,
    ctypes.POINTER(ctypes.c_ubyte),
    ctypes.POINTER(ctypes.c_uint32),
]
vmidi.virtualMIDIGetData.restype = ctypes.c_bool
vmidi.virtualMIDIClosePort.argtypes = [ctypes.c_void_p]

VIRTUAL_PORT_NAME = "STM-3000"
CONFIG_FILE = "dj_ayarlar.json"

DEFAULT_POT_TASKS = [
    "EQ High (HI)",
    "EQ Mid (MID)",
    "EQ Low (LOW)",
    "Channel Volume",
    "Filter (LPF/HPF)",
    "Gain / Trim",
    "Tempo / Pitch",
    "Crossfader",
    "FX Wet/Dry",
]

DEFAULT_BTN_TASKS = [
    "Play / Pause",
    "Cue",
    "Sync",
    "Headphone Cue",
    "Loop In/Out",
    "EQ High Kill",
    "EQ Low Kill",
    "FX On/Off",
]

SLEEP_OPTIONS = {
    "15 Saniye": 15,
    "30 Saniye": 30,
    "1 Dakika": 60,
    "5 Dakika": 300,
    "Kapalı": 0,
}


def to_lcd_ascii(text):
    tr_map = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    cleaned = text.translate(tr_map)
    return "".join(c if 32 <= ord(c) <= 126 else " " for c in cleaned)


def get_mixxx_track_title():
    user32 = ctypes.windll.user32
    found_title = ""

    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    def enum_cb(hwnd, lparam):
        nonlocal found_title
        length = user32.GetWindowTextLengthW(hwnd)
        if length > 0:
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value
            if "STM32" not in title and (
                title.endswith("| Mixxx") or title.endswith("- Mixxx")
            ):
                clean = (
                    title.replace(" | Mixxx", "").replace(" - Mixxx", "").strip()
                )
                if clean and clean != "Mixxx":
                    found_title = clean
                    return False
        return True

    user32.EnumWindows(WNDENUMPROC(enum_cb), 0)
    return to_lcd_ascii(found_title).strip()


class PotWidget(tk.Frame):
    def __init__(self, parent, title, task, lcd_short, cc, send_cb, save_cb, color):
        super().__init__(
            parent,
            bg="#161822",
            padx=10,
            pady=8,
            highlightbackground="#262938",
            highlightthickness=1,
        )
        self.color = color
        self.value = 0
        self.send_cb = send_cb
        self.save_cb = save_cb

        tk.Label(
            self, text=title, bg="#161822", fg="#94a3b8", font=("Segoe UI", 9, "bold")
        ).pack()
        self.task_var = tk.StringVar(value=task)
        self.combo = ttk.Combobox(
            self,
            textvariable=self.task_var,
            values=DEFAULT_POT_TASKS,
            width=16,
            font=("Segoe UI", 8),
        )
        self.combo.pack(pady=(3, 4))
        self.combo.bind("<<ComboboxSelected>>", lambda e: self.save_cb())

        lcd_row = tk.Frame(self, bg="#161822")
        lcd_row.pack(pady=(0, 4))
        tk.Label(
            lcd_row, text="LCD Adı:", bg="#161822", fg="#94a3b8", font=("Segoe UI", 8)
        ).pack(side=tk.LEFT)
        self.lcd_var = tk.StringVar(value=lcd_short)
        tk.Entry(
            lcd_row,
            textvariable=self.lcd_var,
            width=5,
            bg="#222534",
            fg="#38bdf8",
            insertbackground="white",
            bd=0,
            justify="center",
            font=("Consolas", 9, "bold"),
        ).pack(side=tk.LEFT, padx=4)

        self.canvas = tk.Canvas(
            self, width=96, height=96, bg="#161822", highlightthickness=0
        )
        self.canvas.pack()

        row = tk.Frame(self, bg="#161822")
        row.pack(pady=(2, 0))
        tk.Label(
            row, text="CC:", bg="#161822", fg="#cbd5e1", font=("Segoe UI", 8, "bold")
        ).pack(side=tk.LEFT)
        self.cc_var = tk.IntVar(value=cc)
        tk.Spinbox(
            row,
            from_=1,
            to=98,
            textvariable=self.cc_var,
            width=4,
            bg="#222534",
            fg="white",
            bd=0,
            justify="center",
            command=self.save_cb,
        ).pack(side=tk.LEFT, padx=3)

        self.active_var = tk.BooleanVar(value=True)
        tk.Checkbutton(
            row,
            text="Aktif",
            variable=self.active_var,
            bg="#161822",
            fg="#10b981",
            selectcolor="#11131a",
            activebackground="#161822",
            font=("Segoe UI", 8),
        ).pack(side=tk.LEFT)

        tk.Button(
            self,
            text="Mixxx'e Tanıt",
            command=lambda: self.send_cb(self.get_cc(), 64, "Pot Test"),
            bg="#2563eb",
            fg="white",
            font=("Segoe UI", 8, "bold"),
            bd=0,
            padx=8,
            pady=2,
            cursor="hand2",
        ).pack(pady=(4, 0))
        self.draw()

    def get_cc(self):
        try:
            return max(1, min(98, int(self.cc_var.get())))
        except ValueError:
            return 10

    def set_value(self, val):
        self.value = max(0, min(127, val))
        self.draw()

    def draw(self):
        self.canvas.delete("all")
        cx, cy, r = 48, 46, 33
        self.canvas.create_arc(
            cx - r,
            cy - r,
            cx + r,
            cy + r,
            start=225,
            extent=-270,
            style=tk.ARC,
            width=6,
            outline="#2a2d3d",
        )
        angle = (self.value / 127.0) * 270
        if angle > 0:
            self.canvas.create_arc(
                cx - r,
                cy - r,
                cx + r,
                cy + r,
                start=225,
                extent=-angle,
                style=tk.ARC,
                width=6,
                outline=self.color,
            )
        self.canvas.create_oval(
            cx - 23,
            cy - 23,
            cx + 23,
            cy + 23,
            fill="#222534",
            outline="#383c52",
            width=2,
        )
        rad = math.radians(225 - angle)
        self.canvas.create_line(
            cx,
            cy,
            cx + 17 * math.cos(rad),
            cy - 17 * math.sin(rad),
            fill=self.color,
            width=3,
            capstyle=tk.ROUND,
        )
        self.canvas.create_text(
            cx,
            cy,
            text=f"%{int((self.value / 127) * 100)}",
            fill="white",
            font=("Segoe UI", 8, "bold"),
        )
        self.canvas.create_text(
            cx, 89, text=f"{self.value}", fill=self.color, font=("Consolas", 8, "bold")
        )


class BtnWidget(tk.Frame):
    def __init__(self, parent, title, task, cc, send_cb, save_cb, color):
        super().__init__(
            parent,
            bg="#161822",
            padx=12,
            pady=8,
            highlightbackground="#262938",
            highlightthickness=1,
        )
        self.color = color
        self.send_cb = send_cb
        self.save_cb = save_cb

        tk.Label(
            self, text=title, bg="#161822", fg="#94a3b8", font=("Segoe UI", 9, "bold")
        ).pack()
        self.task_var = tk.StringVar(value=task)
        self.combo = ttk.Combobox(
            self,
            textvariable=self.task_var,
            values=DEFAULT_BTN_TASKS,
            width=18,
            font=("Segoe UI", 8),
        )
        self.combo.pack(pady=(3, 5))
        self.combo.bind("<<ComboboxSelected>>", lambda e: self.save_cb())

        self.pad = tk.Label(
            self,
            text="BEKLİYOR",
            width=18,
            height=1,
            bg="#222534",
            fg="#64748b",
            font=("Segoe UI", 9, "bold"),
            pady=3,
        )
        self.pad.pack(pady=2)

        row = tk.Frame(self, bg="#161822")
        row.pack(pady=(3, 0))
        tk.Label(
            row, text="CC:", bg="#161822", fg="#cbd5e1", font=("Segoe UI", 8, "bold")
        ).pack(side=tk.LEFT)
        self.cc_var = tk.IntVar(value=cc)
        tk.Spinbox(
            row,
            from_=1,
            to=98,
            textvariable=self.cc_var,
            width=4,
            bg="#222534",
            fg="white",
            bd=0,
            justify="center",
            command=self.save_cb,
        ).pack(side=tk.LEFT, padx=4)

        self.active_var = tk.BooleanVar(value=True)
        tk.Checkbutton(
            row,
            text="Aktif",
            variable=self.active_var,
            bg="#161822",
            fg="#10b981",
            selectcolor="#11131a",
            activebackground="#161822",
            font=("Segoe UI", 8),
        ).pack(side=tk.LEFT)

        tk.Button(
            self,
            text="Mixxx'e Tanıt",
            command=self.teach_mixxx,
            bg="#2563eb",
            fg="white",
            font=("Segoe UI", 8, "bold"),
            bd=0,
            padx=8,
            pady=2,
            cursor="hand2",
        ).pack(pady=(3, 0))

    def get_cc(self):
        try:
            return max(1, min(98, int(self.cc_var.get())))
        except ValueError:
            return 60

    def set_state(self, pressed):
        if pressed:
            self.pad.config(text="BASILDI ●", bg=self.color, fg="#11131a")
        else:
            self.pad.config(text="BEKLİYOR", bg="#222534", fg="#64748b")

    def teach_mixxx(self):
        cc = self.get_cc()
        self.send_cb(cc, 127, "Buton Bas")
        self.set_state(True)
        self.after(
            220,
            lambda: (self.send_cb(cc, 0, "Buton Bırak"), self.set_state(False)),
        )


class STM32DJApp:
    def __init__(self, root):
        self.root = root
        self.root.title("STM32-Traktor Kontrol Paneli")
        self.root.geometry("710x775")
        self.root.configure(bg="#11131a")
        self.root.resizable(False, False)

        self.app_alive = True
        self.running = False
        self.ser = None
        self.serial_lock = threading.Lock()
        self.midi_port = vmidi.virtualMIDICreatePortEx2(
            VIRTUAL_PORT_NAME, None, None, 65535, TE_VM_FLAGS_PARSE_RX
        )

        self.cfg = self.load_config()
        self.build_ui()
        self.refresh_ports()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        threading.Thread(target=self.midi_feedback_loop, daemon=True).start()

    def load_config(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {
            "port": "COM19",
            "sleep_label": "30 Saniye",
            "sleep_line1": "   UYKU MODU (zzZ)  ",
            "sleep_line2": "  Dokununca uyanir  ",
            "sleep_backlight": True,
            "pots": [
                {"task": "EQ High (HI)", "lcd": "HI", "cc": 10},
                {"task": "EQ Mid (MID)", "lcd": "MID", "cc": 11},
                {"task": "EQ Low (LOW)", "lcd": "LOW", "cc": 12},
            ],
            "btns": [
                {"task": "Play / Pause", "cc": 60},
                {"task": "Cue", "cc": 61},
            ],
        }

    def save_config(self):
        data = {
            "port": self.port_var.get(),
            "sleep_label": self.sleep_var.get(),
            "sleep_line1": self.slp1_var.get(),
            "sleep_line2": self.slp2_var.get(),
            "sleep_backlight": self.slp_bl_var.get(),
            "pots": [
                {"task": p.task_var.get(), "lcd": p.lcd_var.get(), "cc": p.get_cc()}
                for p in self.pots
            ],
            "btns": [
                {"task": b.task_var.get(), "cc": b.get_cc()} for b in self.btns
            ],
        }
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def send_cc(self, cc, val, source=""):
        if self.midi_port:
            packet = (ctypes.c_ubyte * 3)(0xB0, cc, val)
            vmidi.virtualMIDISendData(self.midi_port, packet, 3)
            self.root.after(
                0,
                self.log_lbl.config,
                {"text": f"Son Sinyal -> CC {cc} | Değer: {val} ({source})"},
            )

    def send_serial_cmd(self, text):
        with self.serial_lock:
            if self.ser and self.ser.is_open:
                try:
                    self.ser.write((text + "\n").encode("ascii", errors="ignore"))
                except Exception:
                    pass

    def sync_settings_to_stm32(self):
        if not (self.ser and self.ser.is_open):
            return
        self.save_config()
        n1 = to_lcd_ascii(self.pots[0].lcd_var.get()).strip()[:3] or "P1"
        n2 = to_lcd_ascii(self.pots[1].lcd_var.get()).strip()[:3] or "P2"
        n3 = to_lcd_ascii(self.pots[2].lcd_var.get()).strip()[:3] or "P3"
        sec = SLEEP_OPTIONS.get(self.sleep_var.get(), 30)
        s1 = to_lcd_ascii(self.slp1_var.get())[:20]
        s2 = to_lcd_ascii(self.slp2_var.get())[:20]
        bl = 1 if self.slp_bl_var.get() else 0
        self.send_serial_cmd(f"#NAMES:{n1},{n2},{n3}")
        time.sleep(0.03)
        self.send_serial_cmd(f"#SLPTXT1:{s1}")
        time.sleep(0.03)
        self.send_serial_cmd(f"#SLPTXT2:{s2}")
        time.sleep(0.03)
        self.send_serial_cmd(f"#SLPBL:{bl}")
        time.sleep(0.03)
        self.send_serial_cmd(f"#SLEEP:{sec}")
        self.log_lbl.config(
            text=f"LCD ve Uyku Yazı Ayarları ({self.sleep_var.get()}) güncellendi!"
        )

    def build_ui(self):
        top = tk.Frame(self.root, bg="#1a1d29", pady=10, padx=15)
        top.pack(fill=tk.X)
        tk.Label(
            top,
            text="STM32 PORT:",
            bg="#1a1d29",
            fg="#94a3b8",
            font=("Segoe UI", 9, "bold"),
        ).pack(side=tk.LEFT)
        self.port_var = tk.StringVar(value=self.cfg.get("port", "COM19"))
        self.port_combo = ttk.Combobox(
            top, textvariable=self.port_var, width=9, state="readonly"
        )
        self.port_combo.pack(side=tk.LEFT, padx=5)
        tk.Button(
            top,
            text="↻",
            command=self.refresh_ports,
            bg="#2a2d3d",
            fg="white",
            bd=0,
            padx=7,
            cursor="hand2",
        ).pack(side=tk.LEFT, padx=(0, 8))
        self.connect_btn = tk.Button(
            top,
            text="BAĞLAN & AKTAR",
            command=self.toggle_connection,
            bg="#10b981",
            fg="white",
            font=("Segoe UI", 9, "bold"),
            bd=0,
            padx=12,
            pady=4,
            cursor="hand2",
        )
        self.connect_btn.pack(side=tk.LEFT)
        self.status_lbl = tk.Label(
            top,
            text="● Bağlı Değil",
            bg="#1a1d29",
            fg="#f59e0b",
            font=("Segoe UI", 9, "bold"),
        )
        self.status_lbl.pack(side=tk.RIGHT)

        now_box = tk.Frame(
            self.root,
            bg="#161822",
            padx=14,
            pady=8,
            highlightbackground="#262938",
            highlightthickness=1,
        )
        now_box.pack(fill=tk.X, padx=17, pady=(10, 4))

        r_track = tk.Frame(now_box, bg="#161822")
        r_track.pack(fill=tk.X)
        tk.Label(
            r_track,
            text="ÇALAN MÜZİK:",
            bg="#161822",
            fg="#38bdf8",
            font=("Segoe UI", 8, "bold"),
        ).pack(side=tk.LEFT)
        self.track_lbl = tk.Label(
            r_track,
            text="Müzik bekleniyor...",
            bg="#161822",
            fg="white",
            font=("Segoe UI", 9, "bold"),
        )
        self.track_lbl.pack(side=tk.LEFT, padx=8)

        r_vu = tk.Frame(now_box, bg="#161822")
        r_vu.pack(fill=tk.X, pady=(6, 0))
        tk.Label(
            r_vu,
            text="SES ŞİDDETİ:",
            bg="#161822",
            fg="#10b981",
            font=("Segoe UI", 8, "bold"),
        ).pack(side=tk.LEFT)
        self.vu_canvas = tk.Canvas(
            r_vu, width=480, height=14, bg="#222534", highlightthickness=0
        )
        self.vu_canvas.pack(side=tk.LEFT, padx=8)
        self.vu_pct_lbl = tk.Label(
            r_vu,
            text="%0",
            bg="#161822",
            fg="#10b981",
            font=("Consolas", 9, "bold"),
            width=5,
        )
        self.vu_pct_lbl.pack(side=tk.LEFT)

        pots_frame = tk.Frame(self.root, bg="#11131a", pady=6, padx=12)
        pots_frame.pack(fill=tk.X)
        colors_p = ["#38bdf8", "#a855f7", "#f43f5e"]
        names_p = ["POT 1 (PA0)", "POT 2 (PA1)", "POT 3 (PA2)"]
        self.pots = []
        for i in range(3):
            p_cfg = self.cfg["pots"][i]
            w = PotWidget(
                pots_frame,
                names_p[i],
                p_cfg["task"],
                p_cfg.get("lcd", "POT"),
                p_cfg["cc"],
                self.send_cc,
                self.save_config,
                colors_p[i],
            )
            w.pack(side=tk.LEFT, expand=True, fill=tk.BOTH, padx=5)
            self.pots.append(w)

        btns_frame = tk.Frame(self.root, bg="#11131a", pady=4, padx=12)
        btns_frame.pack(fill=tk.X)
        colors_b = ["#10b981", "#f59e0b"]
        names_b = ["BUTON 1 (PA3)", "BUTON 2 (PA4)"]
        self.btns = []
        for i in range(2):
            b_cfg = self.cfg["btns"][i]
            w = BtnWidget(
                btns_frame,
                names_b[i],
                b_cfg["task"],
                b_cfg["cc"],
                self.send_cc,
                self.save_config,
                colors_b[i],
            )
            w.pack(side=tk.LEFT, expand=True, fill=tk.BOTH, padx=5)
            self.btns.append(w)

        sleep_box = tk.LabelFrame(
            self.root,
            text=" LCD Uyku Modu & Uyku Ekranı Yazı Sistemi ",
            bg="#161822",
            fg="#38bdf8",
            font=("Segoe UI", 9, "bold"),
            padx=12,
            pady=6,
        )
        sleep_box.pack(fill=tk.X, padx=17, pady=(6, 4))

        s_row1 = tk.Frame(sleep_box, bg="#161822")
        s_row1.pack(fill=tk.X, pady=2)
        tk.Label(
            s_row1,
            text="Uyku Süresi:",
            bg="#161822",
            fg="#cbd5e1",
            font=("Segoe UI", 8, "bold"),
        ).pack(side=tk.LEFT)
        self.sleep_var = tk.StringVar(value=self.cfg.get("sleep_label", "30 Saniye"))
        sleep_combo = ttk.Combobox(
            s_row1,
            textvariable=self.sleep_var,
            values=list(SLEEP_OPTIONS.keys()),
            width=11,
            state="readonly",
        )
        sleep_combo.pack(side=tk.LEFT, padx=5)
        self.slp_bl_var = tk.BooleanVar(value=self.cfg.get("sleep_backlight", True))
        tk.Checkbutton(
            s_row1,
            text="Uykuda Ekran Işığı Açık Kalsın",
            variable=self.slp_bl_var,
            bg="#161822",
            fg="#e2e8f0",
            selectcolor="#11131a",
            activebackground="#161822",
            font=("Segoe UI", 8),
        ).pack(side=tk.LEFT, padx=8)
        tk.Button(
            s_row1,
            text="💤 Şimdi Uyut",
            command=lambda: self.send_serial_cmd("#SLEEPCMD"),
            bg="#475569",
            fg="white",
            font=("Segoe UI", 8, "bold"),
            bd=0,
            padx=8,
            pady=2,
            cursor="hand2",
        ).pack(side=tk.RIGHT, padx=(4, 0))
        tk.Button(
            s_row1,
            text="☀️ Uyandır",
            command=lambda: self.send_serial_cmd("#WAKECMD"),
            bg="#f59e0b",
            fg="#11131a",
            font=("Segoe UI", 8, "bold"),
            bd=0,
            padx=8,
            pady=2,
            cursor="hand2",
        ).pack(side=tk.RIGHT)

        s_row2 = tk.Frame(sleep_box, bg="#161822")
        s_row2.pack(fill=tk.X, pady=(4, 2))
        tk.Label(
            s_row2,
            text="Uyku Yazısı (1 & 2):",
            bg="#161822",
            fg="#cbd5e1",
            font=("Segoe UI", 8),
        ).pack(side=tk.LEFT)
        self.slp1_var = tk.StringVar(
            value=self.cfg.get("sleep_line1", "   UYKU MODU (zzZ)  ")
        )
        tk.Entry(
            s_row2,
            textvariable=self.slp1_var,
            width=20,
            bg="#222534",
            fg="#38bdf8",
            insertbackground="white",
            bd=0,
            font=("Consolas", 9),
        ).pack(side=tk.LEFT, padx=(6, 4), ipady=2)
        self.slp2_var = tk.StringVar(
            value=self.cfg.get("sleep_line2", "  Dokununca uyanir  ")
        )
        tk.Entry(
            s_row2,
            textvariable=self.slp2_var,
            width=20,
            bg="#222534",
            fg="#a855f7",
            insertbackground="white",
            bd=0,
            font=("Consolas", 9),
        ).pack(side=tk.LEFT, padx=4, ipady=2)
        tk.Button(
            s_row2,
            text="Kaydet & Gönder",
            command=self.sync_settings_to_stm32,
            bg="#10b981",
            fg="white",
            font=("Segoe UI", 8, "bold"),
            bd=0,
            padx=10,
            pady=2,
            cursor="hand2",
        ).pack(side=tk.RIGHT)

        port_ok = bool(self.midi_port)
        init_msg = (
            f"Hazır | Sanal MIDI Portu Açık: {VIRTUAL_PORT_NAME}"
            if port_ok
            else f"HATA | '{VIRTUAL_PORT_NAME}' MIDI portu açılamadı!"
        )
        self.log_lbl = tk.Label(
            self.root,
            text=init_msg,
            bg="#0d0f14",
            fg="#10b981" if port_ok else "#ef4444",
            font=("Consolas", 8),
            pady=5,
        )
        self.log_lbl.pack(fill=tk.X, side=tk.BOTTOM)

    def update_vu_ui(self, level):
        self.vu_canvas.delete("all")
        w = int((level / 100.0) * 480)
        color = "#10b981" if level < 70 else ("#f59e0b" if level < 90 else "#ef4444")
        if w > 0:
            self.vu_canvas.create_rectangle(0, 0, w, 14, fill=color, outline="")
        self.vu_pct_lbl.config(text=f"%{level}", fg=color)

    def refresh_ports(self):
        ports = [p.device for p in serial.tools.list_ports.comports()]
        self.port_combo["values"] = ports
        if self.port_var.get() in ports:
            pass
        elif "COM19" in ports:
            self.port_var.set("COM19")
        elif ports:
            self.port_var.set(ports[0])

    def toggle_connection(self):
        if not self.running:
            port_name = self.port_var.get()
            if not port_name:
                return
            try:
                self.ser = serial.Serial(port_name, 115200, timeout=0.05)
                self.ser.reset_input_buffer()
                self.running = True
                self.connect_btn.config(text="DURDUR", bg="#ef4444")
                self.status_lbl.config(text=f"● {port_name} Aktif", fg="#10b981")
                threading.Thread(target=self.read_loop, daemon=True).start()
                threading.Thread(target=self.track_loop, daemon=True).start()
                self.root.after(400, self.sync_settings_to_stm32)
            except Exception:
                self.status_lbl.config(text="● Port Hatası!", fg="#ef4444")
        else:
            self.running = False
            with self.serial_lock:
                if self.ser and self.ser.is_open:
                    self.ser.close()
            self.connect_btn.config(text="BAĞLAN & AKTAR", bg="#10b981")
            self.status_lbl.config(text="● Durduruldu", fg="#94a3b8")

    def midi_feedback_loop(self):
        buf = (ctypes.c_ubyte * 1024)()
        length = wintypes.DWORD(1024)
        last_sent_vu = -1
        while self.app_alive and self.midi_port:
            length.value = 1024
            try:
                got = vmidi.virtualMIDIGetData(
                    self.midi_port, buf, ctypes.byref(length)
                )
            except Exception:
                break
            if got:
                n = length.value
                for i in range(0, n - 2, 3):
                    if buf[i] == 0xB0 and buf[i + 1] == 99:
                        midi_vu = buf[i + 2]
                        vu = min(100, int(round((midi_vu / 127.0) * 100)))
                        if abs(vu - last_sent_vu) >= 2 or (vu == 0 and last_sent_vu != 0):
                            last_sent_vu = vu
                            if self.running:
                                self.send_serial_cmd(f"#VU:{vu}")
                            self.root.after(0, self.update_vu_ui, vu)
            else:
                time.sleep(0.01)

    def track_loop(self):
        last_sent_track = None
        while self.running and self.app_alive:
            track = get_mixxx_track_title()
            if track != last_sent_track:
                last_sent_track = track
                self.send_serial_cmd(f"#TRACK:{track}")
                disp = track if track else "Müzik bekleniyor..."
                self.root.after(0, self.track_lbl.config, {"text": disp})
            time.sleep(0.45)

    def read_loop(self):
        while self.running and self.app_alive:
            try:
                waiting = 0
                with self.serial_lock:
                    if self.ser and self.ser.is_open:
                        waiting = self.ser.in_waiting
                if waiting >= 3:
                    with self.serial_lock:
                        b1 = self.ser.read(1)
                        if b1 and b1[0] == 0xB0:
                            rest = self.ser.read(2)
                        else:
                            rest = b""
                    if len(rest) == 2:
                        in_cc, val = rest[0], rest[1]
                        if in_cc in (10, 11, 12):
                            idx = in_cc - 10
                            pot = self.pots[idx]
                            self.root.after(0, pot.set_value, val)
                            if pot.active_var.get():
                                self.send_cc(pot.get_cc(), val, f"POT {idx + 1}")
                        elif in_cc in (60, 61):
                            idx = in_cc - 60
                            btn = self.btns[idx]
                            self.root.after(0, btn.set_state, val > 0)
                            if btn.active_var.get():
                                self.send_cc(btn.get_cc(), val, f"BTN {idx + 1}")
                else:
                    time.sleep(0.001)
            except Exception:
                break

    def on_close(self):
        self.save_config()
        self.app_alive = False
        self.running = False
        port_handle = self.midi_port
        self.midi_port = None
        with self.serial_lock:
            if self.ser and self.ser.is_open:
                self.ser.close()
        if port_handle:
            vmidi.virtualMIDIClosePort(port_handle)
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = STM32DJApp(root)
    root.mainloop()