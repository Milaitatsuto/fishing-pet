import ctypes
import json
import os
import random
import subprocess
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog

APP_DIR = Path(__file__).resolve().parent
ASSETS_DIR = APP_DIR / "assets"
SAVE_PATH = APP_DIR / "save_fishing.json"
TRANSPARENT_KEY = "#010203"
AUDIO_EXTS = {".mp3", ".wav", ".wma", ".m4a", ".aac", ".mid", ".midi"}

BUBBLE_LINES = [
    "痛饮一杯苦酒",
    "咸鱼翻身！",
    "翻面继续躺",
    "摸鱼中，勿扰",
    "今天也在努力摸鱼",
    "生活不易，小鱼叹气",
]

DISLIKE_LINES = [
    "什么品味啊！难听死了！💢",
    "就这歌单？退钱！(摔盐!)",
    "听不下去了！给我换新歌！",
]

TILE_COLORS = {
    0: ("#27272a", "#71717a"),
    2: ("#3f3f46", "#f4f4f5"),
    4: ("#52525b", "#fafafa"),
    8: ("#d97706", "#ffffff"),
    16: ("#ea580c", "#ffffff"),
    32: ("#e11d48", "#ffffff"),
    64: ("#be123c", "#ffffff"),
    128: ("#ca8a04", "#ffffff"),
    256: ("#eab308", "#18181b"),
    512: ("#10b981", "#ffffff"),
    1024: ("#0284c7", "#ffffff"),
    2048: ("#7c3aed", "#ffffff"),
}


class MciPlayer:
    """Lightweight Windows MCI audio player using winmm.dll (zero dependencies)."""

    def __init__(self) -> None:
        self.alias = "fishing_bgm"
        self.current_path: str | None = None
        self._mci = ctypes.windll.winmm.mciSendStringW

    def _send(self, cmd: str) -> tuple[int, str]:
        buf = ctypes.create_unicode_buffer(256)
        err = self._mci(cmd, buf, 255, 0)
        return err, buf.value

    def play(self, file_path: str) -> bool:
        self.stop()
        p = str(Path(file_path).resolve())
        err, _ = self._send(f'open "{p}" alias {self.alias}')
        if err != 0:
            return False
        err2, _ = self._send(f"play {self.alias}")
        if err2 != 0:
            self.stop()
            return False
        self.current_path = p
        return True

    def stop(self) -> None:
        self._send(f"stop {self.alias}")
        self._send(f"close {self.alias}")
        self.current_path = None

    def is_playing(self) -> bool:
        if not self.current_path:
            return False
        err, status = self._send(f"status {self.alias} mode")
        if err != 0:
            return False
        return status.strip().lower() == "playing"


class FishingPetApp:
    """Floating salted-fish desktop pet with flip, music mood, salt-throw, sprint, and mini-games."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.player = MciPlayer()
        self.topmost = True
        self.facing_right = True
        self.flipping = False
        self.mode = "fish"  # "fish" | "game"
        self.fish_state = "idle"  # "idle" | "no_song" | "singing" | "salt_angry" | "sprint"
        self.last_right_click = 0.0
        self.last_esc_press = 0.0
        self._drag_start = (0, 0)
        self._drag_moved = False
        self.menu_win: tk.Toplevel | None = None
        self.game_win: tk.Toplevel | None = None
        self.playlist_win: tk.Toplevel | None = None
        self.bubble_after_id: str | None = None
        self.state_timer_id: str | None = None
        self.anim_step = 0
        self.sprint_vx = 9
        self.sprint_vy = 6

        self.merit_count = 0
        self.best_2048 = 0
        self.best_snake = 0
        self.sing_mode_enabled = True
        self.next_sing_ts = 0.0
        self.playlist: list[str] = []
        self.saved_pos: tuple[int, int] | None = None

        self._load_state()
        if self.next_sing_ts <= 0:
            self._reset_next_sing_ts()
        self._load_frames()
        self._setup_fish_window()
        self._show_startup_greeting()
        self._schedule_auto_flip()
        self._poll_sing_schedule()
        self._pose_tick()

    # --- Persistence ---
    def _load_state(self) -> None:
        if not SAVE_PATH.exists():
            return
        try:
            data = json.loads(SAVE_PATH.read_text(encoding="utf-8"))
            self.best_2048 = int(data.get("best_2048", 0))
            self.best_snake = int(data.get("best_snake", 0))
            self.merit_count = int(data.get("merit", 0))
            self.sing_mode_enabled = bool(data.get("sing_mode_enabled", True))
            self.next_sing_ts = float(data.get("next_sing_ts", 0.0))
            raw_list = data.get("playlist", [])
            if isinstance(raw_list, list):
                self.playlist = [p for p in raw_list if isinstance(p, str) and Path(p).exists()]
            pos = data.get("pos")
            if isinstance(pos, list) and len(pos) == 2:
                self.saved_pos = (int(pos[0]), int(pos[1]))
        except Exception:
            pass

    def _save_state(self) -> None:
        try:
            payload = {
                "best_2048": self.best_2048,
                "best_snake": self.best_snake,
                "merit": self.merit_count,
                "sing_mode_enabled": self.sing_mode_enabled,
                "next_sing_ts": self.next_sing_ts,
                "playlist": self.playlist,
                "pos": [self.root.winfo_x(), self.root.winfo_y()],
            }
            SAVE_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    # --- Assets & Fish Window ---
    def _load_frames(self) -> None:
        self.idle_frames = [tk.PhotoImage(file=str(ASSETS_DIR / f"fish_{i}.png")) for i in range(8)]
        self.stand_frames = [tk.PhotoImage(file=str(ASSETS_DIR / f"fish_stand_{i}.png")) for i in range(2)]
        self.salt_frames = [tk.PhotoImage(file=str(ASSETS_DIR / f"fish_salt_{i}.png")) for i in range(2)]
        self.sprint_r_frames = [tk.PhotoImage(file=str(ASSETS_DIR / f"fish_sprint_r{i}.png")) for i in range(2)]
        self.sprint_l_frames = [tk.PhotoImage(file=str(ASSETS_DIR / f"fish_sprint_l{i}.png")) for i in range(2)]

    def _setup_fish_window(self) -> None:
        self.root.title("摸鱼小组件")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", self.topmost)
        self.root.attributes("-transparentcolor", TRANSPARENT_KEY)
        self.root.configure(bg=TRANSPARENT_KEY)

        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = max(20, sw - 180)
        y = max(20, sh - 200)
        if self.saved_pos:
            sx, sy = self.saved_pos
            if 0 <= sx <= sw - 80 and 0 <= sy <= sh - 80:
                x, y = sx, sy
        self.root.geometry(f"+{x}+{y}")

        self.fish_container = tk.Frame(self.root, bg=TRANSPARENT_KEY)
        self.fish_container.pack()

        self.bubble_slot = tk.Frame(self.fish_container, bg=TRANSPARENT_KEY, height=28)
        self.bubble_slot.pack(fill="x")
        self.bubble_slot.pack_propagate(False)

        self.bubble_lbl = tk.Label(
            self.fish_container,
            text="",
            bg="#18181b",
            fg="#f4f4f5",
            font=("Microsoft YaHei UI", 8),
            padx=8,
            pady=3,
            cursor="hand2",
        )
        self.bubble_lbl.bind("<Button-1>", lambda _e: self._on_bubble_click())

        self.fish_lbl = tk.Label(
            self.fish_container,
            image=self.idle_frames[0],
            bg=TRANSPARENT_KEY,
            cursor="hand2",
            bd=0,
        )
        self.fish_lbl.pack()

        self.fish_lbl.bind("<ButtonPress-1>", self._on_left_down)
        self.fish_lbl.bind("<B1-Motion>", self._on_left_drag)
        self.fish_lbl.bind("<ButtonRelease-1>", self._on_left_up)
        self.fish_lbl.bind("<Double-Button-1>", self._on_left_double)
        self.fish_lbl.bind("<Button-3>", self._on_right_click)

    # --- Fish Interactions ---
    def _show_startup_greeting(self) -> None:
        greeting = random.choices(
            ["又上班呢？我先躺了", "嗨👋", " "],
            weights=[47.5, 47.5, 5],
            k=1,
        )[0]
        if greeting.strip():
            self.root.after(400, lambda: self.show_bubble(greeting, duration_ms=3500))

    def _on_bubble_click(self) -> None:
        if self.fish_state in ("no_song", "salt_angry", "sprint"):
            self._open_playlist_window()

    def _on_left_down(self, event: tk.Event) -> None:
        self._close_menu()
        self._drag_start = (event.x_root - self.root.winfo_x(), event.y_root - self.root.winfo_y())
        self._drag_moved = False

    def _on_left_drag(self, event: tk.Event) -> None:
        if self.fish_state == "sprint":
            return
        self._drag_moved = True
        x = event.x_root - self._drag_start[0]
        y = event.y_root - self._drag_start[1]
        self.root.geometry(f"+{x}+{y}")

    def _on_left_up(self, _event: tk.Event) -> None:
        if self._drag_moved and self.fish_state != "sprint":
            self._save_state()

    def _on_left_double(self, _event: tk.Event) -> None:
        if self.fish_state in ("salt_angry", "sprint", "no_song"):
            self._open_playlist_window()
        elif self.fish_state == "idle":
            self.trigger_flip(show_quote=True)

    def _on_right_click(self, event: tk.Event) -> None:
        now = time.monotonic()
        # Allow quick single right-click when sprinting so it's easy to catch!
        if self.fish_state == "sprint" or (now - self.last_right_click <= 0.5):
            self.last_right_click = 0.0
            self._open_game_menu(event.x_root, event.y_root)
        else:
            self.last_right_click = now

    def show_bubble(self, text: str, duration_ms: int = 2400) -> None:
        if self.bubble_after_id:
            try:
                self.root.after_cancel(self.bubble_after_id)
            except Exception:
                pass
            self.bubble_after_id = None
        self.bubble_lbl.configure(text=text)
        self.bubble_lbl.pack(in_=self.bubble_slot, pady=(0, 2))
        if duration_ms > 0:
            self.bubble_after_id = self.root.after(duration_ms, self._hide_bubble)

    def _hide_bubble(self) -> None:
        self.bubble_lbl.pack_forget()
        self.bubble_after_id = None

    def trigger_flip(self, show_quote: bool = False) -> None:
        if self.flipping or self.mode != "fish" or self.fish_state != "idle":
            return
        self.flipping = True
        seq = list(range(8)) if self.facing_right else list(range(7, -1, -1))
        self.facing_right = not self.facing_right

        def step(idx: int) -> None:
            if idx >= len(seq) or self.mode != "fish" or self.fish_state != "idle":
                self.flipping = False
                if show_quote and self.mode == "fish" and self.fish_state == "idle":
                    self.show_bubble(random.choice(BUBBLE_LINES))
                return
            self.fish_lbl.configure(image=self.idle_frames[seq[idx]])
            self.root.after(36, lambda: step(idx + 1))

        step(0)

    def _schedule_auto_flip(self) -> None:
        if self.mode == "fish" and self.fish_state == "idle" and not self.flipping:
            self.trigger_flip(show_quote=random.random() < 0.35)
        delay = random.randint(9000, 16000)
        self.root.after(delay, self._schedule_auto_flip)

    # --- Singing, Salt-Throw & Sprint State Machine ---
    def _cancel_state_timer(self) -> None:
        if self.state_timer_id:
            try:
                self.root.after_cancel(self.state_timer_id)
            except Exception:
                pass
            self.state_timer_id = None

    def _reset_next_sing_ts(self) -> None:
        # Random interval between 2 and 3 days (172,800s - 259,200s)
        self.next_sing_ts = time.time() + random.uniform(2 * 86400, 3 * 86400)
        self._save_state()

    def _poll_sing_schedule(self) -> None:
        if (
            self.sing_mode_enabled
            and self.mode == "fish"
            and self.fish_state == "idle"
            and time.time() >= self.next_sing_ts
        ):
            self._reset_next_sing_ts()
            self.start_singing()
        self.root.after(60000, self._poll_sing_schedule)

    def start_singing(self, specific_song: str | None = None) -> None:
        if self.mode != "fish":
            return
        self._cancel_state_timer()
        self.flipping = False

        if not self.playlist and not specific_song:
            self.fish_state = "no_song"
            self.show_bubble("想高歌一曲但没歌！点我喂歌~", duration_ms=0)
            self.state_timer_id = self.root.after(18000, self._escalate_to_sprint)
            return

        song = specific_song or random.choice(self.playlist)
        if not Path(song).exists() or not self.player.play(song):
            self.fish_state = "salt_angry"
            self.show_bubble("这歌播不了！气得摔盐！点我喂新歌", duration_ms=0)
            self.state_timer_id = self.root.after(16000, self._escalate_to_sprint)
            return

        self.fish_state = "singing"
        song_name = Path(song).stem
        if len(song_name) > 14:
            song_name = song_name[:14] + "…"
        self.show_bubble(f"🎤 高歌中：{song_name}", duration_ms=0)

        # Small probability (20%) to dislike your music taste unless just fed
        if specific_song is None and random.random() < 0.20:
            dislike_delay = random.randint(3500, 6500)
            self.state_timer_id = self.root.after(dislike_delay, self._trigger_salt_angry)
        else:
            self._watch_song_finish()

    def _watch_song_finish(self) -> None:
        if self.fish_state != "singing":
            return
        if not self.player.is_playing():
            self._sit_back_down("唱爽了，躺回沙发~")
            return
        self.state_timer_id = self.root.after(1000, self._watch_song_finish)

    def _trigger_salt_angry(self) -> None:
        if self.fish_state != "singing":
            return
        self.player.stop()
        self.fish_state = "salt_angry"
        self.show_bubble(random.choice(DISLIKE_LINES) + " 点我喂新歌", duration_ms=0)
        # If not fed a new song in 15-22s, go full sprint!
        self.state_timer_id = self.root.after(random.randint(15000, 22000), self._escalate_to_sprint)

    def _escalate_to_sprint(self) -> None:
        if self.fish_state not in ("no_song", "salt_angry"):
            return
        self.player.stop()
        self.fish_state = "sprint"
        self.sprint_vx = random.choice([-11, -9, 9, 11])
        self.sprint_vy = random.choice([-7, -5, 5, 7])
        self.show_bubble("不喂新歌是吧？疾跑咸鱼出动！💨", duration_ms=0)

    def _sit_back_down(self, msg: str = "勉强坐下了~") -> None:
        self._cancel_state_timer()
        self.fish_state = "idle"
        self.fish_lbl.configure(image=self.idle_frames[0 if self.facing_right else 7])
        self.show_bubble(msg, duration_ms=2600)
        self._save_state()

    def _pose_tick(self) -> None:
        self.anim_step = (self.anim_step + 1) % 2
        if self.mode == "fish":
            if self.fish_state in ("singing", "no_song"):
                self.fish_lbl.configure(image=self.stand_frames[self.anim_step])
                delay = 240
            elif self.fish_state == "salt_angry":
                self.fish_lbl.configure(image=self.salt_frames[self.anim_step])
                delay = 180
            elif self.fish_state == "sprint":
                frames = self.sprint_r_frames if self.sprint_vx >= 0 else self.sprint_l_frames
                self.fish_lbl.configure(image=frames[self.anim_step])
                self._step_sprint_move()
                delay = 45
            else:
                delay = 250
        else:
            delay = 250
        self.root.after(delay, self._pose_tick)

    def _step_sprint_move(self) -> None:
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = self.root.winfo_x() + self.sprint_vx
        y = self.root.winfo_y() + self.sprint_vy
        if x <= 0:
            x = 0
            self.sprint_vx = abs(self.sprint_vx)
        elif x >= sw - 140:
            x = sw - 140
            self.sprint_vx = -abs(self.sprint_vx)
        if y <= 0:
            y = 0
            self.sprint_vy = abs(self.sprint_vy)
        elif y >= sh - 160:
            y = sh - 160
            self.sprint_vy = -abs(self.sprint_vy)
        if random.random() < 0.03:
            self.sprint_vy = random.choice([-8, -5, 5, 8])
        self.root.geometry(f"+{x}+{y}")

    # --- Playlist / Feed Song Window ---
    def _feed_new_songs(self, files: list[str]) -> None:
        added_first: str | None = None
        for f in files:
            p = str(Path(f).resolve())
            if Path(p).suffix.lower() in AUDIO_EXTS and p not in self.playlist:
                self.playlist.append(p)
                if added_first is None:
                    added_first = p
        self._save_state()

        if added_first and self.fish_state in ("no_song", "salt_angry", "sprint"):
            self._cancel_state_timer()
            self.fish_state = "idle"
            self.fish_lbl.configure(image=self.idle_frames[0 if self.facing_right else 7])
            self.player.play(added_first)
            self.show_bubble(f"这首《{Path(added_first).stem[:10]}》还行，坐下了~", duration_ms=3200)
            self._save_state()

    def _open_playlist_window(self) -> None:
        self._close_menu()
        if self.playlist_win is not None and self.playlist_win.winfo_exists():
            self.playlist_win.lift()
            self.playlist_win.focus_force()
            return

        win = tk.Toplevel(self.root)
        win.title("咸鱼歌单 · 喂歌")
        win.attributes("-topmost", True)
        win.configure(bg="#18181b")
        win.resizable(False, False)
        self.playlist_win = win

        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        win.geometry(f"320x360+{(sw - 320) // 2}+{(sh - 360) // 2}")

        top = tk.Frame(win, bg="#18181b", padx=12, pady=10)
        top.pack(fill="x")
        tk.Label(top, text="🎵 咸鱼歌单", bg="#18181b", fg="#f4f4f5", font=("Microsoft YaHei UI", 11, "bold")).pack(side="left")

        btn_row = tk.Frame(win, bg="#18181b", padx=12)
        btn_row.pack(fill="x")

        def add_files() -> None:
            paths = filedialog.askopenfilenames(
                parent=win,
                title="选择要喂给咸鱼的歌",
                filetypes=[("音频文件", "*.mp3 *.wav *.wma *.m4a *.aac *.mid *.midi"), ("所有文件", "*.*")],
            )
            if paths:
                self._feed_new_songs(list(paths))
                refresh_list()

        def add_folder() -> None:
            folder = filedialog.askdirectory(parent=win, title="选择歌单文件夹")
            if folder:
                found = [str(p) for p in Path(folder).iterdir() if p.is_file() and p.suffix.lower() in AUDIO_EXTS]
                if found:
                    self._feed_new_songs(found)
                    refresh_list()

        tk.Button(btn_row, text="➕ 喂新歌", command=add_files, bg="#7c3aed", fg="#ffffff", bd=0, font=("Microsoft YaHei UI", 9, "bold"), padx=10, pady=5, cursor="hand2").pack(side="left")
        tk.Button(btn_row, text="📁 导入文件夹", command=add_folder, bg="#27272a", fg="#f4f4f5", bd=0, font=("Microsoft YaHei UI", 9), padx=10, pady=5, cursor="hand2").pack(side="left", padx=(6, 0))
        tk.Button(btn_row, text="⏹ 停播", command=lambda: (self.player.stop(), self._sit_back_down("不唱了，躺着")), bg="#27272a", fg="#d4d4d8", bd=0, font=("Microsoft YaHei UI", 9), padx=8, pady=5, cursor="hand2").pack(side="right")

        list_frame = tk.Frame(win, bg="#18181b", padx=12, pady=10)
        list_frame.pack(fill="both", expand=True)

        listbox = tk.Listbox(
            list_frame,
            bg="#27272a",
            fg="#f4f4f5",
            selectbackground="#7c3aed",
            bd=0,
            highlightthickness=0,
            font=("Microsoft YaHei UI", 9),
        )
        listbox.pack(fill="both", expand=True)

        def refresh_list() -> None:
            listbox.delete(0, tk.END)
            if not self.playlist:
                listbox.insert(tk.END, "（歌单还是空的，快点上面喂新歌吧）")
            else:
                for p in self.playlist:
                    listbox.insert(tk.END, f"♪ {Path(p).name}")

        def play_selected(_e: tk.Event | None = None) -> None:
            sel = listbox.curselection()
            if not sel or not self.playlist:
                return
            idx = sel[0]
            if 0 <= idx < len(self.playlist):
                self.start_singing(specific_song=self.playlist[idx])

        def remove_selected() -> None:
            sel = listbox.curselection()
            if not sel or not self.playlist:
                return
            idx = sel[0]
            if 0 <= idx < len(self.playlist):
                self.playlist.pop(idx)
                self._save_state()
                refresh_list()

        listbox.bind("<Double-Button-1>", play_selected)

        bottom = tk.Frame(win, bg="#18181b", padx=12, pady=(0, 10))
        bottom.pack(fill="x")
        tk.Button(bottom, text="▶ 播放选中", command=play_selected, bg="#27272a", fg="#f4f4f5", bd=0, font=("Microsoft YaHei UI", 8), padx=8, pady=4, cursor="hand2").pack(side="left")
        tk.Button(bottom, text="🗑 移除选中", command=remove_selected, bg="#27272a", fg="#fca5a5", bd=0, font=("Microsoft YaHei UI", 8), padx=8, pady=4, cursor="hand2").pack(side="left", padx=(6, 0))
        tk.Label(bottom, text="双击歌曲播放", bg="#18181b", fg="#71717a", font=("Microsoft YaHei UI", 8)).pack(side="right")

        refresh_list()

    # --- Game Selection Menu ---
    def _close_menu(self) -> None:
        if self.menu_win is not None:
            try:
                self.menu_win.destroy()
            except Exception:
                pass
            self.menu_win = None

    def _open_game_menu(self, rx: int, ry: int) -> None:
        self._close_menu()
        menu = tk.Toplevel(self.root)
        menu.overrideredirect(True)
        menu.attributes("-topmost", True)
        menu.configure(bg="#27272a")
        self.menu_win = menu

        frame = tk.Frame(menu, bg="#18181b", highlightbackground="#3f3f46", highlightthickness=1, padx=6, pady=6)
        frame.pack()

        tk.Label(
            frame,
            text="选择摸鱼项目",
            bg="#18181b",
            fg="#a1a1aa",
            font=("Microsoft YaHei UI", 8, "bold"),
            padx=6,
            pady=3,
        ).pack(anchor="w")

        items = [
            ("🎮 2048 方块", lambda: self._launch_game("2048")),
            ("🐍 贪吃蛇", lambda: self._launch_game("snake")),
            ("🪵 电子木鱼", lambda: self._launch_game("muyu")),
            ("🎵 咸鱼歌单 / 喂歌", lambda: (self._close_menu(), self._open_playlist_window())),
        ]
        for label, cmd in items:
            btn = tk.Button(
                frame,
                text=label,
                command=cmd,
                bg="#18181b",
                fg="#f4f4f5",
                activebackground="#7c3aed",
                activeforeground="#ffffff",
                bd=0,
                anchor="w",
                font=("Microsoft YaHei UI", 9),
                padx=10,
                pady=5,
                width=16,
                cursor="hand2",
            )
            btn.pack(fill="x", pady=1)

        tk.Frame(frame, bg="#27272a", height=1).pack(fill="x", pady=4)

        pin_text = f"📌 置顶：{'开' if self.topmost else '关'}"
        sing_text = f"🎶 随机唱歌：{'开' if self.sing_mode_enabled else '关'}"
        auto_text = f"🚀 开机自启：{'开' if self._is_autostart_enabled() else '关'}"
        for label, cmd in [
            ("🎤 高歌一曲", lambda: (self._close_menu(), self.start_singing())),
            ("🐟 咸鱼翻身", lambda: (self._close_menu(), self.trigger_flip(show_quote=True))),
            (sing_text, self._toggle_sing_mode),
            (auto_text, self._toggle_autostart),
            (pin_text, self._toggle_topmost),
            ("❌ 退出小组件", self._quit),
        ]:
            btn = tk.Button(
                frame,
                text=label,
                command=cmd,
                bg="#18181b",
                fg="#d4d4d8",
                activebackground="#27272a",
                activeforeground="#ffffff",
                bd=0,
                anchor="w",
                font=("Microsoft YaHei UI", 8),
                padx=10,
                pady=4,
                width=16,
                cursor="hand2",
            )
            btn.pack(fill="x", pady=1)

        menu.update_idletasks()
        mw, mh = menu.winfo_reqwidth(), menu.winfo_reqheight()
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        mx = min(max(10, rx - mw // 2), sw - mw - 10)
        my = min(max(10, ry - mh - 8), sh - mh - 10)
        menu.geometry(f"+{mx}+{my}")
        menu.bind("<FocusOut>", lambda _e: self._close_menu())
        menu.bind("<Escape>", lambda _e: self._close_menu())
        menu.focus_force()

    def _toggle_sing_mode(self) -> None:
        self._close_menu()
        self.sing_mode_enabled = not self.sing_mode_enabled
        if self.sing_mode_enabled:
            self._reset_next_sing_ts()
            self.show_bubble("已开启随机唱歌（每2-3天）", duration_ms=2400)
        else:
            self.player.stop()
            if self.fish_state != "idle":
                self._sit_back_down("已关闭随机唱歌，安心躺平")
            else:
                self._save_state()
                self.show_bubble("已关闭随机唱歌模式", duration_ms=2200)

    def _startup_shortcut_path(self) -> Path:
        appdata = os.environ.get("APPDATA", "")
        return Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / "2048桌边组件.lnk"

    def _is_autostart_enabled(self) -> bool:
        try:
            return self._startup_shortcut_path().exists()
        except Exception:
            return False

    def _toggle_autostart(self) -> None:
        self._close_menu()
        lnk = self._startup_shortcut_path()
        if lnk.exists():
            try:
                lnk.unlink()
                self.show_bubble("已关闭开机自启", duration_ms=2200)
            except Exception:
                self.show_bubble("关闭开机自启失败", duration_ms=2200)
        else:
            try:
                ps_script = APP_DIR / "setup_autostart.ps1"
                subprocess.run(
                    ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps_script)],
                    check=True,
                    creationflags=0x08000000,
                )
                self.show_bubble("已开启开机自启", duration_ms=2200)
            except Exception:
                self.show_bubble("开启开机自启失败", duration_ms=2200)

    def _toggle_topmost(self) -> None:
        self.topmost = not self.topmost
        self.root.attributes("-topmost", self.topmost)
        self._close_menu()

    def _quit(self) -> None:
        self.player.stop()
        self._save_state()
        self.root.destroy()

    # --- Mini-Game Window Host ---
    def _launch_game(self, game_name: str) -> None:
        self._close_menu()
        self.mode = "game"
        self.last_esc_press = 0.0
        fx, fy = self.root.winfo_x(), self.root.winfo_y()
        self.root.withdraw()

        if self.game_win is not None:
            try:
                self.game_win.destroy()
            except Exception:
                pass

        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        win.attributes("-topmost", self.topmost)
        win.configure(bg="#18181b")
        self.game_win = win

        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        gx = min(max(16, fx - 120), sw - 310)
        gy = min(max(16, fy - 240), sh - 420)
        win.geometry(f"+{gx}+{gy}")

        outer = tk.Frame(win, bg="#18181b", highlightbackground="#3f3f46", highlightthickness=1)
        outer.pack(fill="both", expand=True)

        bar = tk.Frame(outer, bg="#18181b", padx=10, pady=6)
        bar.pack(fill="x")
        drag_offset = [0, 0]

        def start_drag(e: tk.Event) -> None:
            drag_offset[0] = e.x_root - win.winfo_x()
            drag_offset[1] = e.y_root - win.winfo_y()

        def on_drag(e: tk.Event) -> None:
            win.geometry(f"+{e.x_root - drag_offset[0]}+{e.y_root - drag_offset[1]}")

        titles = {"2048": "2048 摸鱼版", "snake": "贪吃蛇 摸鱼版", "muyu": "电子木鱼"}
        title_lbl = tk.Label(
            bar, text=titles.get(game_name, "摸鱼游戏"), bg="#18181b", fg="#f4f4f5",
            font=("Microsoft YaHei UI", 10, "bold"), cursor="fleur"
        )
        title_lbl.pack(side="left")
        for w in (bar, title_lbl):
            w.bind("<ButtonPress-1>", start_drag)
            w.bind("<B1-Motion>", on_drag)

        back_btn = tk.Button(
            bar,
            text="变回咸鱼",
            command=self._return_to_fish,
            bg="#27272a",
            fg="#d4d4d8",
            activebackground="#3f3f46",
            activeforeground="#ffffff",
            bd=0,
            font=("Microsoft YaHei UI", 8),
            padx=8,
            pady=2,
            cursor="hand2",
        )
        back_btn.pack(side="right")

        content = tk.Frame(outer, bg="#18181b", padx=10, pady=4)
        content.pack(fill="both", expand=True)

        if game_name == "2048":
            Game2048Panel(content, win, self)
        elif game_name == "snake":
            SnakePanel(content, win, self)
        else:
            MuyuPanel(content, self)

        tk.Label(
            outer,
            text="连按两下 Esc 变回咸鱼",
            bg="#18181b",
            fg="#71717a",
            font=("Microsoft YaHei UI", 8),
            pady=4,
        ).pack()

        win.bind_all("<Escape>", self._on_game_escape)
        win.focus_force()

    def _on_game_escape(self, _event: tk.Event) -> None:
        if self.mode != "game":
            return
        now = time.monotonic()
        if now - self.last_esc_press <= 0.55:
            self.last_esc_press = 0.0
            self._return_to_fish()
        else:
            self.last_esc_press = now

    def _return_to_fish(self) -> None:
        if self.game_win is not None:
            try:
                self.game_win.unbind_all("<Escape>")
                self.game_win.destroy()
            except Exception:
                pass
            self.game_win = None
        self.mode = "fish"
        self.root.deiconify()
        self.root.attributes("-topmost", self.topmost)
        self._save_state()


class Game2048Panel:
    def __init__(self, parent: tk.Frame, win: tk.Toplevel, app: FishingPetApp) -> None:
        self.app = app
        self.size = 4
        self.grid = [[0] * 4 for _ in range(4)]
        self.score = 0
        self.prev_state = None
        self.won_ack = False

        top = tk.Frame(parent, bg="#18181b")
        top.pack(fill="x", pady=(0, 6))

        self.score_lbl = tk.Label(top, text="得分 0", bg="#27272a", fg="#f4f4f5", font=("Consolas", 9, "bold"), padx=8, pady=3)
        self.score_lbl.pack(side="left")
        self.best_lbl = tk.Label(top, text=f"最高 {app.best_2048}", bg="#27272a", fg="#a1a1aa", font=("Consolas", 9), padx=8, pady=3)
        self.best_lbl.pack(side="left", padx=(6, 0))

        tk.Button(top, text="重开", command=self.new_game, bg="#7c3aed", fg="#ffffff", bd=0, font=("Microsoft YaHei UI", 8, "bold"), padx=8, pady=3, cursor="hand2").pack(side="right")
        self.undo_btn = tk.Button(top, text="撤回", command=self.undo, bg="#27272a", fg="#d4d4d8", bd=0, font=("Microsoft YaHei UI", 8), padx=8, pady=3, cursor="hand2")
        self.undo_btn.pack(side="right", padx=(0, 4))

        board = tk.Frame(parent, bg="#27272a", padx=5, pady=5)
        board.pack()
        self.cells: list[list[tk.Label]] = []
        for r in range(4):
            row = []
            for c in range(4):
                lbl = tk.Label(board, text="", width=4, height=2, font=("Consolas", 13, "bold"), bg="#3f3f46", fg="#f4f4f5")
                lbl.grid(row=r, column=c, padx=3, pady=3)
                row.append(lbl)
            self.cells.append(row)

        self.status_lbl = tk.Label(parent, text="", bg="#18181b", fg="#fbbf24", font=("Microsoft YaHei UI", 8, "bold"))
        self.status_lbl.pack(pady=(4, 0))

        pad = tk.Frame(parent, bg="#18181b", pady=4)
        pad.pack(fill="x")
        tk.Label(pad, text="方向键 / WASD", bg="#18181b", fg="#71717a", font=("Microsoft YaHei UI", 8)).pack(side="left")
        for sym, d in [("→", "right"), ("↓", "down"), ("↑", "up"), ("←", "left")]:
            tk.Button(pad, text=sym, command=lambda dir_=d: self.move(dir_), bg="#27272a", fg="#f4f4f5", bd=0, font=("Segoe UI", 9, "bold"), width=3, cursor="hand2").pack(side="right", padx=2)

        win.bind("<Key>", self._on_key)
        self.new_game()

    def new_game(self) -> None:
        self.grid = [[0] * 4 for _ in range(4)]
        self.score = 0
        self.prev_state = None
        self.won_ack = False
        self.status_lbl.configure(text="")
        self._add_tile()
        self._add_tile()
        self._render()

    def _add_tile(self) -> None:
        empty = [(r, c) for r in range(4) for c in range(4) if self.grid[r][c] == 0]
        if empty:
            r, c = random.choice(empty)
            self.grid[r][c] = 2 if random.random() < 0.9 else 4

    def _slide(self, line: list[int]) -> tuple[list[int], int]:
        nz = [v for v in line if v != 0]
        out, gained, i = [], 0, 0
        while i < len(nz):
            if i + 1 < len(nz) and nz[i] == nz[i + 1]:
                val = nz[i] * 2
                out.append(val)
                gained += val
                i += 2
            else:
                out.append(nz[i])
                i += 1
        while len(out) < 4:
            out.append(0)
        return out, gained

    def move(self, direction: str) -> None:
        snap = ([row[:] for row in self.grid], self.score)
        moved = False
        gained_total = 0
        for i in range(4):
            if direction == "left":
                line = [self.grid[i][j] for j in range(4)]
            elif direction == "right":
                line = [self.grid[i][3 - j] for j in range(4)]
            elif direction == "up":
                line = [self.grid[j][i] for j in range(4)]
            else:
                line = [self.grid[3 - j][i] for j in range(4)]
            merged, g = self._slide(line)
            gained_total += g
            for j in range(4):
                r, c = (i, j) if direction == "left" else (i, 3 - j) if direction == "right" else (j, i) if direction == "up" else (3 - j, i)
                if self.grid[r][c] != merged[j]:
                    moved = True
                self.grid[r][c] = merged[j]
        if moved:
            self.prev_state = snap
            self.score += gained_total
            if self.score > self.app.best_2048:
                self.app.best_2048 = self.score
                self.app._save_state()
            self._add_tile()
            self._render()
            if not self.won_ack and any(2048 in row for row in self.grid):
                self.won_ack = True
                self.status_lbl.configure(text="🎉 合成 2048！")
            elif not self._has_moves():
                self.status_lbl.configure(text="无路可走了，点重开再来")

    def _has_moves(self) -> bool:
        for r in range(4):
            for c in range(4):
                if self.grid[r][c] == 0:
                    return True
                if r + 1 < 4 and self.grid[r][c] == self.grid[r + 1][c]:
                    return True
                if c + 1 < 4 and self.grid[r][c] == self.grid[r][c + 1]:
                    return True
        return False

    def undo(self) -> None:
        if not self.prev_state:
            return
        self.grid, self.score = self.prev_state
        self.prev_state = None
        self.status_lbl.configure(text="")
        self._render()

    def _on_key(self, event: tk.Event) -> None:
        m = {"Left": "left", "a": "left", "A": "left", "Right": "right", "d": "right", "D": "right", "Up": "up", "w": "up", "W": "up", "Down": "down", "s": "down", "S": "down"}
        if event.keysym in m:
            self.move(m[event.keysym])

    def _render(self) -> None:
        self.score_lbl.configure(text=f"得分 {self.score}")
        self.best_lbl.configure(text=f"最高 {self.app.best_2048}")
        self.undo_btn.configure(state="normal" if self.prev_state else "disabled")
        for r in range(4):
            for c in range(4):
                v = self.grid[r][c]
                bg, fg = TILE_COLORS.get(v, ("#9333ea", "#ffffff"))
                fs = 10 if v >= 1024 else 12 if v >= 128 else 13
                self.cells[r][c].configure(text=str(v) if v else "", bg=bg, fg=fg, font=("Consolas", fs, "bold"))


class SnakePanel:
    def __init__(self, parent: tk.Frame, win: tk.Toplevel, app: FishingPetApp) -> None:
        self.app = app
        self.win = win
        self.cols = 14
        self.rows = 14
        self.cell = 17
        self.score = 0
        self.direction = (1, 0)
        self.next_dir = (1, 0)
        self.snake: list[tuple[int, int]] = []
        self.food = (0, 0)
        self.alive = False

        top = tk.Frame(parent, bg="#18181b")
        top.pack(fill="x", pady=(0, 6))
        self.score_lbl = tk.Label(top, text="得分 0", bg="#27272a", fg="#f4f4f5", font=("Consolas", 9, "bold"), padx=8, pady=3)
        self.score_lbl.pack(side="left")
        self.best_lbl = tk.Label(top, text=f"最高 {app.best_snake}", bg="#27272a", fg="#a1a1aa", font=("Consolas", 9), padx=8, pady=3)
        self.best_lbl.pack(side="left", padx=(6, 0))
        tk.Button(top, text="重开", command=self.start, bg="#7c3aed", fg="#ffffff", bd=0, font=("Microsoft YaHei UI", 8, "bold"), padx=8, pady=3, cursor="hand2").pack(side="right")

        self.canvas = tk.Canvas(parent, width=self.cols * self.cell, height=self.rows * self.cell, bg="#27272a", highlightthickness=0)
        self.canvas.pack()

        win.bind("<Key>", self._on_key)
        self.start()

    def start(self) -> None:
        self.snake = [(5, 7), (4, 7), (3, 7)]
        self.direction = (1, 0)
        self.next_dir = (1, 0)
        self.score = 0
        self.alive = True
        self._spawn_food()
        self._draw()
        self._tick()

    def _spawn_food(self) -> None:
        empty = [(x, y) for x in range(self.cols) for y in range(self.rows) if (x, y) not in self.snake]
        self.food = random.choice(empty) if empty else (0, 0)

    def _on_key(self, event: tk.Event) -> None:
        dirs = {"Left": (-1, 0), "a": (-1, 0), "A": (-1, 0), "Right": (1, 0), "d": (1, 0), "D": (1, 0), "Up": (0, -1), "w": (0, -1), "W": (0, -1), "Down": (0, 1), "s": (0, 1), "S": (0, 1)}
        nd = dirs.get(event.keysym)
        if nd and (nd[0] + self.direction[0] != 0 or nd[1] + self.direction[1] != 0):
            self.next_dir = nd

    def _tick(self) -> None:
        if not self.alive or not self.win.winfo_exists():
            return
        self.direction = self.next_dir
        hx, hy = self.snake[0]
        nx, ny = hx + self.direction[0], hy + self.direction[1]
        if nx < 0 or nx >= self.cols or ny < 0 or ny >= self.rows or (nx, ny) in self.snake[:-1]:
            self.alive = False
            self._draw(game_over=True)
            return
        self.snake.insert(0, (nx, ny))
        if (nx, ny) == self.food:
            self.score += 10
            if self.score > self.app.best_snake:
                self.app.best_snake = self.score
                self.app._save_state()
            self._spawn_food()
        else:
            self.snake.pop()
        self._draw()
        self.win.after(135, self._tick)

    def _draw(self, game_over: bool = False) -> None:
        self.score_lbl.configure(text=f"得分 {self.score}")
        self.best_lbl.configure(text=f"最高 {self.app.best_snake}")
        self.canvas.delete("all")
        fx, fy = self.food
        c = self.cell
        self.canvas.create_oval(fx * c + 3, fy * c + 3, (fx + 1) * c - 3, (fy + 1) * c - 3, fill="#f59e0b", outline="")
        for idx, (sx, sy) in enumerate(self.snake):
            color = "#10b981" if idx == 0 else "#34d399"
            self.canvas.create_rectangle(sx * c + 2, sy * c + 2, (sx + 1) * c - 2, (sy + 1) * c - 2, fill=color, outline="")
        if game_over:
            self.canvas.create_text(self.cols * c // 2, self.rows * c // 2, text="撞墙啦！点重开再来", fill="#ffffff", font=("Microsoft YaHei UI", 10, "bold"))


class MuyuPanel:
    def __init__(self, parent: tk.Frame, app: FishingPetApp) -> None:
        self.app = app
        self.lbl = tk.Label(parent, text=f"今日功德：{app.merit_count}", bg="#18181b", fg="#fbbf24", font=("Microsoft YaHei UI", 11, "bold"), pady=6)
        self.lbl.pack()
        self.toast = tk.Label(parent, text="", bg="#18181b", fg="#a1a1aa", font=("Microsoft YaHei UI", 9))
        self.toast.pack()
        btn = tk.Button(
            parent,
            text="🪵 敲一下\n功德 +1",
            command=self._tap,
            bg="#27272a",
            fg="#f4f4f5",
            activebackground="#3f3f46",
            activeforeground="#ffffff",
            bd=0,
            font=("Microsoft YaHei UI", 11, "bold"),
            width=16,
            height=4,
            cursor="hand2",
        )
        btn.pack(pady=8)

    def _tap(self) -> None:
        self.app.merit_count += 1
        self.app._save_state()
        self.lbl.configure(text=f"今日功德：{self.app.merit_count}")
        self.toast.configure(text=random.choice(["功德 +1", "烦恼 -1", "摸鱼心安 +1"]))


def main() -> None:
    root = tk.Tk()
    FishingPetApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
