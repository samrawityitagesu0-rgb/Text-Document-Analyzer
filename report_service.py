'''
Report generation service demonstrating inheritance and polymorphism.
Writes TXT and CSV files directly without importing the csv or json modules.
'''

import datetime as dt
import os
import constants


def _make_safe_filename(name):
    '''Turn a source title into a simple filename-safe string without regex.'''
    safe_chars = []
    for ch in str(name):
        if ch.isalnum() or ch in ('-', '_'):
            safe_chars.append(ch)
        elif ch in (' ', '.'):
            safe_chars.append('_')
    cleaned = ''.join(safe_chars).strip('_')
    if cleaned == '':
        return 'report'
    return cleaned[:40]


class ReportWriter:
    '''Base class defining a shared interface for exporting analysis reports.'''

    def __init__(self, format_name, extension):
        '''Store the report format label and file extension.'''
        self.format_name = format_name
        self.extension = extension

    def build_header_lines(self, result):
        '''Build common summary metadata lines reused by subclasses.'''
        top_ratio = result.top_word_pct / 100.0
        return [
            'Source: ' + result.source_name,
            'Date: ' + result.timestamp,
            'Total Characters: ' + format(result.total_chars, ',d'),
            'Total Analyzed Words: ' + format(result.total_words, ',d'),
            'Unique Words: ' + format(result.unique_words, ',d'),
            'Sentence Count: ' + format(result.sentence_count, ',d'),
            'Average Word Length: ' + format(result.avg_word_length, '.2f'),
            'Longest Word: ' + result.longest_word,
            (
                'Top Word: ' + result.top_word
                + ' (' + format(result.top_count, ',d')
                + ', ' + format(top_ratio, '.1%') + ')'
            ),
            'Sort Mode: ' + result.sort_mode,
            'Ignore Stop Words: ' + str(result.ignore_stop_words),
            'Minimum Word Length: ' + str(result.min_length)
        ]

    def write_report(self, result, file_path, top_n=constants.DEFAULT_TOP_N):
        '''Write an analysis report to file_path (implemented by subclasses).'''
        raise NotImplementedError('Subclasses must implement write_report().')


class TxtReportWriter(ReportWriter):
    '''Writes formatted plain-text (.txt) analysis reports.'''

    def __init__(self):
        '''Initialize TXT writer metadata using super().'''
        super().__init__('TXT', '.txt')

    def write_report(self, result, file_path, top_n=constants.DEFAULT_TOP_N):
        '''Export analysis summary and ranked word frequencies as plain text.'''
        parent_dir = os.path.dirname(file_path)
        if parent_dir != '':
            os.makedirs(parent_dir, exist_ok=True)

        title_line = 'TEXT DOCUMENT ANALYSIS REPORT\n' + ('=' * 48) + '\n'
        header_lines = []
        for line in self.build_header_lines(result):
            header_lines.append(line + '\n')

        top_items = result.get_top_n(top_n)
        table_lines = [
            '\n',
            'TOP ' + str(len(top_items)) + ' RANKED WORDS\n',
            '-' * 48 + '\n',
            format('Rank', '<6') + format('Word', '<22') + format('Count', '>8') + format('Share', '>10') + '\n',
            '-' * 48 + '\n'
        ]

        if len(top_items) == 0:
            table_lines.append('(No words available to report.)\n')
        else:
            for rank, (word, count) in enumerate(top_items, start=1):
                try:
                    share = count / result.total_words
                except ZeroDivisionError:
                    share = 0.0
                row = (
                    format(rank, '<6d')
                    + format(word, '<22')
                    + format(count, '>8,d')
                    + format(share, '>10.1%')
                    + '\n'
                )
                table_lines.append(row)

        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(title_line)
                f.writelines(header_lines)
                f.writelines(table_lines)
        except (IOError, OSError) as error:
            raise IOError('Failed to write TXT report: ' + str(error))

        return file_path


class CsvReportWriter(ReportWriter):
    '''Writes comma-separated (.csv) reports manually without the csv module.'''

    def __init__(self):
        '''Initialize CSV writer metadata using super().'''
        super().__init__('CSV', '.csv')

    @staticmethod
    def escape_csv_field(value):
        '''Quote and escape a field safely when it holds commas, quotes, or newlines.'''
        text = str(value)
        needs_quotes = (
            ',' in text
            or '"' in text
            or '\n' in text
            or '\r' in text
        )
        if needs_quotes:
            text = text.replace('"', '""')
            return '"' + text + '"'
        return text

    def write_report(self, result, file_path, top_n=constants.DEFAULT_TOP_N):
        '''Export analysis summary and ranked word frequencies as manual CSV rows.'''
        parent_dir = os.path.dirname(file_path)
        if parent_dir != '':
            os.makedirs(parent_dir, exist_ok=True)

        header_row = 'rank,word,count,percentage,source_name,analysis_date\n'
        data_rows = []
        top_items = result.get_top_n(top_n)

        safe_source = self.escape_csv_field(result.source_name)
        safe_date = self.escape_csv_field(result.timestamp)

        for rank, (word, count) in enumerate(top_items, start=1):
            try:
                pct = (count / result.total_words) * 100.0
            except ZeroDivisionError:
                pct = 0.0
            fields = [
                str(rank),
                self.escape_csv_field(word),
                str(count),
                format(pct, '.2f'),
                safe_source,
                safe_date
            ]
            data_rows.append(','.join(fields) + '\n')

        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(header_row)
                f.writelines(data_rows)
        except (IOError, OSError) as error:
            raise IOError('Failed to write CSV report: ' + str(error))

        return file_path


def export_report(
    result,
    export_format=constants.EXPORT_TXT,
    output_dir=constants.REPORTS_DIR,
    top_n=constants.DEFAULT_TOP_N,
    base_name=None
):
    '''
    Choose one or more ReportWriter subclasses using match/case and save report(s).
    Returns a list of created file paths.
    '''
    os.makedirs(output_dir, exist_ok=True)

    if base_name is None or base_name.strip() == '':
        stamp = dt.datetime.now().strftime('%Y%m%d_%H%M%S')
        base_name = _make_safe_filename(result.source_name) + '_' + stamp

    writers = []
    match export_format:
        case constants.EXPORT_TXT:
            writers.append(TxtReportWriter())
        case constants.EXPORT_CSV:
            writers.append(CsvReportWriter())
        case constants.EXPORT_BOTH:
            writers.append(TxtReportWriter())
            writers.append(CsvReportWriter())
        case _:
            writers.append(TxtReportWriter())

    saved_paths = []
    for writer in writers:
        file_path = os.path.join(output_dir, base_name + writer.extension)
        # Polymorphic call: TxtReportWriter or CsvReportWriter handles its own format
        writer.write_report(result, file_path, top_n=top_n)
        saved_paths.append(file_path)

    return saved_paths


def _select_export_formats(export_format):
    '''Return a list of format keys selected via match/case.'''
    match export_format:
        case constants.EXPORT_TXT:
            return [constants.EXPORT_TXT]
        case constants.EXPORT_CSV:
            return [constants.EXPORT_CSV]
        case constants.EXPORT_BOTH:
            return [constants.EXPORT_TXT, constants.EXPORT_CSV]
        case _:
            return [constants.EXPORT_TXT]


def export_comparison_report(
    comparison,
    name1,
    name2,
    export_format=constants.EXPORT_TXT,
    output_dir=constants.REPORTS_DIR,
    base_name=None
):
    '''
    Export two-document set comparison results manually to TXT and/or CSV
    without importing Python's csv module.
    '''
    os.makedirs(output_dir, exist_ok=True)
    stamp = dt.datetime.now().strftime('%Y%m%d_%H%M%S')
    if base_name is None or base_name.strip() == '':
        base_name = 'comparison_' + _make_safe_filename(name1) + '_vs_' + _make_safe_filename(name2) + '_' + stamp

    categories = [
        ('Union (|)', comparison['union']),
        ('Intersection (&)', comparison['intersection']),
        ('Doc 1 Only (-)', comparison['only_first']),
        ('Doc 2 Only (-)', comparison['only_second']),
        ('Symmetric Difference (^)', comparison['symmetric_diff'])
    ]

    formats = _select_export_formats(export_format)
    saved_paths = []

    for fmt in formats:
        if fmt == constants.EXPORT_TXT:
            file_path = os.path.join(output_dir, base_name + '.txt')
            lines = [
                'DOCUMENT SET COMPARISON REPORT\n',
                '=' * 56 + '\n',
                'Date: ' + dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S') + '\n',
                'Doc 1: ' + name1 + ' (' + format(comparison['doc1_unique_count'], ',d') + ' unique words)\n',
                'Doc 2: ' + name2 + ' (' + format(comparison['doc2_unique_count'], ',d') + ' unique words)\n',
                'Jaccard Similarity: ' + format(comparison['similarity'], '.1%') + '\n\n'
            ]
            for label, words in categories:
                word_text = ', '.join(words) if len(words) > 0 else '(none)'
                lines.append(label + ' (' + format(len(words), ',d') + '):\n')
                lines.append('  ' + word_text + '\n\n')
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.writelines(lines)
            except (IOError, OSError) as error:
                raise IOError('Failed to write TXT comparison report: ' + str(error))
            saved_paths.append(file_path)
        elif fmt == constants.EXPORT_CSV:
            file_path = os.path.join(output_dir, base_name + '.csv')
            header = 'category,count,words,doc1_name,doc2_name,similarity_pct\n'
            rows = []
            safe_doc1 = CsvReportWriter.escape_csv_field(name1)
            safe_doc2 = CsvReportWriter.escape_csv_field(name2)
            sim_pct = format(comparison['similarity'] * 100.0, '.2f')
            for label, words in categories:
                fields = [
                    CsvReportWriter.escape_csv_field(label),
                    str(len(words)),
                    CsvReportWriter.escape_csv_field(', '.join(words)),
                    safe_doc1,
                    safe_doc2,
                    sim_pct
                ]
                rows.append(','.join(fields) + '\n')
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(header)
                    f.writelines(rows)
            except (IOError, OSError) as error:
                raise IOError('Failed to write CSV comparison report: ' + str(error))
            saved_paths.append(file_path)

    return saved_paths


def export_history_report(
    display_text,
    rows=None,
    export_format=constants.EXPORT_TXT,
    output_dir=constants.REPORTS_DIR,
    base_name=None
):
    '''
    Export the currently displayed Saved History output to TXT and/or CSV
    without importing Python's csv module.
    '''
    os.makedirs(output_dir, exist_ok=True)
    stamp = dt.datetime.now().strftime('%Y%m%d_%H%M%S')
    if base_name is None or base_name.strip() == '':
        base_name = 'history_' + stamp

    formats = _select_export_formats(export_format)
    saved_paths = []

    for fmt in formats:
        if fmt == constants.EXPORT_TXT:
            file_path = os.path.join(output_dir, base_name + '.txt')
            content = display_text if display_text.endswith('\n') else display_text + '\n'
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(content)
            except (IOError, OSError) as error:
                raise IOError('Failed to write TXT history report: ' + str(error))
            saved_paths.append(file_path)
        elif fmt == constants.EXPORT_CSV:
            file_path = os.path.join(output_dir, base_name + '.csv')
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    if rows is not None:
                        f.write('id,analysis_date,source_name,total_words,unique_words,top_word,top_count,report_path\n')
                        out_rows = []
                        for row in rows:
                            fields = [CsvReportWriter.escape_csv_field(col) for col in row]
                            out_rows.append(','.join(fields) + '\n')
                        f.writelines(out_rows)
                    else:
                        f.write('line_number,output_text\n')
                        out_rows = []
                        for idx, line in enumerate(display_text.splitlines(), start=1):
                            out_rows.append(str(idx) + ',' + CsvReportWriter.escape_csv_field(line) + '\n')
                        f.writelines(out_rows)
            except (IOError, OSError) as error:
                raise IOError('Failed to write CSV history report: ' + str(error))
            saved_paths.append(file_path)

    return saved_paths
