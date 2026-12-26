'''
Plain-Python test suite for the Text Document Analyzer application.
Run from the project root with: python tests/test_app.py
'''

import os
import shutil
import sys
import tempfile

# Allow importing project modules when run directly as python tests/test_app.py
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import constants
from models.document import Document, WordStat
from screens.main_window import TextAnalyzerWindow
from services.analyzer_service import (
    analyze_text,
    compare_documents,
    count_sentences,
    format_summary,
    merge_sort_items,
    validate_top_n
)
from services.file_service import (
    log_activity,
    read_recent_logs,
    scan_supported_files
)
from services.history_db import HistoryDatabase
from services.report_service import (
    CsvReportWriter,
    TxtReportWriter,
    export_comparison_report,
    export_history_report,
    export_report
)


def test_word_counting():
    '''Verify manual dictionary word counting and basic summary metrics.'''
    sample = 'Python is great! Python is simple, and python is fun.'
    result = analyze_text(sample, ignore_stop_words=True)

    assert_ok = (
        result.word_counts.get('python') == 3
        and result.word_counts.get('great') == 1
        and result.word_counts.get('simple') == 1
        and result.word_counts.get('fun') == 1
        and result.total_words == 6
        and result.unique_words == 4
        and result.sentence_count == 2
        and result.top_word == 'python'
        and result.top_count == 3
        and round(result.top_word_pct, 1) == 50.0
    )
    if not assert_ok:
        return (False, 'Unexpected counts or stats: ' + str(result.word_counts))
    return (True, '')


def test_stop_words():
    '''Verify toggleable frozenset stop-word filtering.'''
    sample = 'The cat and the dog ran to the park.'
    filtered = analyze_text(sample, ignore_stop_words=True)
    unfiltered = analyze_text(sample, ignore_stop_words=False)

    if 'the' in filtered.word_counts or 'and' in filtered.word_counts:
        return (False, 'Stop words were not removed when filtering is True.')
    if unfiltered.word_counts.get('the') != 3:
        return (False, 'Expected "the" count of 3 when stop-word filtering is False.')
    if not isinstance(constants.STOP_WORDS, frozenset):
        return (False, 'STOP_WORDS must be a frozenset.')
    return (True, '')


def test_merge_sort():
    '''Verify recursive merge sort modes and that caller lists are not mutated.'''
    original = [('pear', 2), ('apple', 5), ('banana', 5), ('kiwi', 1)]
    snapshot = list(original)

    sorted_freq = merge_sort_items(
        original,
        key_func=lambda item: (-item[1], item[0]),
        reverse=False
    )
    if original != snapshot:
        return (False, 'merge_sort_items mutated the original caller list.')
    if sorted_freq[0] != ('apple', 5) or sorted_freq[1] != ('banana', 5):
        return (False, 'Frequency sort order mismatch: ' + str(sorted_freq))

    sample = 'alpha blueberry fig banana'
    by_alpha = analyze_text(sample, ignore_stop_words=False, sort_mode=constants.SORT_ALPHA)
    by_length = analyze_text(sample, ignore_stop_words=False, sort_mode=constants.SORT_LENGTH)

    if by_alpha.ranked_words[0][0] != 'alpha' or by_alpha.ranked_words[-1][0] != 'fig':
        return (False, 'Alphabetical sort failed: ' + str(by_alpha.ranked_words))
    if by_length.ranked_words[0][0] != 'blueberry' or by_length.ranked_words[-1][0] != 'fig':
        return (False, 'Length sort failed: ' + str(by_length.ranked_words))
    return (True, '')


def test_set_comparison():
    '''Verify union, intersection, difference, and symmetric difference.'''
    doc1 = 'python code data lists'
    doc2 = 'python data files sqlite'
    comp = compare_documents(doc1, doc2, ignore_stop_words=True)

    if set(comp['union']) != {'python', 'code', 'data', 'lists', 'files', 'sqlite'}:
        return (False, 'Union mismatch: ' + str(comp['union']))
    if set(comp['intersection']) != {'python', 'data'}:
        return (False, 'Intersection mismatch: ' + str(comp['intersection']))
    if set(comp['only_first']) != {'code', 'lists'}:
        return (False, 'Doc1 - Doc2 mismatch: ' + str(comp['only_first']))
    if set(comp['only_second']) != {'files', 'sqlite'}:
        return (False, 'Doc2 - Doc1 mismatch: ' + str(comp['only_second']))
    if set(comp['symmetric_diff']) != {'code', 'lists', 'files', 'sqlite'}:
        return (False, 'Symmetric diff mismatch: ' + str(comp['symmetric_diff']))
    return (True, '')


def test_empty_input():
    '''Verify empty input never raises ZeroDivisionError and Document rejects blanks.'''
    empty_result = analyze_text('   !!!   ', source_name='Blank')
    if (
        empty_result.total_words != 0
        or empty_result.unique_words != 0
        or empty_result.avg_word_length != 0.0
        or empty_result.top_word_pct != 0.0
        or empty_result.ranked_words != []
    ):
        return (False, 'Empty input metrics were not safely zeroed.')

    rejected_empty = False
    try:
        Document('Empty Test', '   ')
    except ValueError:
        rejected_empty = True

    rejected_type = False
    try:
        Document('Bad Type', 12345)
    except TypeError:
        rejected_type = True

    if not rejected_empty or not rejected_type:
        return (False, 'Document validation failed to reject empty or non-string text.')
    return (True, '')


def test_document_oop():
    '''Verify class counter, classmethod, staticmethod, getters/setters, and WordStat.'''
    Document.reset_total_loaded()
    doc = Document('Notes', 'Hello world', source_path='notes.txt')
    if Document.get_total_loaded() != 1:
        return (False, 'Document.total_loaded did not increment to 1.')
    if not Document.is_supported_file('lecture.md') or Document.is_supported_file('photo.png'):
        return (False, 'Document.is_supported_file returned wrong extension check.')

    doc.set_text('Updated text content')
    if doc.get_text() != 'Updated text content':
        return (False, 'Document.get_text() did not return updated text.')

    stat = WordStat('python', 4, 25.0)
    if stat.to_tuple() != ('python', 4) or stat.get_percentage() != 25.0:
        return (False, 'WordStat getter/tuple output mismatch.')

    res = analyze_text('one two two', ignore_stop_words=False)
    src, total_w, unique_w, top_w, top_c, _ = res.summary_tuple()
    if (total_w, unique_w, top_w, top_c) != (3, 2, 'two', 2) or src != 'Pasted Text':
        return (False, 'AnalysisResult.summary_tuple() unpacking mismatch.')
    return (True, '')


def test_recursive_folder_scan():
    '''Verify scan_supported_files discovers nested supported files recursively.'''
    temp_dir = tempfile.mkdtemp()
    try:
        nested = os.path.join(temp_dir, 'sub', 'deep')
        os.makedirs(nested, exist_ok=True)
        for path in (
            os.path.join(temp_dir, 'a.txt'),
            os.path.join(temp_dir, 'ignore.pdf'),
            os.path.join(temp_dir, 'sub', 'b.md'),
            os.path.join(nested, 'c.log')
        ):
            with open(path, 'w', encoding='utf-8') as f:
                f.write('sample text')

        found = scan_supported_files(temp_dir)
        basenames = sorted([os.path.basename(p) for p in found])
        if basenames != ['a.txt', 'b.md', 'c.log']:
            return (False, 'Unexpected recursive scan results: ' + str(basenames))
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
    return (True, '')


def test_report_export():
    '''Verify TXT/CSV report writers, manual CSV escaping, and export_both.'''
    temp_dir = tempfile.mkdtemp()
    try:
        result = analyze_text(
            'alpha beta alpha gamma',
            source_name='Notes, Part "1"',
            ignore_stop_words=True
        )
        paths = export_report(
            result,
            export_format=constants.EXPORT_BOTH,
            output_dir=temp_dir,
            top_n=5,
            base_name='unit_test_report'
        )
        if len(paths) != 2:
            return (False, 'Expected 2 exported files for EXPORT_BOTH.')

        txt_path, csv_path = paths[0], paths[1]
        if not os.path.exists(txt_path) or not os.path.exists(csv_path):
            return (False, 'Exported TXT or CSV file is missing.')

        with open(txt_path, 'r', encoding='utf-8') as f:
            txt_content = f.read()
        with open(csv_path, 'r', encoding='utf-8') as f:
            csv_lines = f.readlines()

        if 'TEXT DOCUMENT ANALYSIS REPORT' not in txt_content or 'alpha' not in txt_content:
            return (False, 'TXT report content missing expected text.')
        if not csv_lines[0].startswith('rank,word,count,percentage'):
            return (False, 'CSV header mismatch: ' + csv_lines[0])
        if '"Notes, Part ""1"""' not in csv_lines[1]:
            return (False, 'Manual CSV escaping failed: ' + csv_lines[1])

        # Verify subclass polymorphism contract directly
        if not isinstance(TxtReportWriter(), TxtReportWriter) or not isinstance(CsvReportWriter(), CsvReportWriter):
            return (False, 'Report writer subclass check failed.')
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
    return (True, '')


def test_activity_log():
    '''Verify append-only tab-delimited activity log writes and reads.'''
    temp_dir = tempfile.mkdtemp()
    try:
        log_path = os.path.join(temp_dir, 'test_log.txt')
        log_activity('LOAD', 'doc1.txt', 'ok', log_path=log_path, words=12)
        log_activity('ANALYZE', 'doc1.txt', log_path=log_path, unique=8)

        entries = read_recent_logs(max_lines=5, log_path=log_path)
        if len(entries) != 2:
            return (False, 'Expected 2 log entries, got ' + str(len(entries)))
        if '\t' not in entries[0] or 'LOAD' not in entries[0] or 'words=12' not in entries[0]:
            return (False, 'Log entry format mismatch: ' + entries[0])
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
    return (True, '')


def test_sqlite_history():
    '''Verify SQLite table creation, insert, select recent, fetch one, and delete.'''
    temp_dir = tempfile.mkdtemp()
    try:
        db_path = os.path.join(temp_dir, 'test_history.db')
        db = HistoryDatabase(db_path=db_path)

        result = analyze_text('data code data analysis', source_name='sample.txt')
        rec_id = db.save_record(result, report_path='reports/sample.txt')

        if not isinstance(rec_id, int) or rec_id <= 0:
            return (False, 'Expected positive integer record ID.')

        recent = db.get_recent_records(limit=10)
        if len(recent) != 1:
            return (False, 'Expected 1 record in history, got ' + str(len(recent)))

        fetched = db.get_record_by_id(rec_id)
        if fetched is None or fetched[2] != 'sample.txt' or fetched[5] != 'data':
            return (False, 'Fetched SQLite row mismatch: ' + str(fetched))

        deleted = db.delete_record(rec_id)
        if not deleted or db.get_record_by_id(rec_id) is not None:
            return (False, 'Delete record did not remove row.')
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
    return (True, '')


def test_format_summary():
    '''Verify *args and **kwargs formatting helper.'''
    text = format_summary('Header line', total_words=1200, avg_length=4.567)
    if 'Header line' not in text or '1,200' not in text or '4.57' not in text:
        return (False, 'format_summary output mismatch: ' + text)
    return (True, '')


def test_amharic_sentence_counting():
    '''Verify Amharic and ASCII sentence terminators, runs, no-mark, and empty text.'''
    amharic_multi = 'ሰላም ዓለም። እንዴት ነህ፧ ጥሩ ነኝ፨'
    if count_sentences(amharic_multi) != 3:
        return (False, 'Expected 3 Amharic sentences, got ' + str(count_sentences(amharic_multi)))

    consecutive = 'ዋው... እንዴት?! በጣም ጥሩ።።'
    if count_sentences(consecutive) != 3:
        return (False, 'Expected consecutive marks to collapse to 3 sentences, got ' + str(count_sentences(consecutive)))

    no_mark = 'መጽሐፍ ማንበብ ጥሩ ልምድ ነው'
    if count_sentences(no_mark) != 1:
        return (False, 'Expected 1 sentence when no ending mark is present.')

    if count_sentences('') != 0 or count_sentences('   \n\t  ') != 0:
        return (False, 'Expected 0 sentences for empty or whitespace-only text.')

    return (True, '')


def test_ethiopic_punctuation_stripping():
    '''Verify ።, ፣, ፤, and ፡ are stripped/split across counts, longest word, and comparison.'''
    sample = 'ትምህርት፡እውቀት፣ ሳይንስ፤ ቴክኖሎጂዎች። ትምህርት።'
    result = analyze_text(sample, ignore_stop_words=True)

    if result.word_counts.get('ትምህርት') != 2:
        return (False, 'Expected clean word "ትምህርት" count 2, got ' + str(result.word_counts))
    if result.word_counts.get('እውቀት') != 1 or result.word_counts.get('ሳይንስ') != 1:
        return (False, 'Ethiopic wordspace/punctuation did not split cleanly: ' + str(result.word_counts))
    if result.word_counts.get('ቴክኖሎጂዎች') != 1:
        return (False, 'Expected clean "ቴክኖሎጂዎች", got ' + str(result.word_counts))
    if result.longest_word != 'ቴክኖሎጂዎች':
        return (False, 'Longest word should have no punctuation; got ' + result.longest_word)

    for word in result.word_counts:
        for mark in constants.ETHIOPIC_PUNCTUATION + constants.ETHIOPIC_WORDSPACE:
            if mark in word:
                return (False, 'Punctuation leaked into token: ' + word)

    comp = compare_documents('ሰላም። ኢትዮጵያ፣ ፍቅር፡', 'ኢትዮጵያ፤ ሰላም፧ ተስፋ።')
    if set(comp['intersection']) != {'ሰላም', 'ኢትዮጵያ'}:
        return (False, 'Ethiopic intersection mismatch: ' + str(comp['intersection']))
    if set(comp['only_first']) != {'ፍቅር'} or set(comp['only_second']) != {'ተስፋ'}:
        return (False, 'Ethiopic difference mismatch: ' + str(comp))

    return (True, '')


def test_amharic_stop_words():
    '''Verify Amharic stop words (e.g. እና) and "also" are filtered only when enabled.'''
    if 'also' not in constants.STOP_WORDS or 'እና' not in constants.STOP_WORDS:
        return (False, 'Expected "also" and "እና" in STOP_WORDS.')

    sample = 'ሰላም እና ፍቅር እና also መጽሐፍ።'
    filtered = analyze_text(sample, ignore_stop_words=True)
    unfiltered = analyze_text(sample, ignore_stop_words=False)

    if 'እና' in filtered.word_counts or 'also' in filtered.word_counts:
        return (False, 'Stop words were not filtered when ignore_stop_words=True.')
    if unfiltered.word_counts.get('እና') != 2 or unfiltered.word_counts.get('also') != 1:
        return (False, 'Stop words were missing when ignore_stop_words=False: ' + str(unfiltered.word_counts))

    return (True, '')


def test_top_n_validation_and_bounds():
    '''Verify Top N accepts 1..100, rejects invalid inputs, and handles short docs safely.'''
    if constants.MAX_TOP_N != 100 or constants.DEFAULT_TOP_N != 10 or constants.MIN_TOP_N != 1:
        return (False, 'Top N constants should be MIN=1, DEFAULT=10, MAX=100.')

    for valid in (1, 10, 100, '1', '10', '100'):
        try:
            validate_top_n(valid)
        except ValueError as error:
            return (False, 'Valid Top N rejected (' + str(valid) + '): ' + str(error))

    for invalid in (0, 101, -5, '0', '101', '-5', '3.5', 'abc', '', True):
        rejected = False
        try:
            validate_top_n(invalid)
        except ValueError:
            rejected = True
        if not rejected:
            return (False, 'Invalid Top N was accepted: ' + repr(invalid))

    short_result = analyze_text('one two three four five', ignore_stop_words=False)
    top_items = short_result.get_top_n(100)
    if len(top_items) != 5:
        return (False, 'Expected all 5 unique words when requesting top_n=100.')

    # Verify both TXT and CSV exports handle full requested top_n safely
    temp_dir = tempfile.mkdtemp()
    try:
        paths = export_report(
            short_result,
            export_format=constants.EXPORT_BOTH,
            output_dir=temp_dir,
            top_n=100,
            base_name='top100_short'
        )
        with open(paths[1], 'r', encoding='utf-8') as f:
            csv_lines = f.readlines()
        # 1 header + 5 unique word rows
        if len(csv_lines) != 6:
            return (False, 'Expected 6 CSV lines (header + 5 words), got ' + str(len(csv_lines)))
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)

    return (True, '')


def test_export_comparison_and_history():
    '''Verify manual TXT and CSV exports for comparison and history views.'''
    temp_dir = tempfile.mkdtemp()
    try:
        comp = compare_documents('python data code', 'python files sqlite')
        comp_paths = export_comparison_report(
            comp,
            'Doc, "1"',
            'Doc 2',
            export_format=constants.EXPORT_BOTH,
            output_dir=temp_dir,
            base_name='comp_test'
        )
        if len(comp_paths) != 2:
            return (False, 'Expected 2 comparison export files.')

        with open(comp_paths[0], 'r', encoding='utf-8') as f:
            txt_comp = f.read()
        with open(comp_paths[1], 'r', encoding='utf-8') as f:
            csv_comp = f.read()

        if 'DOCUMENT SET COMPARISON REPORT' not in txt_comp or 'Intersection (&)' not in txt_comp:
            return (False, 'Comparison TXT report missing expected sections.')
        if '"Doc, ""1"""' not in csv_comp or 'category,count,words' not in csv_comp:
            return (False, 'Comparison CSV report escaping/header mismatch.')

        rows = [(1, '2026-12-23 12:00:00', 'notes, 1.txt', 10, 8, 'python', 3, '')]
        hist_paths = export_history_report(
            'SAVED ANALYSIS HISTORY\nRow 1',
            rows=rows,
            export_format=constants.EXPORT_BOTH,
            output_dir=temp_dir,
            base_name='hist_test'
        )
        if len(hist_paths) != 2:
            return (False, 'Expected 2 history export files.')

        with open(hist_paths[0], 'r', encoding='utf-8') as f:
            hist_txt = f.read()
        with open(hist_paths[1], 'r', encoding='utf-8') as f:
            hist_csv = f.read()

        if 'SAVED ANALYSIS HISTORY' not in hist_txt:
            return (False, 'History TXT output missing expected text.')
        if '"notes, 1.txt"' not in hist_csv or 'id,analysis_date,source_name' not in hist_csv:
            return (False, 'History CSV escaping/header mismatch.')
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)

    return (True, '')


def test_feedback_save_and_mailto():
    '''Verify UTF-8 Amharic/English feedback CSV save and mailto URL encoding.'''
    temp_dir = tempfile.mkdtemp()
    try:
        csv_path = os.path.join(temp_dir, 'user_feedback.csv')
        TextAnalyzerWindow.save_feedback_to_csv(
            'ሰላም, Student',
            'Feature Request',
            '5 - Excellent',
            'Great app! በጣም ጥሩ "ስራ" ነው።',
            file_path=csv_path
        )
        TextAnalyzerWindow.save_feedback_to_csv(
            '',
            'Bug Report',
            '4 - Good',
            'Second entry',
            file_path=csv_path
        )
        with open(csv_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        if len(lines) != 3:
            return (False, 'Expected header + 2 feedback rows, got ' + str(len(lines)))
        if lines[0].strip() != 'timestamp,name,category,rating,comment':
            return (False, 'Unexpected feedback CSV header: ' + lines[0])
        if '"ሰላም, Student"' not in lines[1] or 'በጣም ጥሩ ""ስራ"" ነው።' not in lines[1]:
            return (False, 'Feedback CSV UTF-8 or quote escaping mismatch: ' + lines[1])
        if 'Anonymous,Bug Report,4 - Good,Second entry' not in lines[2]:
            return (False, 'Blank feedback name fallback mismatch: ' + lines[2])

        url = TextAnalyzerWindow.build_feedback_mailto_url(
            'Samrawit',
            'Feature Request',
            '5 - Excellent',
            'Add dark mode & አማርኛ support'
        )
        if not url.startswith('mailto:' + constants.SUPPORT_EMAIL + '?subject='):
            return (False, 'Mailto URL prefix mismatch: ' + url)
        if 'Feature%20Request' not in url or '%E1%8A%A0%E1%88%9B%E1%88%AD%E1%8A%9B' not in url:
            return (False, 'Mailto URL encoding mismatch: ' + url)
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)

    return (True, '')


def run_all_tests():
    '''Run every plain-Python test function and print PASS/FAIL results.'''
    tests = [
        ('test_word_counting', test_word_counting),
        ('test_stop_words', test_stop_words),
        ('test_merge_sort', test_merge_sort),
        ('test_set_comparison', test_set_comparison),
        ('test_empty_input', test_empty_input),
        ('test_document_oop', test_document_oop),
        ('test_recursive_folder_scan', test_recursive_folder_scan),
        ('test_report_export', test_report_export),
        ('test_activity_log', test_activity_log),
        ('test_sqlite_history', test_sqlite_history),
        ('test_format_summary', test_format_summary),
        ('test_amharic_sentence_counting', test_amharic_sentence_counting),
        ('test_ethiopic_punctuation_stripping', test_ethiopic_punctuation_stripping),
        ('test_amharic_stop_words', test_amharic_stop_words),
        ('test_top_n_validation_and_bounds', test_top_n_validation_and_bounds),
        ('test_export_comparison_and_history', test_export_comparison_and_history),
        ('test_feedback_save_and_mailto', test_feedback_save_and_mailto)
    ]

    passed = 0
    total = len(tests)

    print('Running Text Document Analyzer tests...')
    print('-' * 48)
    for name, func in tests:
        try:
            ok, reason = func()
        except Exception as error:
            ok = False
            reason = str(error)

        if ok:
            passed += 1
            print('[PASS] ' + name)
        else:
            print('[FAIL] ' + name + ': ' + reason)

    print('-' * 48)
    print('Summary: Passed ' + str(passed) + ' / ' + str(total) + ' tests.')
    return passed == total


if __name__ == '__main__':
    all_passed = run_all_tests()
    if not all_passed:
        sys.exit(1)
