'''
Module constants and default settings for the Text Document Analyzer app.
'''

import os
import sys


# Separate read-only bundled assets from writable user data for PyInstaller
if getattr(sys, 'frozen', False):
    BUNDLE_DIR = sys._MEIPASS
    DATA_DIR = os.path.dirname(sys.executable)
else:
    BUNDLE_DIR = os.path.dirname(os.path.abspath(__file__))
    DATA_DIR = BUNDLE_DIR

# Base folder paths resolved relative to script or frozen executable
BASE_DIR = DATA_DIR
ASSETS_DIR = os.path.join(BUNDLE_DIR, 'assets')
REPORTS_DIR = os.path.join(DATA_DIR, 'reports')
BACKUPS_DIR = os.path.join(DATA_DIR, 'backups')

# Logo and window icon paths (read-only bundled assets)
LOGO_ICON_PATH = os.path.join(ASSETS_DIR, 'logo_icon.png')
APP_ICON_PATH = os.path.join(ASSETS_DIR, 'app_icon.png')
APP_ICON_ICO_PATH = os.path.join(ASSETS_DIR, 'app_icon.ico')

# Output log, feedback, and SQLite database paths (writable persistent data)
ACTIVITY_LOG_FILENAME = 'activity_log.txt'
ACTIVITY_LOG_PATH = os.path.join(BACKUPS_DIR, ACTIVITY_LOG_FILENAME)
FEEDBACK_FILENAME = 'user_feedback.csv'
FEEDBACK_PATH = os.path.join(DATA_DIR, FEEDBACK_FILENAME)
DB_FILENAME = 'analysis_history.db'
DB_PATH = os.path.join(DATA_DIR, DB_FILENAME)

# Supported plain-text file extensions
SUPPORTED_EXTENSIONS = ('.txt', '.md', '.csv', '.log')

# Window and app metadata settings
APP_TITLE = 'Text Document Analyzer & Word Frequency Counter'
APP_VERSION = 'v1.0.0'
SUPPORT_EMAIL = 'samrawityitagesu0@gmail.com'
WINDOW_WIDTH = 1160
WINDOW_HEIGHT = 815
WINDOW_GEOMETRY = str(WINDOW_WIDTH) + 'x' + str(WINDOW_HEIGHT)

# Default analysis options
DEFAULT_TOP_N = 10
MIN_TOP_N = 1
MAX_TOP_N = 100
DEFAULT_MIN_LENGTH = 1

# Sort mode keys
SORT_FREQUENCY = 'frequency'
SORT_ALPHA = 'alpha'
SORT_LENGTH = 'length'

# Export format keys
EXPORT_TXT = 'txt'
EXPORT_CSV = 'csv'
EXPORT_BOTH = 'both'

# Active output view keys
VIEW_ANALYSIS_DOC1 = 'analysis_doc1'
VIEW_ANALYSIS_DOC2 = 'analysis_doc2'
VIEW_COMPARISON = 'comparison'
VIEW_HISTORY = 'history'

# Ethiopic wordspace and punctuation marks
ETHIOPIC_WORDSPACE = '፡'
ETHIOPIC_PUNCTUATION = '።፣፤፥፦፧፨'

# Characters treated as punctuation when cleaning text (no regex used)
PUNCTUATION_CHARS = (
    '!"#$%&\'()*+,-./:;<=>?@[\\]^_`{|}~'
    '\u2018\u2019\u201c\u201d\u2013\u2014\u2026'
    + ETHIOPIC_PUNCTUATION
    + ETHIOPIC_WORDSPACE
)

# ASCII and Ethiopic sentence-ending marks
SENTENCE_ENDINGS = ('.', '!', '?', '።', '፧', '፨')

# Immutable set of common English and Amharic stop words
STOP_WORDS = frozenset([
    # English stop words
    'a', 'about', 'above', 'after', 'again', 'against', 'all', 'also', 'am',
    'an', 'and', 'any', 'are', 'as', 'at', 'be', 'because', 'been', 'before',
    'being', 'below', 'between', 'both', 'but', 'by', 'can', 'could', 'did',
    'do', 'does', 'doing', 'down', 'during', 'each', 'few', 'for', 'from',
    'further', 'had', 'has', 'have', 'having', 'he', 'her', 'here', 'hers',
    'herself', 'him', 'himself', 'his', 'how', 'i', 'if', 'in', 'into', 'is',
    'it', 'its', 'itself', 'just', 'me', 'more', 'most', 'my', 'myself', 'no',
    'nor', 'not', 'now', 'of', 'off', 'on', 'once', 'only', 'or', 'other',
    'our', 'ours', 'ourselves', 'out', 'over', 'own', 'same', 'she', 'should',
    'so', 'some', 'such', 'than', 'that', 'the', 'their', 'theirs', 'them',
    'themselves', 'then', 'there', 'these', 'they', 'this', 'those', 'through',
    'to', 'too', 'under', 'until', 'up', 'very', 'was', 'we', 'were', 'what',
    'when', 'where', 'which', 'while', 'who', 'whom', 'why', 'will', 'with',
    'would', 'you', 'your', 'yours', 'yourself', 'yourselves',
    # Amharic stop words
    'እና', 'ነው', 'ናቸው', 'ነበር', 'ወይም', 'ግን', 'ስለ', 'ጋር', 'ላይ', 'ውስጥ',
    'ወደ', 'እስከ', 'እንደ', 'ይህ', 'ያ', 'እነዚህ', 'እነዚያ', 'ከ', 'በ', 'ለ', 'የ'
])

