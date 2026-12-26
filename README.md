# Text Document Analyzer & Word Frequency Counter

![Text Document Analyzer & Word Frequency Counter](assets/logo_full.png)

A desktop application built with **Python 3**, **Tkinter**, and **SQLite** using only Python's standard library (no third-party packages required). Supports both English and Amharic (Ethiopic) UTF-8 text. The `assets/` folder holds pre-generated PNG logo/icon images loaded directly with standard `tk.PhotoImage`, so no extra packages (like Pillow) are needed.

## Features

- Load text in three ways:
  1. Single plain-text file (`.txt`, `.md`, `.csv`, `.log`) via `Browse Doc 1` / `Browse Doc 2` (auto-loads on select) or typing/pasting a path and pressing `Enter`.
  2. Recursive folder scan (`Scan Folder (Merge)`) that merges supported files from subfolders into Doc 1 and shows the merged file count in the status bar.
  3. Direct pasted text inside a Tkinter `Text` widget (with vertical `Scrollbar`).
- Clean text using ordinary string loops (lowercase, replace Ethiopic wordspace `፡` with a space, strip ASCII and Ethiopic punctuation `።`, `፣`, `፤`, `፥`, `፦`, `፧`, `፨`, then split words) — no `re` or `collections.Counter`.
- Toggleable English and Amharic stop-word filtering stored as an immutable `frozenset`.
- Sentence counting supporting both ASCII (`.`, `!`, `?`) and Ethiopic (`።`, `፧`, `፨`) sentence-ending marks without double-counting consecutive marks.
- Manual dictionary word counting plus summary metrics (characters, words, unique words, sentence count, average word length, longest word, top word percentage).
- Adjustable **Top N Words** limit from `1` to `100` (default `10`).
- **Recursive merge sort** with `match / case` switching between **Highest Frequency**, **Alphabetical**, and **Longest Word** sorting.
- 5-button action bar: **Analyze Doc 1** | **Analyze Doc 2** | **Compare Docs** | **Export Output** | **Clear Inputs**.
- Two-document comparison (`Compare Docs`) using Python `set` operations: Union (`|`), Intersection (`&`), Difference (`-`), and Symmetric Difference (`^`).
- Scrollable horizontal bar chart drawn on a classic Tkinter `Canvas` with a vertical `Scrollbar` (supports up to `100` readable bars), plus dynamic chart and output frame headings.
- Context-aware **Export Output** matching whatever view is currently shown (Doc 1/Doc 2 analysis, comparison, or saved history) as `.txt`, `.csv`, or **Both** inside `reports/` (no `csv` or `json` modules).
- Silent append-only tab-delimited activity log written automatically to `backups/activity_log.txt` on load, folder scan, analyze, compare, and export actions.
- Local SQLite history (`analysis_history.db`) that **automatically saves** each completed Doc 1 or Doc 2 analysis. Compact **Saved History** bar provides `View History` and `Delete History` by History ID. `Clear Inputs` resets only on-screen inputs/previews without touching saved history or the activity log.

> **GUI Note:** The main window uses only classic Tkinter widgets (`Frame`, `LabelFrame`, `Label`, `Entry`, `Button`, `Checkbutton`, `Radiobutton`, `Canvas`, `Text`, `Scrollbar`, `filedialog`, and `messagebox`). Multi-line pasting and result previews use a Tkinter `Text` widget inside its own `Frame`. No `ttk` widgets are used, and `pack()` and `grid()` are never mixed inside the same container.

## Project Structure

```text
text_analyzer/
  main.py                  # Starts the Tkinter window and mainloop()
  constants.py             # ALL_CAPS settings, asset paths, Ethiopic marks, and stop words
  assets/                  # PNG logo & window icon assets (no Pillow required)
    logo_full.png          # Full logo with title text (used in README)
    logo_icon.png          # 56x56 graphic icon (header banner)
    app_icon.png           # 32x32 window titlebar/taskbar icon
  models/
    __init__.py
    document.py            # Document and WordStat classes
    analysis_result.py     # AnalysisResult class
  services/
    __init__.py
    file_service.py        # File loading, recursive folder scan, silent activity log
    analyzer_service.py    # Text cleaning, counting, validation, merge sort, set comparison
    report_service.py      # ReportWriter base + TXT/CSV subclasses + comparison/history exports
    history_db.py          # SQLite database wrapper (sqlite3)
  screens/
    __init__.py
    main_window.py         # Classic Tkinter GUI and scrollable Canvas bar chart
  reports/                 # Generated .txt and .csv reports
  backups/                 # Silent append-only activity_log.txt
  tests/
    __init__.py
    test_app.py            # Plain-Python PASS/FAIL verification script
  README.md
```

## How to Run

From inside the `text_analyzer` project folder:

- Run the desktop application:
  ```bash
  python main.py
  ```
- Run the test suite:
  ```bash
  python tests/test_app.py
  ```
