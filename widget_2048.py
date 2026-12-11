import json
import os
import random
import tkinter as tk
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
SAVE_PATH = APP_DIR / "save_2048.json"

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


class Desk2048Widget:
    """Compact, always-on-top, collapsible 2048 desktop widget."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.size = 4
        self.grid = [[0] * self.size for _ in range(self.size)]
        self.score = 0
        self.best = 0
        self.prev_state = None
        self.won_ack = False
        self.topmost = True
        self.collapsed = False
        self.alpha_levels = [0.96, 0.82, 0.65]
        self.alpha_idx = 0
        self._drag_x = 0
        self._drag_y = 0

        self._load_save()
        self._setup_window()
        self._build_ui()
        if not any(any(row) for row in self.grid):
            self.new_game()
        else:
            self.render()

    def _setup_window(self) -> None:
        self.root.title("2048 桌边组件")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", self.topmost)
        self.root.attributes("-alpha", self.alpha_levels[self.alpha_idx])
        self.root.configure(bg="#18181b")

        # Position near bottom-right corner by default if no saved position
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        x = max(20, screen_w - 320)
        y = max(20, screen_h - 460)
        if hasattr(self, "_saved_pos") and self._saved_pos:
            sx, sy = self._saved_pos
            if 0 <= sx <= screen_w - 100 and 0 <= sy <= screen_h - 60:
                x, y = sx, sy
        self.root.geometry(f"+{x}+{y}")

        self.root.bind("<Key>", self._on_key)

    def _build_ui(self) -> None:
        self.container = tk.Frame(
            self.root, bg="#18181b", highlightbackground="#3f3f46", highlightthickness=1
        )
        self.container.pack(fill="both", expand=True)

        # Top drag & control bar
        self.title_bar = tk.Frame(self.container, bg="#18181b", padx=10, pady=7)
        self.title_bar.pack(fill="x")
        self.title_bar.bind("<ButtonPress-1>", self._start_drag)
        self.title_bar.bind("<B1-Motion>", self._on_drag)
        self.title_bar.bind("<ButtonRelease-1>", self._stop_drag)

        self.title_lbl = tk.Label(
            self.title_bar,
            text="2048",
            fg="#f4f4f5",
            bg="#18181b",
            font=("Segoe UI", 11, "bold"),
            cursor="fleur",
        )
        self.title_lbl.pack(side="left")
        self.title_lbl.bind("<ButtonPress-1>", self._start_drag)
        self.title_lbl.bind("<B1-Motion>", self._on_drag)
        self.title_lbl.bind("<ButtonRelease-1>", self._stop_drag)

        self.mini_score_lbl = tk.Label(
            self.title_bar,
            text="",
            fg="#a1a1aa",
            bg="#18181b",
            font=("Consolas", 9),
        )
        self.mini_score_lbl.pack(side="left", padx=(8, 0))

        # Window action buttons (right side)
        btn_cfg = {
            "bg": "#27272a",
            "fg": "#d4d4d8",
            "activebackground": "#3f3f46",
            "activeforeground": "#ffffff",
            "bd": 0,
            "font": ("Segoe UI", 8),
            "cursor": "hand2",
            "padx": 6,
            "pady": 2,
        }

        self.close_btn = tk.Button(
            self.title_bar, text="×", command=self._quit, **btn_cfg
        )
        self.close_btn.pack(side="right", padx=(3, 0))

        self.collapse_btn = tk.Button(
            self.title_bar, text="▴", command=self._toggle_collapse, **btn_cfg
        )
        self.collapse_btn.pack(side="right", padx=(3, 0))

        self.alpha_btn = tk.Button(
            self.title_bar, text="半透", command=self._cycle_alpha, **btn_cfg
        )
        self.alpha_btn.pack(side="right", padx=(3, 0))

        self.pin_btn = tk.Button(
            self.title_bar,
            text="置顶",
            command=self._toggle_topmost,
            bg="#7c3aed",
            fg="#ffffff",
            activebackground="#6d28d9",
            activeforeground="#ffffff",
            bd=0,
            font=("Segoe UI", 8),
            cursor="hand2",
            padx=6,
            pady=2,
        )
        self.pin_btn.pack(side="right", padx=(3, 0))

        # Collapsible body
        self.body = tk.Frame(self.container, bg="#18181b", padx=10, pady=4)
        self.body.pack(fill="both", expand=True)

        # Score & actions row
        score_row = tk.Frame(self.body, bg="#18181b")
        score_row.pack(fill="x", pady=(0, 8))

        self.score_box = tk.Label(
            score_row,
            text="得分 0",
            bg="#27272a",
            fg="#f4f4f5",
            font=("Consolas", 9, "bold"),
            padx=8,
            pady=4,
        )
        self.score_box.pack(side="left")

        self.best_box = tk.Label(
            score_row,
            text=f"最高 {self.best}",
            bg="#27272a",
            fg="#a1a1aa",
            font=("Consolas", 9),
            padx=8,
            pady=4,
        )
        self.best_box.pack(side="left", padx=(6, 0))

        self.new_btn = tk.Button(
            score_row,
            text="重开",
            command=self.new_game,
            bg="#7c3aed",
            fg="#ffffff",
            activebackground="#6d28d9",
            activeforeground="#ffffff",
            bd=0,
            font=("Segoe UI", 8, "bold"),
            cursor="hand2",
            padx=8,
            pady=4,
        )
        self.new_btn.pack(side="right")

        self.undo_btn = tk.Button(
            score_row,
            text="撤回",
            command=self.undo,
            bg="#27272a",
            fg="#d4d4d8",
            activebackground="#3f3f46",
            activeforeground="#ffffff",
            bd=0,
            font=("Segoe UI", 8),
            cursor="hand2",
            padx=8,
            pady=4,
        )
        self.undo_btn.pack(side="right", padx=(0, 5))

        # 4x4 Board
        self.board_frame = tk.Frame(self.body, bg="#27272a", padx=6, pady=6)
        self.board_frame.pack()

        self.cells = []
        for r in range(self.size):
            row_cells = []
            for c in range(self.size):
                lbl = tk.Label(
                    self.board_frame,
                    text="",
                    width=4,
                    height=2,
                    font=("Consolas", 14, "bold"),
                    bg="#3f3f46",
                    fg="#f4f4f5",
                )
                lbl.grid(row=r, column=c, padx=3, pady=3)
                row_cells.append(lbl)
            self.cells.append(row_cells)

        # Status / overlay banner
        self.status_lbl = tk.Label(
            self.body,
            text="",
            bg="#18181b",
            fg="#fbbf24",
            font=("Segoe UI", 9, "bold"),
        )
        self.status_lbl.pack(fill="x", pady=(4, 0))

        # Bottom control pad
        ctrl_row = tk.Frame(self.body, bg="#18181b", pady=6)
        ctrl_row.pack(fill="x")

        tk.Label(
            ctrl_row,
            text="方向键 / WASD",
            bg="#18181b",
            fg="#71717a",
            font=("Segoe UI", 8),
        ).pack(side="left")

        pad_frame = tk.Frame(ctrl_row, bg="#18181b")
        pad_frame.pack(side="right")

        for symbol, direction in [("→", "right"), ("↓", "down"), ("↑", "up"), ("←", "left")]:
            b = tk.Button(
                pad_frame,
                text=symbol,
                command=lambda d=direction: self.move(d),
                bg="#27272a",
                fg="#f4f4f5",
                activebackground="#3f3f46",
                activeforeground="#ffffff",
                bd=0,
                font=("Segoe UI", 9, "bold"),
                width=3,
                cursor="hand2",
            )
            b.pack(side="right", padx=2)

    # --- Window interactions ---
    def _start_drag(self, event: tk.Event) -> None:
        self._drag_x = event.x_root - self.root.winfo_x()
        self._drag_y = event.y_root - self.root.winfo_y()

    def _on_drag(self, event: tk.Event) -> None:
        x = event.x_root - self._drag_x
        y = event.y_root - self._drag_y
        self.root.geometry(f"+{x}+{y}")

    def _stop_drag(self, _event: tk.Event) -> None:
        self._save_state()

    def _toggle_topmost(self) -> None:
        self.topmost = not self.topmost
        self.root.attributes("-topmost", self.topmost)
        self.pin_btn.configure(
            bg="#7c3aed" if self.topmost else "#27272a",
            fg="#ffffff" if self.topmost else "#a1a1aa",
        )

    def _cycle_alpha(self) -> None:
        self.alpha_idx = (self.alpha_idx + 1) % len(self.alpha_levels)
        alpha = self.alpha_levels[self.alpha_idx]
        self.root.attributes("-alpha", alpha)
        labels = ["实色", "82%", "65%"]
        self.alpha_btn.configure(text=labels[self.alpha_idx])

    def _toggle_collapse(self) -> None:
        self.collapsed = not self.collapsed
        if self.collapsed:
            self.body.pack_forget()
            self.collapse_btn.configure(text="▾")
            self.mini_score_lbl.configure(text=f"得分 {self.score}")
        else:
            self.mini_score_lbl.configure(text="")
            self.body.pack(fill="both", expand=True)
            self.collapse_btn.configure(text="▴")

    def _quit(self) -> None:
        self._save_state()
        self.root.destroy()

    # --- Persistence ---
    def _load_save(self) -> None:
        if not SAVE_PATH.exists():
            return
        try:
            data = json.loads(SAVE_PATH.read_text(encoding="utf-8"))
            self.best = int(data.get("best", 0))
            saved_grid = data.get("grid")
            if isinstance(saved_grid, list) and len(saved_grid) == self.size:
                self.grid = saved_grid
                self.score = int(data.get("score", 0))
            pos = data.get("pos")
            if isinstance(pos, list) and len(pos) == 2:
                self._saved_pos = (int(pos[0]), int(pos[1]))
        except Exception:
            pass

    def _save_state(self) -> None:
        try:
            payload = {
                "best": self.best,
                "score": self.score,
                "grid": self.grid,
                "pos": [self.root.winfo_x(), self.root.winfo_y()],
            }
            SAVE_PATH.write_text(json.dumps(payload), encoding="utf-8")
        except Exception:
            pass

    # --- 2048 Logic ---
    def new_game(self) -> None:
        self.grid = [[0] * self.size for _ in range(self.size)]
        self.score = 0
        self.prev_state = None
        self.won_ack = False
        self.status_lbl.configure(text="")
        self._add_random_tile()
        self._add_random_tile()
        self.render()
        self._save_state()

    def _add_random_tile(self) -> bool:
        empty = [
            (r, c)
            for r in range(self.size)
            for c in range(self.size)
            if self.grid[r][c] == 0
        ]
        if not empty:
            return False
        r, c = random.choice(empty)
        self.grid[r][c] = 2 if random.random() < 0.9 else 4
        return True

    def _slide_line(self, line: list[int]) -> tuple[list[int], int]:
        non_zero = [v for v in line if v != 0]
        merged: list[int] = []
        gained = 0
        i = 0
        while i < len(non_zero):
            if i + 1 < len(non_zero) and non_zero[i] == non_zero[i + 1]:
                val = non_zero[i] * 2
                merged.append(val)
                gained += val
                i += 2
            else:
                merged.append(non_zero[i])
                i += 1
        while len(merged) < self.size:
            merged.append(0)
        return merged, gained

    def move(self, direction: str) -> None:
        snapshot = ([row[:] for row in self.grid], self.score)
        moved = False
        total_gained = 0

        for i in range(self.size):
            if direction == "left":
                line = [self.grid[i][j] for j in range(self.size)]
            elif direction == "right":
                line = [self.grid[i][self.size - 1 - j] for j in range(self.size)]
            elif direction == "up":
                line = [self.grid[j][i] for j in range(self.size)]
            else:
                line = [self.grid[self.size - 1 - j][i] for j in range(self.size)]

            merged, gained = self._slide_line(line)
            total_gained += gained

            for j in range(self.size):
                if direction == "left":
                    r, c = i, j
                elif direction == "right":
                    r, c = i, self.size - 1 - j
                elif direction == "up":
                    r, c = j, i
                else:
                    r, c = self.size - 1 - j, i
                if self.grid[r][c] != merged[j]:
                    moved = True
                self.grid[r][c] = merged[j]

        if moved:
            self.prev_state = snapshot
            self.score += total_gained
            if self.score > self.best:
                self.best = self.score
            self._add_random_tile()
            self.render()
            self._check_state()
            self._save_state()

    def undo(self) -> None:
        if not self.prev_state:
            return
        self.grid, self.score = self.prev_state
        self.prev_state = None
        self.status_lbl.configure(text="")
        self.render()
        self._save_state()

    def _has_moves(self) -> bool:
        for r in range(self.size):
            for c in range(self.size):
                if self.grid[r][c] == 0:
                    return True
                if r + 1 < self.size and self.grid[r][c] == self.grid[r + 1][c]:
                    return True
                if c + 1 < self.size and self.grid[r][c] == self.grid[r][c + 1]:
                    return True
        return False

    def _check_state(self) -> None:
        if not self.won_ack and any(2048 in row for row in self.grid):
            self.won_ack = True
            self.status_lbl.configure(text="🎉 合成 2048！可继续冲刺高分")
        elif not self._has_moves():
            self.status_lbl.configure(text="无路可走了，点「重开」再来一局")
        else:
            self.status_lbl.configure(text="")

    def _on_key(self, event: tk.Event) -> None:
        key_map = {
            "Left": "left",
            "a": "left",
            "A": "left",
            "Right": "right",
            "d": "right",
            "D": "right",
            "Up": "up",
            "w": "up",
            "W": "up",
            "Down": "down",
            "s": "down",
            "S": "down",
        }
        direction = key_map.get(event.keysym)
        if direction:
            self.move(direction)

    def render(self) -> None:
        self.score_box.configure(text=f"得分 {self.score}")
        self.best_box.configure(text=f"最高 {self.best}")
        if self.collapsed:
            self.mini_score_lbl.configure(text=f"得分 {self.score}")
        self.undo_btn.configure(
            state="normal" if self.prev_state else "disabled",
            fg="#d4d4d8" if self.prev_state else "#52525b",
        )
        for r in range(self.size):
            for c in range(self.size):
                val = self.grid[r][c]
                bg, fg = TILE_COLORS.get(val, ("#9333ea", "#ffffff"))
                font_size = 11 if val >= 1024 else 13 if val >= 128 else 14
                self.cells[r][c].configure(
                    text=str(val) if val else "",
                    bg=bg,
                    fg=fg,
                    font=("Consolas", font_size, "bold"),
                )


def main() -> None:
    root = tk.Tk()
    Desk2048Widget(root)
    root.mainloop()


if __name__ == "__main__":
    main()
