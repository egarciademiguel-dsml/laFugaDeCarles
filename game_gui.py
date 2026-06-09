"""La Fuga de Carles — Tkinter graphical interface.

A windowed front-end for the game engine in ``main.py``. The engine (board
rules, layout generation, move logic) is reused unchanged; this module only
adds rendering and input via Tkinter (standard library — no installs needed).

Differences from the terminal version:
  * There is an **entry row "outside" the board** (engine row ``-1``). The
    player starts on the middle cell of that row and uses ← / → to choose where
    to enter, then ↓ to drop into the board. The entry row has no monsters and
    costs no lives.
  * Inside the board, moves work exactly as in the terminal version, driven by
    the engine's ``apply_move``.

Run with:  python game_gui.py
Requires Python 3.11+.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont

from main import (
    GameState,
    GameStatus,
    Move,
    MoveResult,
    RandomLayoutProvider,
    Settings,
    apply_move,
)


# --------------------------------------------------------------------------- #
# Visual constants
# --------------------------------------------------------------------------- #
ENTRY_ROW = -1      # engine row index used for the "outside" staging row

BG = "#1e1e2e"      # window background
GRID_BG = "#313244"  # empty / unknown board cell
ENTRY_BG = "#45475a"  # empty entry-row cell (a slidable track)
PLAYER_BG = "#89b4fa"  # cell holding the player
MONSTER_BG = "#f38ba8"  # revealed monster cell
GOAL_BG = "#2a3a2a"  # tint for the goal (last) row
TEXT = "#cdd6f4"
MUTED = "#9399b2"

PLAYER_GLYPH = "🦊"   # Carles
MONSTER_GLYPH = "👾"
HEART = "❤️"


def start_column(settings: Settings) -> int:
    """Middle column of the entry row — the fixed starting position."""
    return settings.cols // 2


# --------------------------------------------------------------------------- #
# Application window
# --------------------------------------------------------------------------- #
class GameApp:
    """Tkinter window that drives one game at a time, reusing the engine."""

    def __init__(self, root: tk.Tk, settings: Settings | None = None) -> None:
        self._root = root
        self._settings = settings or Settings()
        self._provider = RandomLayoutProvider()

        root.title("La Fuga de Carles")
        root.configure(bg=BG)
        root.resizable(False, False)

        self._cell_font = tkfont.Font(size=22)
        self._status_font = tkfont.Font(size=13, weight="bold")
        self._caption_font = tkfont.Font(size=10)

        self._build_widgets()
        self._bind_keys()
        self.new_game()

    # -- construction ------------------------------------------------------ #
    def _build_widgets(self) -> None:
        s = self._settings

        self._status = tk.Label(
            self._root, font=self._status_font, fg=TEXT, bg=BG, pady=8
        )
        self._status.grid(row=0, column=0)

        # Cell labels keyed by engine (row, col); entry row uses row == -1.
        self._cells: dict[tuple[int, int], tk.Label] = {}

        # Entry row ("outside" the board).
        entry = tk.Frame(self._root, bg=BG, padx=12)
        entry.grid(row=1, column=0)
        tk.Label(
            entry, text="entry — slide ← →, then ↓ to enter",
            font=self._caption_font, fg=MUTED, bg=BG,
        ).grid(row=0, column=0, columnspan=s.cols, pady=(0, 2))
        for c in range(s.cols):
            self._cells[(ENTRY_ROW, c)] = self._make_cell(entry, row=1, col=c)

        # Visual gap between the entry row and the board.
        tk.Frame(self._root, bg=BG, height=10).grid(row=2, column=0)

        # The board itself (engine rows 0..n-1).
        board = tk.Frame(self._root, bg=BG, padx=12, pady=6)
        board.grid(row=3, column=0)
        for r in range(s.rows):
            for c in range(s.cols):
                self._cells[(r, c)] = self._make_cell(board, row=r, col=c)

        self._message = tk.Label(self._root, font=self._status_font, fg=TEXT, bg=BG)
        self._message.grid(row=4, column=0, pady=(2, 6))

        self._build_controls()

    def _make_cell(self, parent: tk.Frame, row: int, col: int) -> tk.Label:
        lbl = tk.Label(
            parent, width=2, height=1, font=self._cell_font, bg=GRID_BG, fg=TEXT
        )
        lbl.grid(row=row, column=col, padx=2, pady=2, ipadx=8, ipady=8)
        return lbl

    def _build_controls(self) -> None:
        bar = tk.Frame(self._root, bg=BG, pady=8)
        bar.grid(row=5, column=0)

        def arrow(txt: str, move: Move, r: int, c: int) -> None:
            tk.Button(
                bar, text=txt, width=3, font=self._status_font,
                command=lambda: self._do_move(move),
            ).grid(row=r, column=c, padx=3, pady=3)

        arrow("↑", Move.UP, 0, 1)
        arrow("←", Move.LEFT, 1, 0)
        arrow("↓", Move.DOWN, 1, 1)
        arrow("→", Move.RIGHT, 1, 2)

        tk.Button(
            bar, text="New Game", font=self._status_font, command=self.new_game,
        ).grid(row=0, column=3, rowspan=2, padx=(16, 0))

    def _bind_keys(self) -> None:
        bindings = {
            "<Up>": Move.UP, "w": Move.UP, "W": Move.UP,
            "<Down>": Move.DOWN, "s": Move.DOWN, "S": Move.DOWN,
            "<Left>": Move.LEFT, "a": Move.LEFT, "A": Move.LEFT,
            "<Right>": Move.RIGHT, "d": Move.RIGHT, "D": Move.RIGHT,
        }
        for key, move in bindings.items():
            self._root.bind(key, lambda _e, m=move: self._do_move(m))
        self._root.bind("n", lambda _e: self.new_game())
        self._root.bind("N", lambda _e: self.new_game())

    # -- game flow --------------------------------------------------------- #
    def new_game(self) -> None:
        """Start a fresh board with the player on the middle of the entry row."""
        s = self._settings
        col = start_column(s)
        start = (ENTRY_ROW, col)
        self._layout = self._provider.get_layout(s, col)
        self._state = GameState(player=start, start=start, lives=s.start_lives)
        self._set_message("Use ← → to choose where to enter, then ↓ to drop in.")
        self._render()

    def _do_move(self, move: Move) -> None:
        st = self._state
        if st.status is not GameStatus.PLAYING:
            return

        # Entry row is handled in the GUI: free horizontal sliding, no monsters.
        if st.player[0] == ENTRY_ROW:
            if move in (Move.LEFT, Move.RIGHT):
                new_col = st.player[1] + move.delta[1]
                if 0 <= new_col < self._settings.cols:
                    st.player = (ENTRY_ROW, new_col)
                    self._set_message("Press ↓ to enter, or keep sliding ← →.")
                else:
                    self._set_message("Edge of the entry row.")
                self._render()
                return
            if move is Move.UP:
                self._set_message("Press ↓ to enter the board.")
                return
            # move is DOWN: fall through — the engine evaluates entering row 0.

        result = apply_move(st, self._layout, self._settings, move)
        self._set_message(self._describe(result))
        self._render()

    # -- rendering --------------------------------------------------------- #
    def _render(self) -> None:
        s = self._settings
        st = self._state

        for c in range(s.cols):
            pos = (ENTRY_ROW, c)
            lbl = self._cells[pos]
            if pos == st.player:
                lbl.config(text=PLAYER_GLYPH, bg=PLAYER_BG, fg="#11111b")
            else:
                lbl.config(text="", bg=ENTRY_BG)

        # When the game is over, reveal every monster (not just the ones hit).
        game_over = st.status is not GameStatus.PLAYING
        for r in range(s.rows):
            for c in range(s.cols):
                pos = (r, c)
                lbl = self._cells[pos]
                goal = r == s.rows - 1
                if pos == st.player:
                    lbl.config(text=PLAYER_GLYPH, bg=PLAYER_BG, fg="#11111b")
                elif pos in st.revealed or (game_over and self._layout.is_monster(pos)):
                    lbl.config(text=MONSTER_GLYPH, bg=MONSTER_BG, fg="#11111b")
                else:
                    lbl.config(text="", bg=GOAL_BG if goal else GRID_BG)

        hearts = (HEART + " ") * st.lives
        self._status.config(
            text=f"Attempt {st.attempt}     Lives: {hearts}({st.lives})"
        )
        self._announce_outcome()

    def _announce_outcome(self) -> None:
        st = self._state
        if st.status is GameStatus.WON:
            self._set_message("🎉 YOU WIN! Carles escaped. Press New Game.")
        elif st.status is GameStatus.LOST:
            self._set_message("💀 GAME OVER — all lives lost. Press New Game.")

    def _set_message(self, text: str) -> None:
        self._message.config(text=text)

    @staticmethod
    def _describe(result: MoveResult) -> str:
        match result:
            case MoveResult.MOVED:
                return ""
            case MoveResult.BLOCKED:
                return "Blocked — edge of the board."
            case MoveResult.COLLISION:
                return "Monster! Lost a life. Back to the entry row."
            case MoveResult.WON:
                return ""
        return ""


def main() -> None:
    root = tk.Tk()
    GameApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
