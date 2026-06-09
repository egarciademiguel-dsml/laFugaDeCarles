"""La Fuga de Carles — manual-play terminal puzzle/exploration game (v1).

The player navigates a hidden-monster board, losing one of three lives each
time they step on a monster, with the goal of reaching the last row.

This version is *strictly manual-play*: there are no solvers, AI players,
simulations, or challenge mode. The architecture is, however, deliberately
shaped so a future "Challenge Mode" (predefined layouts, scenario libraries,
board sequences, progression) can be added without major refactoring:

  * The game *engine* is a set of pure functions with no console I/O, so it can
    later be driven headlessly by a validator or a sequence runner.
  * Monster positions are produced through a ``LayoutProvider`` protocol. v1
    ships only ``RandomLayoutProvider``; future providers (predefined,
    handcrafted, scenario libraries) plug into the same seam.
  * ``MonsterLayout`` is a validated value object, so handcrafted puzzles get
    the same correctness guarantees as random ones for free.

Requires Python 3.11+. Standard library only.
"""

from __future__ import annotations

import random
import sys
from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol


# --------------------------------------------------------------------------- #
# Settings
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Settings:
    """Tunable game constants.

    Isolated so a future progression/balancing system can vary them per board
    without touching engine or rendering code.
    """

    n: int = 5
    """Number of rows. The board has ``n`` rows and ``n + 1`` columns."""

    start_lives: int = 3
    """Lives the player begins with."""

    player_symbol: str = "P"
    monster_symbol: str = "M"
    unknown_symbol: str = "."
    life_symbol: str = "♥"  # heart

    def __post_init__(self) -> None:
        if self.n < 1:
            raise ValueError("Settings.n must be >= 1")
        if self.start_lives < 1:
            raise ValueError("Settings.start_lives must be >= 1")

    @property
    def rows(self) -> int:
        """Number of rows on the board."""
        return self.n

    @property
    def cols(self) -> int:
        """Number of columns on the board (``n + 1``)."""
        return self.n + 1


# --------------------------------------------------------------------------- #
# Core types
# --------------------------------------------------------------------------- #
Position = tuple[int, int]  # (row, col)


class GameStatus(Enum):
    """Lifecycle of a single game."""

    PLAYING = "playing"
    WON = "won"
    LOST = "lost"


class Move(Enum):
    """A 4-directional move expressed as a (row, col) delta."""

    UP = (-1, 0)
    DOWN = (1, 0)
    LEFT = (0, -1)
    RIGHT = (0, 1)

    @property
    def delta(self) -> Position:
        """The (row, col) offset applied by this move."""
        return self.value


@dataclass(frozen=True)
class MonsterLayout:
    """Immutable, validated set of monster positions.

    Stored as a ``row -> column`` mapping. Validation guarantees the core game
    constraints regardless of whether the layout was generated randomly or
    handcrafted: exactly one monster per row, all in distinct columns (so
    exactly one column is monster-free), within the board dimensions.
    """

    positions: dict[int, int]
    rows: int
    cols: int

    def __post_init__(self) -> None:
        if set(self.positions.keys()) != set(range(self.rows)):
            raise ValueError("layout must contain exactly one monster per row")
        cols = list(self.positions.values())
        if any(not (0 <= c < self.cols) for c in cols):
            raise ValueError("monster column out of board bounds")
        if len(set(cols)) != len(cols):
            raise ValueError("monster columns must be distinct")

    def is_monster(self, pos: Position) -> bool:
        """Return whether ``pos`` holds a monster."""
        row, col = pos
        return self.positions.get(row) == col


# --------------------------------------------------------------------------- #
# Layout providers (the extensibility seam for Challenge Mode)
# --------------------------------------------------------------------------- #
class LayoutProvider(Protocol):
    """Source of monster layouts.

    v1 has a single random implementation. Future providers (predefined,
    handcrafted, scenario libraries, board sequences) implement this same
    protocol so the game engine never needs to know where a layout came from.
    """

    def get_layout(self, settings: Settings, start_col: int) -> MonsterLayout:
        """Produce a layout for ``settings`` with the start cell kept safe."""
        ...


class RandomLayoutProvider:
    """Generates a random, constraint-satisfying layout.

    The construction is a permutation of ``n`` distinct columns over ``n`` rows,
    which satisfies all board constraints by construction. The single
    start-safety condition (row-0 monster must not sit on the start column) is
    enforced by re-shuffling, which terminates trivially because at least two
    columns are always available for row 0.
    """

    def __init__(self, rng: random.Random | None = None) -> None:
        self._rng = rng or random.Random()

    def get_layout(self, settings: Settings, start_col: int) -> MonsterLayout:
        rows, cols = settings.rows, settings.cols
        while True:
            free_col = self._rng.randrange(cols)
            monster_cols = [c for c in range(cols) if c != free_col]
            self._rng.shuffle(monster_cols)
            positions = {row: monster_cols[row] for row in range(rows)}
            if positions[0] != start_col:
                return MonsterLayout(positions, rows=rows, cols=cols)
            # Row-0 monster landed on the start cell; reshuffle and retry.


# --------------------------------------------------------------------------- #
# Mutable run state
# --------------------------------------------------------------------------- #
@dataclass
class GameState:
    """Mutable state of a single game run."""

    player: Position
    start: Position
    lives: int
    attempt: int = 1
    revealed: set[Position] = field(default_factory=set)
    status: GameStatus = GameStatus.PLAYING


# --------------------------------------------------------------------------- #
# Engine — pure logic, no I/O. Reusable headlessly by future Challenge Mode.
# --------------------------------------------------------------------------- #
def in_bounds(pos: Position, settings: Settings) -> bool:
    """Return whether ``pos`` lies on the board."""
    row, col = pos
    return 0 <= row < settings.rows and 0 <= col < settings.cols


def next_position(pos: Position, move: Move) -> Position:
    """Return the position reached from ``pos`` by ``move`` (unclamped)."""
    dr, dc = move.delta
    row, col = pos
    return (row + dr, col + dc)


def is_goal_row(pos: Position, settings: Settings) -> bool:
    """Return whether ``pos`` is on the last (goal) row."""
    return pos[0] == settings.rows - 1


class MoveResult(Enum):
    """Outcome of attempting a move, used to drive UI messaging."""

    MOVED = "moved"
    BLOCKED = "blocked"  # off-board: no-op
    COLLISION = "collision"  # stepped on a monster
    WON = "won"


def apply_move(
    state: GameState,
    layout: MonsterLayout,
    settings: Settings,
    move: Move,
) -> MoveResult:
    """Apply ``move`` to ``state`` in place and report what happened.

    Rules enforced here:
      * Off-board moves are rejected as no-ops (``BLOCKED``).
      * Entering a monster cell costs a life, permanently reveals that monster,
        ends the attempt, and returns the player to the start (``COLLISION``);
        if that exhausts all lives the status becomes ``LOST``.
      * Entering a safe cell on the goal row wins (``WON``).

    Note: re-entering an already-revealed monster still costs a life — revealed
    status only affects display, never collision logic.
    """
    target = next_position(state.player, move)

    if not in_bounds(target, settings):
        return MoveResult.BLOCKED

    if layout.is_monster(target):
        state.revealed.add(target)
        state.lives -= 1
        state.player = state.start
        state.attempt += 1
        if state.lives <= 0:
            state.status = GameStatus.LOST
        return MoveResult.COLLISION

    state.player = target
    if is_goal_row(target, settings):
        state.status = GameStatus.WON
        return MoveResult.WON
    return MoveResult.MOVED


# --------------------------------------------------------------------------- #
# Rendering — pure: state -> string
# --------------------------------------------------------------------------- #
class Renderer:
    """Turns game state into the terminal display string."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def render(self, state: GameState, layout: MonsterLayout) -> str:
        """Return the full board view for the current state.

        Only *revealed* monsters are shown; undiscovered monsters remain hidden
        behind the unknown symbol.
        """
        s = self._settings
        lines: list[str] = []
        lines.append(self._header(state))
        lines.append("")
        for row in range(s.rows):
            cells: list[str] = []
            for col in range(s.cols):
                pos = (row, col)
                if pos == state.player:
                    cells.append(s.player_symbol)
                elif pos in state.revealed:
                    cells.append(s.monster_symbol)
                else:
                    cells.append(s.unknown_symbol)
            lines.append("  " + " ".join(cells))
        lines.append("")
        lines.append("Controls: W=up  A=left  S=down  D=right  Q=quit")
        return "\n".join(lines)

    def _header(self, state: GameState) -> str:
        s = self._settings
        hearts = s.life_symbol * state.lives
        row, col = state.player
        return (
            f"La Fuga de Carles   "
            f"Attempt: {state.attempt}   "
            f"Lives: {hearts} ({state.lives})   "
            f"Pos: (row {row}, col {col})"
        )


# --------------------------------------------------------------------------- #
# Input handling
# --------------------------------------------------------------------------- #
class Command(Enum):
    """Non-move commands the player can issue."""

    QUIT = "quit"
    INVALID = "invalid"


_KEY_TO_MOVE: dict[str, Move] = {
    "w": Move.UP,
    "s": Move.DOWN,
    "a": Move.LEFT,
    "d": Move.RIGHT,
}


def parse_input(raw: str) -> Move | Command:
    """Map a raw input line to a ``Move`` or a ``Command``.

    Tolerant of surrounding whitespace and case; unknown keys yield
    ``Command.INVALID`` so the loop can re-prompt without side effects.
    """
    key = raw.strip().lower()
    if key in _KEY_TO_MOVE:
        return _KEY_TO_MOVE[key]
    if key == "q":
        return Command.QUIT
    return Command.INVALID


# --------------------------------------------------------------------------- #
# Game orchestration — the only component (besides prompts) doing console I/O
# --------------------------------------------------------------------------- #
class Game:
    """Drives a single manual-play game: setup, the move loop, and outcome."""

    def __init__(self, settings: Settings, provider: LayoutProvider) -> None:
        self._settings = settings
        self._provider = provider
        self._renderer = Renderer(settings)

    def run(self) -> None:
        """Set up a board and run the interactive loop until win/lose/quit."""
        s = self._settings
        start_col = self._prompt_start_column()
        if start_col is None:
            print("Goodbye!")
            return

        layout = self._provider.get_layout(s, start_col)
        start: Position = (0, start_col)
        state = GameState(player=start, start=start, lives=s.start_lives)

        message = "Reach the last row. Beware hidden monsters!"
        while state.status is GameStatus.PLAYING:
            self._clear_and_show(state, layout, message)
            try:
                raw = input("> ")
            except EOFError:
                print("\nGoodbye!")
                return

            action = parse_input(raw)
            if action is Command.QUIT:
                print("Goodbye!")
                return
            if action is Command.INVALID:
                message = "Unknown key. Use W / A / S / D / Q."
                continue

            message = self._describe(apply_move(state, layout, self._settings, action))

        self._clear_and_show(state, layout, message)
        self._announce_outcome(state)

    # -- helpers ----------------------------------------------------------- #
    def _prompt_start_column(self) -> int | None:
        """Ask the player for a starting column. Returns None to quit."""
        s = self._settings
        prompt = (
            f"Board is {s.rows} rows x {s.cols} cols. "
            f"Choose start column (0-{s.cols - 1}), or Q to quit: "
        )
        while True:
            try:
                raw = input(prompt).strip().lower()
            except EOFError:
                return None
            if raw == "q":
                return None
            if raw.isdigit() and 0 <= int(raw) < s.cols:
                return int(raw)
            print(f"Please enter a number between 0 and {s.cols - 1}.")

    def _clear_and_show(self, state: GameState, layout: MonsterLayout, message: str) -> None:
        """Render the board followed by the latest status message."""
        print("\n" + self._renderer.render(state, layout))
        if message:
            print(message)

    @staticmethod
    def _describe(result: MoveResult) -> str:
        """Human-readable message for a move result."""
        match result:
            case MoveResult.MOVED:
                return ""
            case MoveResult.BLOCKED:
                return "Blocked — edge of the board."
            case MoveResult.COLLISION:
                return "Monster! Lost a life. Back to start."
            case MoveResult.WON:
                return ""
        return ""

    @staticmethod
    def _announce_outcome(state: GameState) -> None:
        if state.status is GameStatus.WON:
            print("\n*** YOU WIN! Carles escaped. ***")
        elif state.status is GameStatus.LOST:
            print("\n*** GAME OVER — all lives lost. ***")


def main() -> None:
    """Entry point: build default settings + random provider and play once."""
    # Best-effort UTF-8 output so the heart symbol renders on legacy (cp1252)
    # Windows consoles instead of crashing; harmless where already UTF-8.
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, OSError):
        pass

    settings = Settings()
    provider = RandomLayoutProvider()
    Game(settings, provider).run()


if __name__ == "__main__":
    main()
