"""La Fuga de Carles — Streamlit web interface.

A browser front-end for the game engine in ``main.py`` (board rules, layout
generation, move logic are reused unchanged). Mirrors the desktop GUI:
  * An entry row "outside" the board (engine row ``-1``): start in the middle,
    slide ← / → to choose where to enter, then ↓ to drop into the board. The
    entry row has no monsters and costs no lives.
  * When the game ends (win or lose) every monster is revealed.

Run with:  streamlit run streamlit_app.py
"""

from __future__ import annotations

import streamlit as st

from main import (
    GameState,
    GameStatus,
    Move,
    MoveResult,
    RandomLayoutProvider,
    Settings,
    apply_move,
)

ENTRY_ROW = -1

# Colours (shared palette with the desktop GUI).
BG = "#1e1e2e"
GRID_BG = "#313244"
ENTRY_BG = "#45475a"
PLAYER_BG = "#89b4fa"
MONSTER_BG = "#f38ba8"
GOAL_BG = "#2a3a2a"

PLAYER_GLYPH = "🦊"
MONSTER_GLYPH = "👾"


# --------------------------------------------------------------------------- #
# State
# --------------------------------------------------------------------------- #
def new_game() -> None:
    """Reset to a fresh board with the player on the middle of the entry row."""
    s: Settings = st.session_state.settings
    col = s.cols // 2
    start = (ENTRY_ROW, col)
    st.session_state.layout = RandomLayoutProvider().get_layout(s, col)
    st.session_state.state = GameState(player=start, start=start, lives=s.start_lives)
    st.session_state.message = "Use ← → to choose where to enter, then ↓ to drop in."


def ensure_state() -> None:
    if "settings" not in st.session_state:
        st.session_state.settings = Settings()
    if "state" not in st.session_state:
        new_game()


def do_move(move: Move) -> None:
    """Button callback: apply a move (runs before the rerun renders the board)."""
    state: GameState = st.session_state.state
    settings: Settings = st.session_state.settings
    if state.status is not GameStatus.PLAYING:
        return

    # Entry row: free horizontal sliding, no monsters; ↓ enters via the engine.
    if state.player[0] == ENTRY_ROW:
        if move in (Move.LEFT, Move.RIGHT):
            new_col = state.player[1] + move.delta[1]
            if 0 <= new_col < settings.cols:
                state.player = (ENTRY_ROW, new_col)
                st.session_state.message = "Press ↓ to enter, or keep sliding ← →."
            else:
                st.session_state.message = "Edge of the entry row."
            return
        if move is Move.UP:
            st.session_state.message = "Press ↓ to enter the board."
            return
        # move is DOWN: fall through — the engine evaluates entering row 0.

    result = apply_move(state, st.session_state.layout, settings, move)
    st.session_state.message = describe(result)


def describe(result: MoveResult) -> str:
    match result:
        case MoveResult.BLOCKED:
            return "Blocked — edge of the board."
        case MoveResult.COLLISION:
            return "Monster! Lost a life. Back to the entry row."
        case _:
            return ""


# --------------------------------------------------------------------------- #
# Rendering
# --------------------------------------------------------------------------- #
def _cell(bg: str, glyph: str = "") -> str:
    return (
        f'<div style="width:46px;height:46px;margin:3px;border-radius:8px;'
        f'display:flex;align-items:center;justify-content:center;'
        f'font-size:24px;background:{bg};">{glyph}</div>'
    )


def _row(cells: list[str]) -> str:
    return f'<div style="display:flex;justify-content:center;">{"".join(cells)}</div>'


def board_html() -> str:
    s: Settings = st.session_state.settings
    state: GameState = st.session_state.state
    layout = st.session_state.layout
    game_over = state.status is not GameStatus.PLAYING

    # Entry row (outside the board).
    entry_cells = [
        _cell(PLAYER_BG, PLAYER_GLYPH) if (ENTRY_ROW, c) == state.player else _cell(ENTRY_BG)
        for c in range(s.cols)
    ]
    caption = (
        '<div style="text-align:center;color:#9399b2;font-size:12px;margin-bottom:2px;">'
        "entry — slide ← →, then ↓ to enter</div>"
    )

    # Board rows.
    board_rows = []
    for r in range(s.rows):
        cells = []
        for c in range(s.cols):
            pos = (r, c)
            goal = r == s.rows - 1
            if pos == state.player:
                cells.append(_cell(PLAYER_BG, PLAYER_GLYPH))
            elif pos in state.revealed or (game_over and layout.is_monster(pos)):
                cells.append(_cell(MONSTER_BG, MONSTER_GLYPH))
            else:
                cells.append(_cell(GOAL_BG if goal else GRID_BG))
        board_rows.append(_row(cells))

    return (
        f'<div style="background:{BG};padding:14px;border-radius:14px;">'
        f"{caption}{_row(entry_cells)}"
        f'<div style="height:12px;"></div>'
        f'{"".join(board_rows)}'
        "</div>"
    )


# --------------------------------------------------------------------------- #
# Page
# --------------------------------------------------------------------------- #
def main() -> None:
    st.set_page_config(page_title="La Fuga de Carles", page_icon="🦊", layout="centered")
    ensure_state()

    state: GameState = st.session_state.state

    st.title("🦊 La Fuga de Carles")
    hearts = "❤️" * state.lives
    st.markdown(f"**Attempt {state.attempt}**  ·  Lives: {hearts} ({state.lives})")

    st.markdown(board_html(), unsafe_allow_html=True)

    if state.status is GameStatus.WON:
        st.success("🎉 You win! Carles escaped.")
    elif state.status is GameStatus.LOST:
        st.error("💀 Game over — all lives lost. Press New Game.")
    elif st.session_state.message:
        st.caption(st.session_state.message)

    st.write("")
    over = state.status is not GameStatus.PLAYING

    # Directional controls.
    _, up_col, _ = st.columns(3)
    up_col.button("⬆️", on_click=do_move, args=(Move.UP,), key="up",
                  use_container_width=True, disabled=over)
    left_col, down_col, right_col = st.columns(3)
    left_col.button("⬅️", on_click=do_move, args=(Move.LEFT,), key="left",
                    use_container_width=True, disabled=over)
    down_col.button("⬇️", on_click=do_move, args=(Move.DOWN,), key="down",
                    use_container_width=True, disabled=over)
    right_col.button("➡️", on_click=do_move, args=(Move.RIGHT,), key="right",
                     use_container_width=True, disabled=over)

    st.write("")
    st.button("🔄 New Game", on_click=new_game, key="new", use_container_width=True)

    with st.expander("How to play"):
        st.markdown(
            "- Reach the **last row**, avoiding hidden monsters 👾. You have **3 lives**.\n"
            "- You start on the **entry row** above the board, in the middle.\n"
            "- Use **⬅️ ➡️** to choose a column, then **⬇️** to drop into the board.\n"
            "- Step on a monster → lose a life and go back to the entry row.\n"
            "- When the game ends, all monsters are revealed."
        )


main()
