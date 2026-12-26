'''
Entry point for the Text Document Analyzer & Word Frequency Counter desktop app.
'''

import tkinter as tk
from screens.main_window import TextAnalyzerWindow
from services.file_service import ensure_directories
from services.history_db import HistoryDatabase


def main():
    '''Prepare folders and SQLite database, then start the Tkinter event loop.'''
    ensure_directories()
    db = HistoryDatabase()

    root = tk.Tk()
    TextAnalyzerWindow(root, db=db)
    root.mainloop()


if __name__ == '__main__':
    main()
