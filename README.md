# La Fuga de Carles

A small puzzle game: guide Carles 🦊 from the top of the board to the **last row**,
avoiding the hidden monsters 👾. You have **3 lives** — step on a monster and you lose
one and get sent back to the start.

**▶️ Play online (no install):** https://egarciademiguel-dsml.github.io/laFugaDeCarles/
— runs the Streamlit version entirely in your browser via WebAssembly
([stlite](https://github.com/whitphx/stlite)), hosted on GitHub Pages. First load takes
~30 s while the Python runtime downloads.

## The entry row

Above the board there's an **entry row "outside" the game**. You start in the **middle**
of it. Slide **← / →** to choose where to drop in, then press **↓** to enter the board.
The entry row has no monsters and costs no lives, so it's just for picking your way in.
Monsters are hidden until you bump into one (after which that monster stays revealed).

## Controls

| Action            | Keys                                |
|-------------------|-------------------------------------|
| Move              | Arrow keys, or `W` `A` `S` `D`      |
| Move (mouse)      | The on-screen ↑ ← ↓ → buttons       |
| New game          | **New Game** button, or `N`         |

On the entry row, `←`/`→` slide you and `↓` enters the board. Once inside, all four
directions move you cell by cell.

## Install (build the program + desktop shortcut)

From a clone of this repo, on Windows, just run the installer — it finds your Python,
builds the `.exe`, installs it, and creates a Desktop shortcut:

- **Double-click `install.bat`**, or
- in PowerShell: `./install.ps1`

Requirements: **Windows** + **Python 3.10+** (3.11+ recommended) with Tkinter (bundled
with the standard python.org installer). The installer auto-installs PyInstaller if
needed and handles Anaconda's Tcl/Tk DLLs automatically.

If Python isn't on your PATH, point the installer at it:
`./install.ps1 -Python "C:\path\to\python.exe"`

When it finishes, launch **La Fuga de Carles** from your Desktop. The program is
installed to `%LOCALAPPDATA%\Programs\La Fuga de Carles\` and is fully self-contained —
it keeps working even if Python/Anaconda is later removed.

To remove it: double-click `uninstall.bat` (or run `./uninstall.ps1`).

## How to run it

### 1. Installed program (easiest)
Double-click the **La Fuga de Carles** shortcut on your Desktop (after installing above).
No terminal needed.

### 2. From source — graphical version
Needs **Python 3.11+** (Tkinter ships with standard CPython):

```bash
python game_gui.py
```

On this machine, using the Anaconda interpreter:

```powershell
& "C:\Users\Usuario\anaconda3\python.exe" game_gui.py
```

### 3. In the browser — Streamlit version
A web UI that reuses the same engine. Install the dependency and run:

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

It opens at http://localhost:8501. Slide with the **⬅️ ➡️** buttons, drop in with **⬇️**,
and use **🔄 New Game** to restart. (Streamlit is mouse/touch driven — no keyboard keys.)

### 4. From source — terminal version
The original text-based version, played in the console:

```bash
python main.py
```

## Project layout

| File               | Purpose                                                        |
|--------------------|----------------------------------------------------------------|
| `main.py`          | Game engine (board rules, layout, move logic) + terminal play |
| `game_gui.py`      | Tkinter desktop front-end that reuses the engine              |
| `streamlit_app.py` | Streamlit web front-end that reuses the engine                |
| `icon.ico`         | Application icon                                               |

## Rebuilding the .exe

The standalone executable is built with [PyInstaller](https://pyinstaller.org/):

```powershell
pip install pyinstaller
python -m PyInstaller --onefile --windowed --noconfirm --name "La Fuga de Carles" --icon icon.ico game_gui.py
```

The result appears in `dist\La Fuga de Carles.exe`.
