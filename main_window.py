'''
Main Tkinter desktop window for the Text Document Analyzer & Word Frequency Counter.
Uses only classic Tkinter widgets (no ttk) and keeps pack() and grid() in separate frames.
'''

import datetime as dt
import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText
import urllib.parse
import webbrowser
import constants
from services.analyzer_service import (
    analyze_text,
    compare_documents,
    format_summary,
    sort_word_counts,
    validate_top_n
)
from services.file_service import (
    load_combined_folder_document,
    load_document_from_file,
    log_activity
)
from services.history_db import HistoryDatabase
from services.report_service import (
    CsvReportWriter,
    export_comparison_report,
    export_history_report,
    export_report
)


class TextAnalyzerWindow:
    '''Builds and controls the main GUI window for text analysis.'''

    def __init__(self, root, db=None):
        '''Initialize window state, variables, database wrapper, and layout.'''
        self.root = root
        self.root.title(constants.APP_TITLE)
        self.root.geometry(constants.WINDOW_GEOMETRY)
        self.root.minsize(980, 680)
        self.root.configure(bg='#f4f6f9')

        # Application state stored on self instead of global variables
        if db is None:
            self.db = HistoryDatabase()
        else:
            self.db = db

        self.last_result = None
        self.last_comparison = None
        self.last_history_rows = None
        self.active_view = ''
        self.last_doc_label = 'Doc 1'

        # Keep PhotoImage references on self so Python does not garbage-collect them
        self.app_icon_photo = None
        self.logo_photo = None
        self._load_logo_images()

        # Tkinter control variables shared by Entry, Checkbutton, and Radiobutton widgets
        self.doc1_path_var = tk.StringVar()
        self.doc2_path_var = tk.StringVar()
        self.top_n_var = tk.StringVar(value=str(constants.DEFAULT_TOP_N))
        self.min_len_var = tk.StringVar(value=str(constants.DEFAULT_MIN_LENGTH))
        self.stop_words_var = tk.BooleanVar(value=True)
        self.sort_mode_var = tk.StringVar(value=constants.SORT_FREQUENCY)
        self.export_format_var = tk.StringVar(value=constants.EXPORT_TXT)
        self.delete_id_var = tk.StringVar()
        self.status_var = tk.StringVar(
            value='Ready. Browse a file, press Enter on a path, scan a folder, or paste text.'
        )

        self._build_layout()
        self._update_chart_title()
        self.draw_chart([], 0, reset_scroll=True)

    def _load_logo_images(self):
        '''Load optional logo and icon assets using standard Tkinter only.'''
        try:
            self.root.iconbitmap(constants.APP_ICON_ICO_PATH)
        except (tk.TclError, OSError):
            pass

        try:
            self.app_icon_photo = tk.PhotoImage(file=constants.APP_ICON_PATH)
            self.root.iconphoto(True, self.app_icon_photo)
        except (tk.TclError, OSError):
            self.app_icon_photo = None

        try:
            self.logo_photo = tk.PhotoImage(file=constants.LOGO_ICON_PATH)
        except (tk.TclError, OSError):
            self.logo_photo = None

    def _build_layout(self):
        '''Create all Frames strictly keeping one layout manager per container.'''
        # 1. Header frame (root and header use pack() only)
        header_frame = tk.Frame(self.root, bg='#1f3a5f', padx=14, pady=10)
        header_frame.pack(side=tk.TOP, fill=tk.X)

        if self.logo_photo is not None:
            logo_frame = tk.Frame(header_frame, bg='white', padx=2, pady=2)
            logo_frame.pack(side=tk.LEFT, padx=(0, 12))
            logo_label = tk.Label(logo_frame, image=self.logo_photo, bg='white', bd=0)
            logo_label.pack(side=tk.LEFT)

        title_box = tk.Frame(header_frame, bg='#1f3a5f')
        title_box.pack(side=tk.LEFT, fill=tk.X, expand=True)

        title_label = tk.Label(
            title_box,
            text=constants.APP_TITLE,
            font=('Arial', 15, 'bold'),
            fg='white',
            bg='#1f3a5f'
        )
        title_label.pack(side=tk.TOP, anchor='w')

        subtitle_label = tk.Label(
            title_box,
            text='Analyze plain-text files (.txt, .md, .csv, .log), compare two docs, export reports, and track history.',
            font=('Arial', 9),
            fg='#dce6f2',
            bg='#1f3a5f'
        )
        subtitle_label.pack(side=tk.TOP, anchor='w')

        header_buttons_frame = tk.Frame(header_frame, bg='#1f3a5f')
        header_buttons_frame.pack(side=tk.RIGHT, padx=(12, 0))

        for btn_text, btn_cmd in (
            ('Developers', self.open_developers_modal),
            ('About', self.open_about_modal),
            ('Feedback', self.open_feedback_modal)
        ):
            tk.Button(
                header_buttons_frame,
                text=btn_text,
                command=btn_cmd,
                bg='#2c4f7c',
                fg='white',
                activebackground='#3b669c',
                activeforeground='white',
                font=('Segoe UI', 9, 'bold'),
                relief=tk.FLAT,
                bd=0,
                padx=12,
                pady=6,
                cursor='hand2'
            ).pack(side=tk.LEFT, padx=4)

        # 2. Status bar (packed bottom with extra vertical padding so text is never clipped)
        status_frame = tk.Frame(self.root, bg='#e6eaf0', padx=10, pady=2)
        status_frame.pack(side=tk.BOTTOM, fill=tk.X)

        status_label = tk.Label(
            status_frame,
            textvariable=self.status_var,
            font=('Arial', 9),
            fg='#222222',
            bg='#e6eaf0',
            anchor='w'
        )
        status_label.pack(side=tk.BOTTOM, fill=tk.X, expand=True, pady=4)

        # 3. Main split container (pack() only)
        content_frame = tk.Frame(self.root, bg='#f4f6f9', padx=10, pady=8)
        content_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        left_panel = tk.Frame(content_frame, bg='#f4f6f9')
        left_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 6))

        right_panel = tk.Frame(content_frame, bg='#f4f6f9')
        right_panel.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(6, 0))

        self._build_left_panel(left_panel)
        self._build_right_panel(right_panel)

    def _build_left_panel(self, parent):
        '''Build document sources, analysis options, action buttons, and text paste areas.'''
        # Document Sources frame uses grid() only
        input_frame = tk.LabelFrame(
            parent,
            text='Document Sources',
            font=('Arial', 10, 'bold'),
            bg='#f4f6f9',
            padx=8,
            pady=6
        )
        input_frame.pack(side=tk.TOP, fill=tk.X, pady=(0, 6))
        input_frame.columnconfigure(1, weight=1)

        tk.Label(input_frame, text='Doc 1 Path:', bg='#f4f6f9').grid(
            row=0, column=0, sticky='w', padx=3, pady=3
        )
        doc1_entry = tk.Entry(input_frame, textvariable=self.doc1_path_var)
        doc1_entry.grid(row=0, column=1, sticky='ew', padx=3, pady=3)
        doc1_entry.bind('<Return>', self.on_doc1_path_enter)

        tk.Button(
            input_frame,
            text='Browse Doc 1',
            command=self.browse_doc1_file,
            width=12
        ).grid(row=0, column=2, padx=3, pady=3)

        tk.Button(
            input_frame,
            text='Scan Folder (Merge)',
            command=self.browse_folder_scan,
            width=18
        ).grid(row=0, column=3, padx=3, pady=3)

        tk.Label(input_frame, text='Doc 2 Path:', bg='#f4f6f9').grid(
            row=1, column=0, sticky='w', padx=3, pady=3
        )
        doc2_entry = tk.Entry(input_frame, textvariable=self.doc2_path_var)
        doc2_entry.grid(row=1, column=1, sticky='ew', padx=3, pady=3)
        doc2_entry.bind('<Return>', self.on_doc2_path_enter)

        tk.Button(
            input_frame,
            text='Browse Doc 2',
            command=self.browse_doc2_file,
            width=12
        ).grid(row=1, column=2, padx=3, pady=3)

        # Analysis Options frame uses grid() only
        options_frame = tk.LabelFrame(
            parent,
            text='Analysis Options',
            font=('Arial', 10, 'bold'),
            bg='#f4f6f9',
            padx=8,
            pady=6
        )
        options_frame.pack(side=tk.TOP, fill=tk.X, pady=(0, 6))

        top_n_hint = (
            '(' + str(constants.MIN_TOP_N) + '-' + str(constants.MAX_TOP_N) + ')'
        )
        tk.Label(options_frame, text='Top N Words:', bg='#f4f6f9').grid(
            row=0, column=0, sticky='w', padx=2, pady=3
        )
        top_n_box = tk.Frame(options_frame, bg='#f4f6f9')
        top_n_box.grid(row=0, column=1, sticky='w', padx=4, pady=3)
        top_n_entry = tk.Entry(top_n_box, textvariable=self.top_n_var, width=6)
        top_n_entry.pack(side=tk.LEFT)
        top_n_entry.bind('<Return>', self.on_top_n_enter)
        tk.Label(
            top_n_box,
            text=' ' + top_n_hint,
            font=('Arial', 8),
            fg='#475569',
            bg='#f4f6f9'
        ).pack(side=tk.LEFT)

        tk.Label(options_frame, text='Min Word Length:', bg='#f4f6f9').grid(
            row=0, column=2, sticky='e', padx=4, pady=3
        )
        tk.Entry(options_frame, textvariable=self.min_len_var, width=6).grid(
            row=0, column=3, sticky='w', padx=4, pady=3
        )

        tk.Checkbutton(
            options_frame,
            text='Ignore common stop words',
            variable=self.stop_words_var,
            bg='#f4f6f9'
        ).grid(row=1, column=0, columnspan=4, sticky='w', padx=2, pady=2)

        tk.Label(options_frame, text='Sort By:', bg='#f4f6f9').grid(
            row=2, column=0, sticky='w', padx=2, pady=2
        )
        tk.Radiobutton(
            options_frame,
            text='Highest Frequency',
            variable=self.sort_mode_var,
            value=constants.SORT_FREQUENCY,
            bg='#f4f6f9',
            command=self.refresh_sort_if_loaded
        ).grid(row=2, column=1, sticky='w', padx=4)
        tk.Radiobutton(
            options_frame,
            text='Alphabetical',
            variable=self.sort_mode_var,
            value=constants.SORT_ALPHA,
            bg='#f4f6f9',
            command=self.refresh_sort_if_loaded
        ).grid(row=2, column=2, sticky='w', padx=4)
        tk.Radiobutton(
            options_frame,
            text='Longest Word',
            variable=self.sort_mode_var,
            value=constants.SORT_LENGTH,
            bg='#f4f6f9',
            command=self.refresh_sort_if_loaded
        ).grid(row=2, column=3, sticky='w', padx=4)

        tk.Label(options_frame, text='Export As:', bg='#f4f6f9').grid(
            row=3, column=0, sticky='w', padx=2, pady=2
        )
        tk.Radiobutton(
            options_frame,
            text='TXT Report',
            variable=self.export_format_var,
            value=constants.EXPORT_TXT,
            bg='#f4f6f9'
        ).grid(row=3, column=1, sticky='w', padx=4)
        tk.Radiobutton(
            options_frame,
            text='CSV Report',
            variable=self.export_format_var,
            value=constants.EXPORT_CSV,
            bg='#f4f6f9'
        ).grid(row=3, column=2, sticky='w', padx=4)
        tk.Radiobutton(
            options_frame,
            text='Both',
            variable=self.export_format_var,
            value=constants.EXPORT_BOTH,
            bg='#f4f6f9'
        ).grid(row=3, column=3, sticky='w', padx=4)

        # Action row: 5 evenly spaced buttons using grid() only
        action_frame = tk.Frame(parent, bg='#f4f6f9', pady=4)
        action_frame.pack(side=tk.TOP, fill=tk.X, pady=(0, 6))
        for col in range(5):
            action_frame.columnconfigure(col, weight=1)

        tk.Button(
            action_frame,
            text='Analyze Doc 1',
            command=lambda: self.analyze_document(1),
            bg='#1f3a5f',
            fg='white',
            font=('Arial', 9, 'bold'),
            pady=5
        ).grid(row=0, column=0, sticky='ew', padx=2)

        tk.Button(
            action_frame,
            text='Analyze Doc 2',
            command=lambda: self.analyze_document(2),
            bg='#2a547e',
            fg='white',
            font=('Arial', 9, 'bold'),
            pady=5
        ).grid(row=0, column=1, sticky='ew', padx=2)

        tk.Button(
            action_frame,
            text='Compare Docs',
            command=self.run_comparison,
            bg='#2e6f40',
            fg='white',
            font=('Arial', 9, 'bold'),
            pady=5
        ).grid(row=0, column=2, sticky='ew', padx=2)

        tk.Button(
            action_frame,
            text='Export Output',
            command=self.export_current_output,
            pady=5
        ).grid(row=0, column=3, sticky='ew', padx=2)

        tk.Button(
            action_frame,
            text='Clear Inputs',
            command=self.clear_inputs,
            pady=5
        ).grid(row=0, column=4, sticky='ew', padx=2)

        # Direct pasted text area for Document 1 (pack() only)
        paste_doc1_frame = tk.LabelFrame(
            parent,
            text='Doc 1 Text (Paste or Loaded Preview)',
            font=('Arial', 10, 'bold'),
            bg='#f4f6f9',
            padx=6,
            pady=6
        )
        paste_doc1_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True, pady=(0, 6))

        doc1_scroll = tk.Scrollbar(paste_doc1_frame)
        doc1_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self.doc1_text = tk.Text(
            paste_doc1_frame,
            wrap=tk.WORD,
            height=9,
            font=('Consolas', 10),
            yscrollcommand=doc1_scroll.set
        )
        self.doc1_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        doc1_scroll.config(command=self.doc1_text.yview)

        # Direct pasted text area for Document 2 (pack() only)
        paste_doc2_frame = tk.LabelFrame(
            parent,
            text='Doc 2 Text (Optional \u2014 Paste or Loaded Preview)',
            font=('Arial', 10, 'bold'),
            bg='#f4f6f9',
            padx=6,
            pady=6
        )
        paste_doc2_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        doc2_scroll = tk.Scrollbar(paste_doc2_frame)
        doc2_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self.doc2_text = tk.Text(
            paste_doc2_frame,
            wrap=tk.WORD,
            height=7,
            font=('Consolas', 10),
            yscrollcommand=doc2_scroll.set
        )
        self.doc2_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        doc2_scroll.config(command=self.doc2_text.yview)

    def _build_right_panel(self, parent):
        '''Build summary metrics, taller scrollable Canvas chart, output box, and compact history row.'''
        # Summary box (pack() only)
        summary_frame = tk.LabelFrame(
            parent,
            text='Summary Metrics',
            font=('Arial', 10, 'bold'),
            bg='#f4f6f9',
            padx=8,
            pady=6
        )
        summary_frame.pack(side=tk.TOP, fill=tk.X, pady=(0, 6))

        self.summary_label = tk.Label(
            summary_frame,
            text='No analysis run yet.',
            font=('Consolas', 9),
            bg='#f4f6f9',
            fg='#1f2933',
            justify=tk.LEFT,
            anchor='w'
        )
        self.summary_label.pack(side=tk.LEFT, fill=tk.X, expand=True)

        # Scrollable Canvas bar chart frame (extra height from compact Saved History row)
        self.chart_frame = tk.LabelFrame(
            parent,
            text='Top N Word Frequency Chart',
            font=('Arial', 10, 'bold'),
            bg='#f4f6f9',
            padx=6,
            pady=6
        )
        self.chart_frame.pack(side=tk.TOP, fill=tk.X, pady=(0, 6))

        chart_scroll = tk.Scrollbar(self.chart_frame, orient=tk.VERTICAL)
        chart_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self.chart_canvas = tk.Canvas(
            self.chart_frame,
            width=480,
            height=265,
            bg='white',
            highlightthickness=1,
            highlightbackground='#cbd5e1',
            yscrollcommand=chart_scroll.set
        )
        self.chart_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        chart_scroll.config(command=self.chart_canvas.yview)

        self.chart_canvas.bind('<Configure>', self.on_chart_resize)
        self.chart_canvas.bind('<MouseWheel>', self.on_chart_mousewheel)

        # Output / Preview Text box with dynamic title (pack() only)
        self.output_frame = tk.LabelFrame(
            parent,
            text='Output \u2014 Doc 1 Analysis',
            font=('Arial', 10, 'bold'),
            bg='#f4f6f9',
            padx=6,
            pady=6
        )
        self.output_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True, pady=(0, 6))

        out_scroll = tk.Scrollbar(self.output_frame)
        out_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self.output_text = tk.Text(
            self.output_frame,
            wrap=tk.NONE,
            height=13,
            font=('Consolas', 9),
            bg='#ffffff',
            yscrollcommand=out_scroll.set
        )
        self.output_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        out_scroll.config(command=self.output_text.yview)

        # Compact single-row Saved History frame (grid() only)
        history_frame = tk.LabelFrame(
            parent,
            text='Saved History',
            font=('Arial', 10, 'bold'),
            bg='#f4f6f9',
            padx=8,
            pady=6
        )
        history_frame.pack(side=tk.TOP, fill=tk.X)
        history_frame.columnconfigure(0, weight=1)
        history_frame.columnconfigure(2, weight=1)
        history_frame.columnconfigure(3, weight=1)

        tk.Button(
            history_frame,
            text='View History',
            command=self.view_history
        ).grid(row=0, column=0, padx=3, pady=2, sticky='ew')

        tk.Label(history_frame, text='History ID:', bg='#f4f6f9').grid(
            row=0, column=1, padx=(8, 3), pady=2, sticky='e'
        )
        tk.Entry(history_frame, textvariable=self.delete_id_var, width=8).grid(
            row=0, column=2, padx=3, pady=2, sticky='ew'
        )
        tk.Button(
            history_frame,
            text='Delete History',
            command=self.delete_history_record
        ).grid(row=0, column=3, padx=3, pady=2, sticky='ew')

    def _update_chart_title(self):
        '''Update chart Frame title to match the selected sort mode.'''
        sort_mode = self.sort_mode_var.get()
        match sort_mode:
            case constants.SORT_ALPHA:
                title = 'Top N Ranked Words Chart (Alphabetical)'
            case constants.SORT_LENGTH:
                title = 'Top N Ranked Words Chart (Longest Word)'
            case constants.SORT_FREQUENCY:
                title = 'Top N Word Frequency Chart'
            case _:
                title = 'Top N Word Frequency Chart'
        self.chart_frame.config(text=title)

    def _set_output(self, content, title='Output \u2014 Doc 1 Analysis'):
        '''Replace output preview text and update the output Frame heading.'''
        self.output_frame.config(text=title)
        self.output_text.delete('1.0', tk.END)
        self.output_text.insert('1.0', content)

    def _read_top_n(self):
        '''Read and validate the Top N Words entry using the shared validator.'''
        return validate_top_n(
            self.top_n_var.get(),
            min_value=constants.MIN_TOP_N,
            max_value=constants.MAX_TOP_N
        )

    def _read_int_option(self, var, label, minimum, maximum=None):
        '''Parse and validate a general integer Entry field.'''
        raw = var.get().strip()
        try:
            value = int(raw)
        except ValueError:
            raise ValueError(label + ' must be a whole number.')

        if value < minimum:
            raise ValueError(label + ' must be at least ' + str(minimum) + '.')
        if maximum is not None and value > maximum:
            raise ValueError(label + ' must be at most ' + str(maximum) + '.')
        return value

    def _load_text_into_widget(self, widget, text):
        '''Put loaded text into one of the multi-line Text boxes.'''
        widget.delete('1.0', tk.END)
        widget.insert('1.0', text)

    def _log_silently(self, action, *details, **meta):
        '''Append to backups/activity_log.txt silently without interrupting the user.'''
        try:
            log_activity(action, *details, **meta)
        except IOError:
            pass

    def _load_doc_from_path(self, doc_number, path):
        '''Shared helper to load a file into Doc 1 or Doc 2 text box.'''
        cleaned = path.strip()
        if cleaned == '':
            messagebox.showinfo('Missing Path', 'Please enter or browse to a Doc ' + str(doc_number) + ' file path first.')
            return

        if doc_number == 1:
            text_widget = self.doc1_text
        else:
            text_widget = self.doc2_text

        try:
            doc = load_document_from_file(cleaned)
        except (FileNotFoundError, ValueError, TypeError, IOError, OSError) as error:
            messagebox.showinfo('Doc ' + str(doc_number) + ' Load Error', str(error))
            self.status_var.set('Failed to load Doc ' + str(doc_number) + ' file.')
            return

        self._load_text_into_widget(text_widget, doc.get_text())
        self.status_var.set(
            'Loaded Doc ' + str(doc_number) + ': "' + doc.title + '" ('
            + format(len(doc.get_text()), ',d') + ' chars).'
        )
        self._log_silently('LOAD_DOC' + str(doc_number), doc.title, path=cleaned, chars=len(doc.get_text()))

    def _read_doc_box_input(self, path_var, text_widget, fallback_title):
        '''
        Read text directly from the chosen Text widget and use its path Entry
        only as the source label when present.
        '''
        pasted = text_widget.get('1.0', tk.END).strip()
        if pasted == '':
            raise ValueError(
                'The ' + fallback_title + ' text box is empty. '
                + 'Paste text or load a file first.'
            )

        entered_path = path_var.get().strip()
        if entered_path != '':
            if entered_path.startswith('Folder:'):
                source_name = entered_path
            else:
                source_name = os.path.basename(entered_path)
        else:
            source_name = fallback_title

        return (source_name, pasted)

    def browse_doc1_file(self):
        '''Open a file dialog for Doc 1 and automatically load its contents.'''
        file_path = filedialog.askopenfilename(
            title='Select Doc 1',
            filetypes=[
                ('Supported Text Files', '*.txt *.md *.csv *.log'),
                ('All Files', '*.*')
            ]
        )
        if not file_path:
            return
        self.doc1_path_var.set(file_path)
        self._load_doc_from_path(1, file_path)

    def browse_doc2_file(self):
        '''Open a file dialog for Doc 2 and automatically load its contents.'''
        file_path = filedialog.askopenfilename(
            title='Select Doc 2',
            filetypes=[
                ('Supported Text Files', '*.txt *.md *.csv *.log'),
                ('All Files', '*.*')
            ]
        )
        if not file_path:
            return
        self.doc2_path_var.set(file_path)
        self._load_doc_from_path(2, file_path)

    def on_doc1_path_enter(self, _event):
        '''Load manually typed or pasted Doc 1 path when Enter is pressed.'''
        self._load_doc_from_path(1, self.doc1_path_var.get())

    def on_doc2_path_enter(self, _event):
        '''Load manually typed or pasted Doc 2 path when Enter is pressed.'''
        self._load_doc_from_path(2, self.doc2_path_var.get())

    def browse_folder_scan(self):
        '''Recursively scan a folder and merge all supported files into Doc 1.'''
        folder_path = filedialog.askdirectory(title='Select Folder to Merge into Doc 1')
        if not folder_path:
            return

        try:
            doc, loaded_files, skipped_files = load_combined_folder_document(folder_path)
        except (FileNotFoundError, ValueError, TypeError, IOError, OSError) as error:
            messagebox.showinfo('Folder Scan Error', str(error))
            self.status_var.set('Folder scan failed.')
            return

        self.doc1_path_var.set(doc.title)
        self._load_text_into_widget(self.doc1_text, doc.get_text())

        note = 'Merged ' + str(len(loaded_files)) + ' file(s) into Doc 1 from:\n' + folder_path
        if len(skipped_files) > 0:
            note += (
                '\n\nSkipped ' + str(len(skipped_files)) + ' file(s):\n- '
                + '\n- '.join(skipped_files)
            )
        self.status_var.set(
            'Merged ' + str(len(loaded_files)) + ' file(s) into Doc 1 from "' + folder_path + '".'
        )
        messagebox.showinfo('Folder Scan Complete', note)
        self._log_silently('SCAN_FOLDER', folder_path, merged=len(loaded_files), skipped=len(skipped_files))

    def on_top_n_enter(self, _event):
        '''Validate Top N and refresh results/chart when Enter is pressed.'''
        if self.last_result is None or self.active_view not in (
            constants.VIEW_ANALYSIS_DOC1,
            constants.VIEW_ANALYSIS_DOC2
        ):
            try:
                self._read_top_n()
            except ValueError as error:
                messagebox.showinfo('Invalid Top N Words', str(error))
            return
        self._display_result(self.last_result, doc_label=self.last_doc_label, reset_scroll=True)

    def on_chart_resize(self, _event):
        '''Redraw the Canvas bar chart when the window resizes.'''
        if self.last_result is None:
            self.draw_chart([], 0, reset_scroll=False)
            return

        try:
            top_n = self._read_top_n()
        except ValueError:
            top_n = constants.DEFAULT_TOP_N

        self.draw_chart(
            self.last_result.get_top_n(top_n),
            self.last_result.total_words,
            reset_scroll=False
        )

    def on_chart_mousewheel(self, event):
        '''Allow scrolling the bar chart vertically with the mouse wheel.'''
        if event.delta != 0:
            step = -1 if event.delta > 0 else 1
            self.chart_canvas.yview_scroll(step, 'units')

    def refresh_sort_if_loaded(self):
        '''Re-sort already analyzed words and update chart title immediately.'''
        self._update_chart_title()
        if self.last_result is None:
            return

        sort_mode = self.sort_mode_var.get()
        self.last_result.sort_mode = sort_mode
        self.last_result.ranked_words = sort_word_counts(
            self.last_result.word_counts,
            sort_mode=sort_mode
        )
        self._display_result(self.last_result, doc_label=self.last_doc_label, reset_scroll=True)
        self.status_var.set('Re-sorted ' + self.last_doc_label + ' results by: ' + sort_mode + '.')

    def analyze_document(self, doc_number):
        '''
        Shared DRY helper to analyze Doc 1 or Doc 2, update summary/chart/output,
        auto-save the record into SQLite, and log silently to backups/activity_log.txt.
        '''
        if doc_number == 1:
            path_var = self.doc1_path_var
            text_widget = self.doc1_text
            fallback_title = 'Pasted Doc 1'
            doc_label = 'Doc 1'
            view_key = constants.VIEW_ANALYSIS_DOC1
        else:
            path_var = self.doc2_path_var
            text_widget = self.doc2_text
            fallback_title = 'Pasted Doc 2'
            doc_label = 'Doc 2'
            view_key = constants.VIEW_ANALYSIS_DOC2

        try:
            top_n = self._read_top_n()
            min_length = self._read_int_option(self.min_len_var, 'Min Word Length', 1, 50)
            source_name, raw_text = self._read_doc_box_input(path_var, text_widget, fallback_title)
            result = analyze_text(
                raw_text,
                source_name=source_name,
                ignore_stop_words=self.stop_words_var.get(),
                min_length=min_length,
                sort_mode=self.sort_mode_var.get()
            )
        except (ValueError, TypeError) as error:
            messagebox.showinfo('Analysis Error', str(error))
            self.status_var.set(doc_label + ' analysis could not be completed.')
            return
        except Exception as error:
            messagebox.showinfo('Unexpected Error', 'Could not analyze text: ' + str(error))
            return

        # Automatically save completed analysis into SQLite history
        saved_id_note = ''
        try:
            saved_id = self.db.save_record(result, report_path='')
            saved_id_note = ' (Auto-saved ID #' + str(saved_id) + ')'
        except Exception:
            saved_id_note = ' (History auto-save failed)'

        self.last_result = result
        self.last_doc_label = doc_label
        self.active_view = view_key
        self._update_chart_title()
        self._display_result(result, doc_label=doc_label, top_n=top_n, reset_scroll=True)
        self.status_var.set(
            'Analyzed ' + doc_label + ' ("' + result.source_name + '"): '
            + format(result.total_words, ',d') + ' words, '
            + format(result.unique_words, ',d') + ' unique, '
            + format(result.sentence_count, ',d') + ' sentence(s).'
            + saved_id_note
        )
        self._log_silently(
            'ANALYZE_' + doc_label.replace(' ', '').upper(),
            result.source_name,
            words=result.total_words,
            unique=result.unique_words,
            sentences=result.sentence_count,
            sort=result.sort_mode
        )

    def _display_result(self, result, doc_label='Doc 1', top_n=None, reset_scroll=False):
        '''Render summary metrics, ranked word table, and scrollable Canvas bar chart.'''
        if top_n is None:
            try:
                top_n = self._read_top_n()
            except ValueError as error:
                messagebox.showinfo('Invalid Top N Words', str(error))
                return

        top_ratio = result.top_word_pct / 100.0
        summary_text = format_summary(
            'Source: ' + result.source_name + '  (' + result.timestamp + ')',
            total_characters=result.total_chars,
            analyzed_words=result.total_words,
            unique_words=result.unique_words,
            sentences=result.sentence_count,
            avg_word_length=result.avg_word_length,
            longest_word=result.longest_word,
            top_word=(
                result.top_word + ' (' + format(result.top_count, ',d')
                + ', ' + format(top_ratio, '.1%') + ')'
            )
        )
        self.summary_label.config(text=summary_text)

        top_items = result.get_top_n(top_n)
        lines = [
            (
                'RANKED WORD FREQUENCIES (Sort: ' + result.sort_mode
                + ', Showing ' + str(len(top_items))
                + ' of ' + format(result.unique_words, ',d') + ')'
            ),
            '-' * 56,
            format('Rank', '<6') + format('Word', '<24') + format('Count', '>10') + format('Share', '>12'),
            '-' * 56
        ]

        if len(top_items) == 0:
            lines.append('(No words matched your current filters.)')
        else:
            for rank, (word, count) in enumerate(top_items, start=1):
                try:
                    share = count / result.total_words
                except ZeroDivisionError:
                    share = 0.0
                lines.append(
                    format(rank, '<6d')
                    + format(word, '<24')
                    + format(count, '>10,d')
                    + format(share, '>12.1%')
                )

        self._set_output('\n'.join(lines), title='Output \u2014 ' + doc_label + ' Analysis')
        self._update_chart_title()
        self.draw_chart(top_items, result.total_words, reset_scroll=reset_scroll)

    def draw_chart(self, items, total_words, reset_scroll=False):
        '''Draw a scrollable horizontal bar chart with fixed readable row height.'''
        canvas = self.chart_canvas
        canvas.delete('all')

        width = canvas.winfo_width()
        visible_height = canvas.winfo_height()
        if width < 120:
            width = 480
        if visible_height < 120:
            visible_height = 265

        if len(items) == 0:
            canvas.create_text(
                width // 2,
                visible_height // 2,
                text='No word data to chart yet. Analyze Doc 1 or Doc 2 to view bars.',
                fill='#64748b',
                font=('Arial', 10)
            )
            canvas.configure(scrollregion=(0, 0, width, visible_height))
            if reset_scroll:
                canvas.yview_moveto(0)
            return

        left_pad = 120
        right_pad = 85
        top_pad = 14
        bottom_pad = 26
        row_step = 26
        bar_height = 17

        plot_width = max(width - left_pad - right_pad, 60)
        plot_height = len(items) * row_step
        total_height = top_pad + plot_height + bottom_pad

        # Find largest count safely so bars scale proportionally
        max_count = 0
        for _, count in items:
            if count > max_count:
                max_count = count
        if max_count == 0:
            max_count = 1

        # Draw baseline axes using create_line()
        axis_bottom = top_pad + plot_height
        canvas.create_line(left_pad, top_pad, left_pad, axis_bottom, fill='#334155', width=1)
        canvas.create_line(
            left_pad, axis_bottom, left_pad + plot_width, axis_bottom,
            fill='#334155', width=1
        )

        # Draw light vertical grid lines at 50% and 100%
        mid_x = left_pad + (plot_width / 2)
        end_x = left_pad + plot_width
        canvas.create_line(mid_x, top_pad, mid_x, axis_bottom, fill='#e2e8f0', dash=(2, 2))
        canvas.create_line(end_x, top_pad, end_x, axis_bottom, fill='#e2e8f0', dash=(2, 2))
        canvas.create_text(left_pad, axis_bottom + 12, text='0', fill='#475569', font=('Arial', 8))
        canvas.create_text(
            mid_x, axis_bottom + 12,
            text=str(round(max_count / 2, 1)), fill='#475569', font=('Arial', 8)
        )
        canvas.create_text(
            end_x, axis_bottom + 12,
            text=format(max_count, ',d'), fill='#475569', font=('Arial', 8)
        )

        # Draw one horizontal bar per word using create_rectangle() and create_text()
        for idx, (word, count) in enumerate(items):
            center_y = top_pad + (idx * row_step) + (row_step / 2)
            y1 = center_y - (bar_height / 2)
            y2 = center_y + (bar_height / 2)
            bar_len = (count / max_count) * plot_width
            x2 = left_pad + bar_len

            short_word = word
            if len(short_word) > 14:
                short_word = short_word[:13] + '.'

            canvas.create_text(
                left_pad - 6, center_y,
                text=short_word, anchor='e', fill='#1e293b', font=('Arial', 8)
            )
            bar_color = '#2b5f8f' if idx % 2 == 0 else '#4a89be'
            canvas.create_rectangle(
                left_pad, y1, x2, y2,
                fill=bar_color, outline='#1f3a5f'
            )

            try:
                pct = count / total_words
                label_text = format(count, ',d') + ' (' + format(pct, '.1%') + ')'
            except ZeroDivisionError:
                label_text = format(count, ',d')

            canvas.create_text(
                x2 + 5, center_y,
                text=label_text, anchor='w', fill='#0f172a', font=('Arial', 8)
            )

        # Update scrollable bounds and optionally return to the top row
        bbox = canvas.bbox('all')
        if bbox is not None:
            canvas.configure(scrollregion=(0, 0, max(bbox[2], width), max(bbox[3] + 8, total_height)))
        else:
            canvas.configure(scrollregion=(0, 0, width, max(total_height, visible_height)))

        if reset_scroll:
            canvas.yview_moveto(0)

    def run_comparison(self):
        '''Compare cleaned text from both Doc 1 and Doc 2 boxes using set operations.'''
        try:
            min_length = self._read_int_option(self.min_len_var, 'Min Word Length', 1, 50)
            name1, text1 = self._read_doc_box_input(self.doc1_path_var, self.doc1_text, 'Pasted Doc 1')
            name2, text2 = self._read_doc_box_input(self.doc2_path_var, self.doc2_text, 'Pasted Doc 2')
            comparison = compare_documents(
                text1,
                text2,
                ignore_stop_words=self.stop_words_var.get(),
                min_length=min_length
            )
        except (ValueError, TypeError) as error:
            messagebox.showinfo('Comparison Error', str(error))
            return

        def preview_words(words, limit=30):
            if len(words) == 0:
                return '(none)'
            shown = ', '.join(words[:limit])
            if len(words) > limit:
                shown += ' ... (+' + str(len(words) - limit) + ' more)'
            return shown

        lines = [
            'DOCUMENT SET COMPARISON',
            '=' * 56,
            'Doc 1: ' + name1 + ' (' + format(comparison['doc1_unique_count'], ',d') + ' unique words)',
            'Doc 2: ' + name2 + ' (' + format(comparison['doc2_unique_count'], ',d') + ' unique words)',
            'Jaccard Similarity (shared / union): ' + format(comparison['similarity'], '.1%'),
            '',
            'UNION (|): ' + format(len(comparison['union']), ',d') + ' words',
            '  ' + preview_words(comparison['union']),
            '',
            'INTERSECTION (& - shared): ' + format(len(comparison['intersection']), ',d') + ' words',
            '  ' + preview_words(comparison['intersection']),
            '',
            'DIFFERENCE (Doc 1 - Doc 2): ' + format(len(comparison['only_first']), ',d') + ' words',
            '  ' + preview_words(comparison['only_first']),
            '',
            'DIFFERENCE (Doc 2 - Doc 1): ' + format(len(comparison['only_second']), ',d') + ' words',
            '  ' + preview_words(comparison['only_second']),
            '',
            'SYMMETRIC DIFFERENCE (^ - in only one): ' + format(len(comparison['symmetric_diff']), ',d') + ' words',
            '  ' + preview_words(comparison['symmetric_diff'])
        ]

        self.last_comparison = (name1, name2, comparison)
        self.active_view = constants.VIEW_COMPARISON
        self._set_output('\n'.join(lines), title='Output \u2014 Comparison')
        self.status_var.set(
            'Compared "' + name1 + '" vs "' + name2
            + '" (Shared: ' + format(len(comparison['intersection']), ',d')
            + ', Similarity: ' + format(comparison['similarity'], '.1%') + ').'
        )
        self._log_silently(
            'COMPARE',
            name1 + ' vs ' + name2,
            shared=len(comparison['intersection']),
            union=len(comparison['union'])
        )

    def export_current_output(self):
        '''Export whichever view is currently displayed (analysis, comparison, or history).'''
        export_format = self.export_format_var.get()

        try:
            match self.active_view:
                case constants.VIEW_ANALYSIS_DOC1 | constants.VIEW_ANALYSIS_DOC2:
                    if self.last_result is None:
                        messagebox.showinfo('Nothing to Export', 'Run an analysis first.')
                        return
                    top_n = self._read_top_n()
                    saved_paths = export_report(
                        self.last_result,
                        export_format=export_format,
                        output_dir=constants.REPORTS_DIR,
                        top_n=top_n
                    )
                case constants.VIEW_COMPARISON:
                    if self.last_comparison is None:
                        messagebox.showinfo('Nothing to Export', 'Run "Compare Docs" first.')
                        return
                    name1, name2, comparison = self.last_comparison
                    saved_paths = export_comparison_report(
                        comparison,
                        name1,
                        name2,
                        export_format=export_format,
                        output_dir=constants.REPORTS_DIR
                    )
                case constants.VIEW_HISTORY:
                    displayed = self.output_text.get('1.0', tk.END).strip()
                    if displayed == '':
                        messagebox.showinfo('Nothing to Export', 'Click "View History" first.')
                        return
                    saved_paths = export_history_report(
                        displayed,
                        rows=self.last_history_rows,
                        export_format=export_format,
                        output_dir=constants.REPORTS_DIR
                    )
                case _:
                    messagebox.showinfo(
                        'Nothing to Export',
                        'Analyze Doc 1/Doc 2, compare documents, or view history before exporting.'
                    )
                    return
        except (ValueError, IOError, OSError) as error:
            messagebox.showinfo('Export Error', str(error))
            return

        joined_paths = '; '.join(saved_paths)
        messagebox.showinfo('Export Complete', 'Saved file(s):\n' + '\n'.join(saved_paths))
        self.status_var.set('Exported (' + self.active_view + '): ' + joined_paths)
        self._log_silently('EXPORT_OUTPUT', self.active_view, fmt=export_format, files=joined_paths)

    def view_history(self):
        '''Fetch and display recent SQLite analysis records in the output box.'''
        try:
            rows = self.db.get_recent_records(limit=30)
        except Exception as error:
            messagebox.showinfo('Database Error', 'Could not read history: ' + str(error))
            return

        lines = [
            'SAVED ANALYSIS HISTORY (SQLite)',
            '=' * 74
        ]
        if len(rows) == 0:
            lines.append('(No saved history records yet.)')
        else:
            lines.append(
                format('ID', '<5')
                + format('Date', '<20')
                + format('Source', '<20')
                + format('Words', '>7')
                + format('Unique', '>8')
                + '  Top Word'
            )
            lines.append('-' * 74)
            for row in rows:
                rec_id, rec_date, source, total_w, unique_w, top_w, top_c, rep_path = row
                short_src = source
                if len(short_src) > 18:
                    short_src = short_src[:17] + '.'
                lines.append(
                    format(rec_id, '<5d')
                    + format(rec_date, '<20')
                    + format(short_src, '<20')
                    + format(total_w, '>7,d')
                    + format(unique_w, '>8,d')
                    + '  ' + top_w + ' (' + format(top_c, ',d') + ')'
                )
                if rep_path != '':
                    lines.append('     Report: ' + rep_path)

        self.last_history_rows = rows
        self.active_view = constants.VIEW_HISTORY
        self._set_output('\n'.join(lines), title='Output \u2014 Saved History')
        self.status_var.set('Showing ' + str(len(rows)) + ' saved history record(s).')

    def delete_history_record(self):
        '''Delete only the matching SQLite history record by ID.'''
        raw_id = self.delete_id_var.get().strip()
        try:
            record_id = int(raw_id)
            if record_id <= 0:
                raise ValueError('ID must be a positive integer.')
        except ValueError:
            messagebox.showinfo('Invalid History ID', 'Please enter a valid positive numeric History ID.')
            return

        try:
            deleted = self.db.delete_record(record_id)
        except Exception as error:
            messagebox.showinfo('Database Error', 'Could not delete history: ' + str(error))
            return

        if deleted:
            self.delete_id_var.set('')
            messagebox.showinfo('History Deleted', 'Deleted saved history ID #' + str(record_id) + '.')
            self.view_history()
            self.status_var.set('Deleted saved history ID #' + str(record_id) + ' (activity log unchanged).')
        else:
            messagebox.showinfo('Not Found', 'No saved history found with ID #' + str(record_id) + '.')

    def clear_inputs(self):
        '''Clear paths, text boxes, summary, chart, and current view (keep saved history).'''
        self.doc1_path_var.set('')
        self.doc2_path_var.set('')
        self.delete_id_var.set('')
        self.top_n_var.set(str(constants.DEFAULT_TOP_N))
        self.min_len_var.set(str(constants.DEFAULT_MIN_LENGTH))
        self.last_result = None
        self.last_comparison = None
        self.last_history_rows = None
        self.active_view = ''
        self.last_doc_label = 'Doc 1'
        self.doc1_text.delete('1.0', tk.END)
        self.doc2_text.delete('1.0', tk.END)
        self._set_output('', title='Output \u2014 Doc 1 Analysis')
        self.summary_label.config(text='No analysis run yet.')
        self._update_chart_title()
        self.draw_chart([], 0, reset_scroll=True)
        self.status_var.set('Cleared inputs and previews (saved history kept).')

    def _create_centered_modal(self, title, width, height):
        '''Create a Toplevel modal centered over the main application window.'''
        modal = tk.Toplevel(self.root)
        modal.title(title)
        modal.configure(bg='#f4f6f9')

        try:
            modal.iconbitmap(constants.APP_ICON_ICO_PATH)
        except (tk.TclError, OSError):
            pass

        if self.app_icon_photo is not None:
            try:
                modal.iconphoto(False, self.app_icon_photo)
            except (tk.TclError, OSError):
                pass

        self.root.update_idletasks()
        root_x = self.root.winfo_rootx()
        root_y = self.root.winfo_rooty()
        root_w = self.root.winfo_width()
        root_h = self.root.winfo_height()
        if root_w < 100:
            root_w = constants.WINDOW_WIDTH
        if root_h < 100:
            root_h = constants.WINDOW_HEIGHT

        pos_x = max(root_x + (root_w - width) // 2, 0)
        pos_y = max(root_y + (root_h - height) // 2, 0)
        modal.geometry(str(width) + 'x' + str(height) + '+' + str(pos_x) + '+' + str(pos_y))
        modal.transient(self.root)
        modal.grab_set()
        modal.update_idletasks()
        return modal

    def _open_support_mailto(self):
        '''Open the default email client addressed to the team support email.'''
        webbrowser.open('mailto:' + constants.SUPPORT_EMAIL)

    def open_about_modal(self):
        '''Display the bilingual English & Amharic About modal.'''
        modal = self._create_centered_modal(
            'About \u2014 ' + constants.APP_TITLE,
            720,
            620
        )
        modal.minsize(600, 480)

        # Top header bar inside modal (pack() only)
        top_bar = tk.Frame(modal, bg='#1f3a5f', padx=16, pady=12)
        top_bar.pack(side=tk.TOP, fill=tk.X)

        tk.Label(
            top_bar,
            text=constants.APP_TITLE,
            font=('Segoe UI', 13, 'bold'),
            fg='white',
            bg='#1f3a5f',
            anchor='w'
        ).pack(side=tk.TOP, anchor='w')

        tk.Label(
            top_bar,
            text='\u12e8\u133d\u1211\u134d \u1230\u1290\u12f5 \u1270\u1295\u1273\u129d \u12a5\u1293 \u12e8\u1243\u120b\u1275 \u12f5\u130d\u130d\u121e\u123d \u1218\u1241\u1320\u122a\u12eb  |  ' + constants.APP_VERSION,
            font=('Ebrima', 10),
            fg='#dce6f2',
            bg='#1f3a5f',
            anchor='w'
        ).pack(side=tk.TOP, anchor='w', pady=(2, 0))

        # Bottom Close button bar (pack() only)
        bottom_bar = tk.Frame(modal, bg='#e6eaf0', padx=14, pady=8)
        bottom_bar.pack(side=tk.BOTTOM, fill=tk.X)

        tk.Button(
            bottom_bar,
            text='Close (\u12dd\u130b)',
            command=modal.destroy,
            bg='#1f3a5f',
            fg='white',
            activebackground='#2c4f7c',
            activeforeground='white',
            font=('Ebrima', 9, 'bold'),
            padx=18,
            pady=5,
            cursor='hand2'
        ).pack(side=tk.RIGHT)

        # Scrollable content area (Canvas + Scrollbar using pack() only)
        scroll_host = tk.Frame(modal, bg='#f4f6f9')
        scroll_host.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        about_scroll = tk.Scrollbar(scroll_host, orient=tk.VERTICAL)
        about_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        about_canvas = tk.Canvas(
            scroll_host,
            width=680,
            height=450,
            bg='#f4f6f9',
            highlightthickness=0,
            yscrollcommand=about_scroll.set
        )
        about_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        about_scroll.config(command=about_canvas.yview)

        body = tk.Frame(about_canvas, bg='#f4f6f9', padx=16, pady=12)
        window_id = about_canvas.create_window((0, 0), window=body, anchor='nw')

        def on_body_configure(_event):
            about_canvas.configure(scrollregion=about_canvas.bbox('all'))

        def on_canvas_configure(event):
            about_canvas.itemconfig(window_id, width=event.width)

        def on_modal_mousewheel(event):
            if event.delta != 0:
                step = -1 if event.delta > 0 else 1
                try:
                    about_canvas.yview_scroll(step, 'units')
                except tk.TclError:
                    pass

        body.bind('<Configure>', on_body_configure)
        about_canvas.bind('<Configure>', on_canvas_configure)
        modal.bind('<MouseWheel>', on_modal_mousewheel)

        # Card 1: App & Academic Course Info
        info_card = tk.Frame(
            body, bg='white', highlightbackground='#cbd5e1', highlightthickness=1, padx=14, pady=10
        )
        info_card.pack(side=tk.TOP, fill=tk.X, pady=(0, 10))

        info_rows = [
            ('App Title:', constants.APP_TITLE + ' (\u12e8\u133d\u1211\u134d \u1230\u1290\u12f5 \u1270\u1295\u1273\u129d \u12a5\u1293 \u12e8\u1243\u120b\u1275 \u12f5\u130d\u130d\u121e\u123d \u1218\u1241\u1320\u122a\u12eb)'),
            ('Version:', constants.APP_VERSION),
            ('Institution:', 'Debre Berhan University (\u12f0\u1265\u1228 \u1265\u122d\u1203\u1295 \u12e9\u1292\u1268\u122d\u1232\u1272)'),
            ('College / Department:', 'College of Computing, Department of Information Technology (IT)'),
            ('Course:', 'Computer Programming II \u2014 ITec2041 (Python)')
        ]
        for label_text, value_text in info_rows:
            row_frame = tk.Frame(info_card, bg='white')
            row_frame.pack(side=tk.TOP, fill=tk.X, pady=2)
            tk.Label(
                row_frame,
                text=label_text,
                font=('Segoe UI', 9, 'bold'),
                fg='#1f3a5f',
                bg='white',
                width=20,
                anchor='w'
            ).pack(side=tk.LEFT, anchor='n')
            tk.Label(
                row_frame,
                text=value_text,
                font=('Ebrima', 9),
                fg='#1e293b',
                bg='white',
                wraplength=460,
                justify=tk.LEFT,
                anchor='w'
            ).pack(side=tk.LEFT, fill=tk.X, expand=True)

        # Card 2: English Overview & Key Features
        en_card = tk.Frame(
            body, bg='white', highlightbackground='#cbd5e1', highlightthickness=1, padx=14, pady=10
        )
        en_card.pack(side=tk.TOP, fill=tk.X, pady=(0, 10))

        tk.Label(
            en_card,
            text='Application Overview (English)',
            font=('Segoe UI', 10, 'bold'),
            fg='#1f3a5f',
            bg='white',
            anchor='w'
        ).pack(side=tk.TOP, anchor='w', pady=(0, 4))

        tk.Label(
            en_card,
            text=(
                'Text Document Analyzer & Word Frequency Counter is a Python desktop application '
                'developed for the Computer Programming II (ITec2041) course at Debre Berhan '
                'University. It fully supports analyzing both English and Amharic (UTF-8) text documents.'
            ),
            font=('Segoe UI', 9),
            fg='#1e293b',
            bg='white',
            wraplength=630,
            justify=tk.LEFT,
            anchor='w'
        ).pack(side=tk.TOP, anchor='w', pady=(0, 6))

        tk.Label(
            en_card,
            text='Key Features:',
            font=('Segoe UI', 9, 'bold'),
            fg='#0f172a',
            bg='white',
            anchor='w'
        ).pack(side=tk.TOP, anchor='w', pady=(0, 2))

        en_features = [
            ('Bilingual Text Support:', 'Seamlessly reads, parses, and counts both Amharic (\u12a0\u121b\u122d\u129b) and English text.'),
            ('Multi-Format & Folder Scanning:', 'Load .txt, .md, .csv, and .log files or merge an entire folder of documents.'),
            ('Smart Word Filtering:', 'Customize Top N word counts, set minimum word lengths, ignore common stop words, and sort by frequency, alphabetically, or longest word.'),
            ('Visual Bar Charts & Comparison:', 'Generate Top N word frequency bar charts and compare two documents side by side.'),
            ('Report Exporting & History:', 'Export results to .txt or .csv reports and manage past analyses via local history tracking.')
        ]
        for feat_title, feat_desc in en_features:
            tk.Label(
                en_card,
                text='\u2022 ' + feat_title + ' ' + feat_desc,
                font=('Ebrima', 9),
                fg='#334155',
                bg='white',
                wraplength=620,
                justify=tk.LEFT,
                anchor='w'
            ).pack(side=tk.TOP, anchor='w', padx=(6, 0), pady=2)

        # Card 3: Amharic Overview & Key Features
        am_card = tk.Frame(
            body, bg='white', highlightbackground='#cbd5e1', highlightthickness=1, padx=14, pady=10
        )
        am_card.pack(side=tk.TOP, fill=tk.X)

        tk.Label(
            am_card,
            text='\u1235\u1208 \u1218\u1270\u130d\u1260\u122a\u12eb\u12cd (Amharic Overview)',
            font=('Ebrima', 10, 'bold'),
            fg='#1f3a5f',
            bg='white',
            anchor='w'
        ).pack(side=tk.TOP, anchor='w', pady=(0, 4))

        tk.Label(
            am_card,
            text=(
                '\u12ed\u1205 \u12e8\u133d\u1211\u134d \u1230\u1290\u12f5 \u1270\u1295\u1273\u129d \u12a5\u1293 \u12e8\u1243\u120b\u1275 \u12f5\u130d\u130d\u121e\u123d \u1218\u1241\u1320\u122a\u12eb \u1218\u1270\u130d\u1260\u122a\u12eb '
                '\u1260\u12f0\u1265\u1228 \u1265\u122d\u1203\u1295 \u12e9\u1292\u1268\u122d\u1232\u1272\u1363 \u12ae\u121d\u1352\u12cd\u1272\u1295\u130d \u12ae\u120c\u1305\u1363 '
                '\u12e8\u12a2\u1295\u134e\u122d\u121c\u123d\u1295 \u1274\u12ad\u1296\u120e\u1302 (IT) \u1275\u121d\u1205\u122d\u1275 \u12ad\u134d\u120d '
                '\u1208\u12ae\u121d\u1352\u12cd\u1270\u122d \u1355\u122e\u130d\u122b\u121a\u1295\u130d II (ITec2041 - Python) \u12ae\u122d\u1235 \u12e8\u1270\u12d8\u130b\u1300 \u1290\u12cd\u1362 '
                '\u1218\u1270\u130d\u1260\u122a\u12eb\u12cd \u12e8\u12a0\u121b\u122d\u129b \u12a5\u1293 \u12e8\u12a5\u1295\u130d\u120a\u12dd\u129b \u133d\u1211\u134e\u127d\u1295 \u1260\u1219\u1209 \u12a0\u1245\u121d \u1218\u1240\u1260\u120d\u1293 \u1218\u1270\u1295\u1270\u1295 \u12ed\u127d\u120b\u120d\u1362'
            ),
            font=('Ebrima', 9),
            fg='#1e293b',
            bg='white',
            wraplength=630,
            justify=tk.LEFT,
            anchor='w'
        ).pack(side=tk.TOP, anchor='w', pady=(0, 6))

        tk.Label(
            am_card,
            text='\u12cb\u1293 \u12cb\u1293 \u12a0\u1308\u120d\u130d\u120e\u1276\u127d (Key Features):',
            font=('Ebrima', 9, 'bold'),
            fg='#0f172a',
            bg='white',
            anchor='w'
        ).pack(side=tk.TOP, anchor='w', pady=(0, 2))

        am_features = [
            ('\u12e8\u12a0\u121b\u122d\u129b \u12a5\u1293 \u12e8\u12a5\u1295\u130d\u120a\u12dd\u129b \u12f5\u130b\u134d:', '\u12e8\u12a0\u121b\u122d\u129b (UTF-8) \u12a5\u1293 \u12e8\u12a5\u1295\u130d\u120a\u12dd\u129b \u133d\u1211\u134e\u127d\u1295 \u1260\u1240\u1325\u1273 \u1260\u1218\u1240\u1260\u120d \u12e8\u1243\u120b\u1275 \u12f5\u130d\u130d\u121e\u123d\u1295 \u12ed\u1246\u1325\u122b\u120d\u1362'),
            ('\u12e8\u1270\u1208\u12eb\u12e9 \u134b\u12ed\u120e\u127d\u1295 \u1218\u1270\u1295\u1270\u1295:', '.txt, .md, .csv, \u12a5\u1293 .log \u134b\u12ed\u120e\u127d\u1295 \u12c8\u12ed\u121d \u1219\u1209 \u134e\u120d\u12f0\u122d \u1260\u121b\u1323\u1218\u122d \u12ed\u1270\u1290\u1275\u1293\u120d\u1362'),
            ('\u12e8\u1243\u120b\u1275 \u121b\u1323\u122a\u12eb \u12a5\u1293 \u12f0\u1228\u1303 \u12a0\u1230\u1323\u1325:', '\u12a8\u134d\u1270\u129b \u12f5\u130d\u130d\u121e\u123d \u12eb\u120b\u1278\u12cd\u1295 \u1243\u120b\u1275 (Top N)\u1363 \u12e8\u1243\u120b\u1275 \u122d\u12dd\u1218\u1275 \u12a5\u1293 \u1245\u12f0\u121d \u1270\u12a8\u1270\u120d \u12eb\u1235\u1270\u12ab\u12ad\u120b\u120d\u1362'),
            ('\u12e8\u1201\u1208\u1275 \u1230\u1290\u12f6\u127d \u1295\u133d\u133d\u122d \u12a5\u1293 \u130d\u122b\u134d:', '\u12e8\u1243\u120b\u1275 \u12f5\u130d\u130d\u121e\u123d\u1295 \u1260\u1263\u122d \u130d\u122b\u134d (Bar Chart) \u12eb\u1233\u12eb\u120d\u1364 \u1201\u1208\u1275 \u1230\u1290\u12f6\u127d\u1295\u121d \u12eb\u1290\u133b\u133d\u122b\u120d\u1362'),
            ('\u122a\u1356\u122d\u1275 \u121b\u12cd\u1323\u1275 \u12a5\u1293 \u1273\u122a\u12ad \u1218\u12eb\u12dd:', '\u12cd\u1324\u1276\u127d\u1295 \u1260 .txt \u12c8\u12ed\u121d .csv \u12eb\u1235\u1240\u121d\u1323\u120d \u12a5\u1295\u12f2\u1201\u121d \u12e8\u1270\u1270\u1290\u1270\u1291 \u1273\u122a\u12ae\u127d\u1295 \u1218\u120d\u1236 \u12eb\u1233\u12eb\u120d\u1362')
        ]
        for feat_title, feat_desc in am_features:
            tk.Label(
                am_card,
                text='\u2022 ' + feat_title + ' ' + feat_desc,
                font=('Ebrima', 9),
                fg='#334155',
                bg='white',
                wraplength=620,
                justify=tk.LEFT,
                anchor='w'
            ).pack(side=tk.TOP, anchor='w', padx=(6, 0), pady=2)

    def open_developers_modal(self):
        '''Display the Development Team card modal.'''
        modal = self._create_centered_modal('Developers \u2014 Development Team', 580, 515)
        modal.resizable(False, False)

        # Top header bar inside modal (pack() only)
        top_bar = tk.Frame(modal, bg='#1f3a5f', padx=16, pady=12)
        top_bar.pack(side=tk.TOP, fill=tk.X)

        tk.Label(
            top_bar,
            text='Development Team',
            font=('Segoe UI', 13, 'bold'),
            fg='white',
            bg='#1f3a5f',
            anchor='w'
        ).pack(side=tk.TOP, anchor='w')

        tk.Label(
            top_bar,
            text='Debre Berhan University \u2014 College of Computing, Dept. of IT (ITec2041)',
            font=('Segoe UI', 9),
            fg='#dce6f2',
            bg='#1f3a5f',
            anchor='w'
        ).pack(side=tk.TOP, anchor='w', pady=(2, 0))

        # Bottom Close button bar (pack() only)
        bottom_bar = tk.Frame(modal, bg='#e6eaf0', padx=14, pady=8)
        bottom_bar.pack(side=tk.BOTTOM, fill=tk.X)

        tk.Button(
            bottom_bar,
            text='Close',
            command=modal.destroy,
            bg='#1f3a5f',
            fg='white',
            activebackground='#2c4f7c',
            activeforeground='white',
            font=('Segoe UI', 9, 'bold'),
            padx=18,
            pady=5,
            cursor='hand2'
        ).pack(side=tk.RIGHT)

        # Main card body (pack() only)
        body = tk.Frame(modal, bg='#f4f6f9', padx=16, pady=14)
        body.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        card = tk.Frame(
            body, bg='white', highlightbackground='#cbd5e1', highlightthickness=1, padx=16, pady=14
        )
        card.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        tk.Label(
            card,
            text='Debre Berhan University \u2014 College of Computing, Dept. of IT (ITec2041)',
            font=('Segoe UI', 9, 'bold'),
            fg='#1f3a5f',
            bg='white',
            anchor='w'
        ).pack(side=tk.TOP, anchor='w', pady=(0, 6))

        tk.Label(
            card,
            text=(
                'Built with precision and passion by our software engineering team at Debre Berhan '
                'University. Our goal is to make English and Amharic text analysis, document '
                'comparison, and frequency reporting fast, intuitive, and reliable for students, '
                'researchers, and professionals.'
            ),
            font=('Segoe UI', 9),
            fg='#334155',
            bg='white',
            wraplength=490,
            justify=tk.LEFT,
            anchor='w'
        ).pack(side=tk.TOP, anchor='w', pady=(0, 12))

        tk.Label(
            card,
            text='Team Members:',
            font=('Segoe UI', 10, 'bold'),
            fg='#0f172a',
            bg='white',
            anchor='w'
        ).pack(side=tk.TOP, anchor='w', pady=(0, 4))

        members = (
            'Samrawit Yitagesu',
            'Sebrina Giyon',
            'Alemseged Zikarge',
            'Hana Tesfaye',
            'Mikrekal Gebremaryam'
        )
        for index, member_name in enumerate(members, start=1):
            tk.Label(
                card,
                text=str(index) + '.  ' + member_name,
                font=('Segoe UI', 10),
                fg='#1e293b',
                bg='white',
                anchor='w'
            ).pack(side=tk.TOP, anchor='w', padx=(10, 0), pady=2)

        contact_row = tk.Frame(card, bg='white')
        contact_row.pack(side=tk.TOP, fill=tk.X, pady=(14, 0))

        tk.Label(
            contact_row,
            text='Team Contact:',
            font=('Segoe UI', 9, 'bold'),
            fg='#1f3a5f',
            bg='white'
        ).pack(side=tk.LEFT)

        contact_link = tk.Label(
            contact_row,
            text=constants.SUPPORT_EMAIL,
            font=('Segoe UI', 9, 'underline'),
            fg='#1d4ed8',
            bg='white',
            cursor='hand2'
        )
        contact_link.pack(side=tk.LEFT, padx=(6, 0))
        contact_link.bind('<Button-1>', lambda _event: self._open_support_mailto())

    @staticmethod
    def build_feedback_mailto_url(name, category, rating, comment):
        '''Build a URL-encoded mailto: link for sending feedback via email.'''
        cleaned_name = name.strip() if name.strip() != '' else 'Anonymous'
        subject = 'Text Document Analyzer Feedback [' + category + ']'
        body = (
            'Category: ' + category + '\n'
            + 'Rating: ' + rating + '\n'
            + 'Name: ' + cleaned_name + '\n\n'
            + 'Comment:\n' + comment.strip()
        )
        encoded_subject = urllib.parse.quote(subject)
        encoded_body = urllib.parse.quote(body)
        return (
            'mailto:' + constants.SUPPORT_EMAIL
            + '?subject=' + encoded_subject
            + '&body=' + encoded_body
        )

    @staticmethod
    def save_feedback_to_csv(name, category, rating, comment, file_path=constants.FEEDBACK_PATH):
        '''Save user feedback as a UTF-8 CSV row using manual CSV field escaping.'''
        parent_dir = os.path.dirname(file_path)
        if parent_dir != '':
            os.makedirs(parent_dir, exist_ok=True)

        timestamp = dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        cleaned_name = name.strip() if name.strip() != '' else 'Anonymous'
        file_exists = os.path.exists(file_path) and os.path.getsize(file_path) > 0

        fields = [
            CsvReportWriter.escape_csv_field(timestamp),
            CsvReportWriter.escape_csv_field(cleaned_name),
            CsvReportWriter.escape_csv_field(category),
            CsvReportWriter.escape_csv_field(rating),
            CsvReportWriter.escape_csv_field(comment.strip())
        ]
        row_line = ','.join(fields) + '\n'

        try:
            with open(file_path, 'a', encoding='utf-8') as f:
                if not file_exists:
                    f.write('timestamp,name,category,rating,comment\n')
                f.write(row_line)
        except (IOError, OSError) as error:
            raise IOError('Could not save feedback: ' + str(error))

        return file_path

    def open_feedback_modal(self):
        '''Display the Feedback modal with local UTF-8 CSV save and mailto email launch.'''
        modal = self._create_centered_modal('Feedback \u2014 ' + constants.APP_TITLE, 600, 555)
        modal.resizable(False, False)

        # Top header bar inside modal (pack() only)
        top_bar = tk.Frame(modal, bg='#1f3a5f', padx=16, pady=12)
        top_bar.pack(side=tk.TOP, fill=tk.X)

        tk.Label(
            top_bar,
            text='Share Your Feedback',
            font=('Segoe UI', 13, 'bold'),
            fg='white',
            bg='#1f3a5f',
            anchor='w'
        ).pack(side=tk.TOP, anchor='w')

        tk.Label(
            top_bar,
            text=constants.APP_TITLE + ' (' + constants.APP_VERSION + ')',
            font=('Segoe UI', 9),
            fg='#dce6f2',
            bg='#1f3a5f',
            anchor='w'
        ).pack(side=tk.TOP, anchor='w', pady=(2, 0))

        # Bottom action buttons bar (pack() only)
        bottom_bar = tk.Frame(modal, bg='#e6eaf0', padx=14, pady=10)
        bottom_bar.pack(side=tk.BOTTOM, fill=tk.X)

        # Main form container (pack() only)
        body = tk.Frame(modal, bg='#f4f6f9', padx=16, pady=12)
        body.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        intro_card = tk.Frame(
            body, bg='#eef4fb', highlightbackground='#bfdbfe', highlightthickness=1, padx=12, pady=10
        )
        intro_card.pack(side=tk.TOP, fill=tk.X, pady=(0, 10))

        tk.Label(
            intro_card,
            text=(
                'We value your experience! Please share your thoughts, report an issue, or '
                'suggest new features to help us improve the Text Document Analyzer. You can '
                'save your feedback locally or send it directly to our development team at '
                + constants.SUPPORT_EMAIL + '.'
            ),
            font=('Segoe UI', 9),
            fg='#1e293b',
            bg='#eef4fb',
            wraplength=516,
            justify=tk.LEFT,
            anchor='w'
        ).pack(side=tk.TOP, anchor='w')

        # Form inputs Frame (grid() strictly inside form_frame)
        form_frame = tk.Frame(
            body, bg='white', highlightbackground='#cbd5e1', highlightthickness=1, padx=14, pady=12
        )
        form_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        form_frame.columnconfigure(1, weight=1)

        name_var = tk.StringVar()
        category_var = tk.StringVar(value='Bug Report')
        rating_var = tk.StringVar(value='5 - Excellent')

        tk.Label(
            form_frame, text='Name (Optional):', font=('Segoe UI', 9, 'bold'), bg='white', fg='#1e293b'
        ).grid(row=0, column=0, sticky='w', padx=(0, 10), pady=5)
        name_entry = tk.Entry(form_frame, textvariable=name_var, font=('Ebrima', 9))
        name_entry.grid(row=0, column=1, sticky='ew', pady=5)

        tk.Label(
            form_frame, text='Category:', font=('Segoe UI', 9, 'bold'), bg='white', fg='#1e293b'
        ).grid(row=1, column=0, sticky='w', padx=(0, 10), pady=5)
        category_combo = ttk.Combobox(
            form_frame,
            textvariable=category_var,
            values=('Bug Report', 'Feature Request', 'General Comment'),
            state='readonly',
            font=('Segoe UI', 9)
        )
        category_combo.grid(row=1, column=1, sticky='ew', pady=5)

        tk.Label(
            form_frame, text='Rating:', font=('Segoe UI', 9, 'bold'), bg='white', fg='#1e293b'
        ).grid(row=2, column=0, sticky='w', padx=(0, 10), pady=5)
        rating_combo = ttk.Combobox(
            form_frame,
            textvariable=rating_var,
            values=('5 - Excellent', '4 - Good', '3 - Average', '2 - Fair', '1 - Poor'),
            state='readonly',
            font=('Segoe UI', 9)
        )
        rating_combo.grid(row=2, column=1, sticky='ew', pady=5)

        tk.Label(
            form_frame, text='Comment (Required):', font=('Segoe UI', 9, 'bold'), bg='white', fg='#1e293b'
        ).grid(row=3, column=0, sticky='nw', padx=(0, 10), pady=(6, 0))
        comment_box = ScrolledText(
            form_frame,
            wrap=tk.WORD,
            width=44,
            height=6,
            font=('Ebrima', 10)
        )
        comment_box.grid(row=3, column=1, sticky='nsew', pady=(6, 0))
        form_frame.rowconfigure(3, weight=1)

        # Direct Support & Feedback Email row (pack() only)
        email_row = tk.Frame(body, bg='#f4f6f9')
        email_row.pack(side=tk.TOP, fill=tk.X, pady=(8, 0))

        tk.Label(
            email_row,
            text='Direct Support & Feedback Email:',
            font=('Segoe UI', 9, 'bold'),
            fg='#334155',
            bg='#f4f6f9'
        ).pack(side=tk.LEFT)

        email_link = tk.Label(
            email_row,
            text=constants.SUPPORT_EMAIL,
            font=('Segoe UI', 9, 'underline'),
            fg='#1d4ed8',
            bg='#f4f6f9',
            cursor='hand2'
        )
        email_link.pack(side=tk.LEFT, padx=(6, 0))
        email_link.bind('<Button-1>', lambda _event: self._open_support_mailto())

        def on_save_feedback():
            comment = comment_box.get('1.0', tk.END).strip()
            if comment == '':
                messagebox.showinfo(
                    'Comment Required',
                    'Please enter your comment before saving feedback.',
                    parent=modal
                )
                return

            name = name_var.get()
            category = category_var.get()
            rating = rating_var.get()

            try:
                saved_path = self.save_feedback_to_csv(name, category, rating, comment)
            except IOError as error:
                messagebox.showinfo('Save Error', str(error), parent=modal)
                return

            self._log_silently('SAVE_FEEDBACK', category, rating=rating, file=saved_path)
            self.status_var.set('Feedback saved to: ' + saved_path)
            messagebox.showinfo(
                'Feedback Saved',
                'Thank you for helping us improve!',
                parent=modal
            )
            modal.destroy()

        def on_send_email():
            comment = comment_box.get('1.0', tk.END).strip()
            if comment == '':
                messagebox.showinfo(
                    'Comment Required',
                    'Please enter your comment before sending via email.',
                    parent=modal
                )
                return

            mailto_url = self.build_feedback_mailto_url(
                name_var.get(),
                category_var.get(),
                rating_var.get(),
                comment
            )
            webbrowser.open(mailto_url)
            self._log_silently('EMAIL_FEEDBACK', category_var.get(), rating=rating_var.get())
            self.status_var.set('Opened email client for feedback to ' + constants.SUPPORT_EMAIL + '.')

        tk.Button(
            bottom_bar,
            text='Cancel',
            command=modal.destroy,
            font=('Segoe UI', 9),
            padx=14,
            pady=5,
            cursor='hand2'
        ).pack(side=tk.RIGHT, padx=(6, 0))

        tk.Button(
            bottom_bar,
            text='Send via Email',
            command=on_send_email,
            bg='#2e6f40',
            fg='white',
            activebackground='#245833',
            activeforeground='white',
            font=('Segoe UI', 9, 'bold'),
            padx=14,
            pady=5,
            cursor='hand2'
        ).pack(side=tk.RIGHT, padx=(6, 0))

        tk.Button(
            bottom_bar,
            text='Save Feedback',
            command=on_save_feedback,
            bg='#1f3a5f',
            fg='white',
            activebackground='#2c4f7c',
            activeforeground='white',
            font=('Segoe UI', 9, 'bold'),
            padx=14,
            pady=5,
            cursor='hand2'
        ).pack(side=tk.RIGHT)
