'''
File handling helpers, recursive folder scanning, and append-only activity logging.
'''

import datetime as dt
import os
from constants import (
    ACTIVITY_LOG_PATH,
    BACKUPS_DIR,
    REPORTS_DIR,
    SUPPORTED_EXTENSIONS
)
from models.document import Document


def ensure_directories():
    '''Create the reports and backups folders if they do not exist yet.'''
    for folder in (REPORTS_DIR, BACKUPS_DIR):
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError as error:
            raise IOError('Could not create folder "' + folder + '": ' + str(error))


def read_text_file(file_path):
    '''Read a supported plain-text file safely and return its contents.'''
    if not isinstance(file_path, str) or file_path.strip() == '':
        raise ValueError('File path cannot be empty.')

    cleaned_path = file_path.strip()
    if not Document.is_supported_file(cleaned_path):
        allowed = ', '.join(SUPPORTED_EXTENSIONS)
        raise ValueError('Unsupported file type. Allowed types: ' + allowed)

    if not os.path.exists(cleaned_path):
        raise FileNotFoundError('File not found: ' + cleaned_path)
    if not os.path.isfile(cleaned_path):
        raise IOError('Path is not a file: ' + cleaned_path)

    try:
        with open(cleaned_path, 'r', encoding='utf-8') as f:
            content = f.read()
    except FileNotFoundError:
        raise
    except UnicodeDecodeError:
        raise ValueError('File is not valid UTF-8 text: ' + cleaned_path)
    except (IOError, OSError) as error:
        raise IOError('Could not read file "' + cleaned_path + '": ' + str(error))

    return content


def load_document_from_file(file_path):
    '''Read a supported file from disk and return a Document instance.'''
    cleaned_path = file_path.strip()
    content = read_text_file(cleaned_path)
    title = os.path.basename(cleaned_path)
    return Document(title=title, raw_text=content, source_path=cleaned_path)


def scan_supported_files(folder_path):
    '''
    Recursively scan a folder for supported plain-text files.
    Returns a sorted list of full file paths.
    '''
    if not isinstance(folder_path, str) or folder_path.strip() == '':
        raise ValueError('Folder path cannot be empty.')

    cleaned_folder = folder_path.strip()
    if not os.path.exists(cleaned_folder):
        raise FileNotFoundError('Folder not found: ' + cleaned_folder)
    if not os.path.isdir(cleaned_folder):
        raise IOError('Path is not a folder: ' + cleaned_folder)

    found_files = []

    try:
        entries = os.listdir(cleaned_folder)
    except (PermissionError, OSError):
        # Skip folders we are not allowed to inspect
        return found_files

    entries.sort()

    for name in entries:
        full_path = os.path.join(cleaned_folder, name)
        if os.path.isdir(full_path):
            # Recursive case: search inside the subfolder
            sub_files = scan_supported_files(full_path)
            found_files.extend(sub_files)
        elif os.path.isfile(full_path):
            # Base case: keep only supported plain-text extensions
            if Document.is_supported_file(name):
                found_files.append(full_path)

    return found_files


def load_combined_folder_document(folder_path):
    '''
    Scan a folder recursively, combine all readable supported files,
    and return (document, loaded_files, skipped_files).
    '''
    all_files = scan_supported_files(folder_path)
    if len(all_files) == 0:
        raise ValueError('No supported text files were found in that folder.')

    combined_parts = []
    loaded_files = []
    skipped_files = []

    for file_path in all_files:
        try:
            text = read_text_file(file_path)
            if text.strip() == '':
                skipped_files.append(os.path.basename(file_path) + ' (empty)')
            else:
                combined_parts.append(text)
                loaded_files.append(file_path)
        except (FileNotFoundError, ValueError, IOError, OSError) as error:
            skipped_files.append(os.path.basename(file_path) + ' (' + str(error) + ')')

    if len(combined_parts) == 0:
        raise ValueError('All supported files in the folder were empty or unreadable.')

    folder_name = os.path.basename(os.path.normpath(folder_path))
    if folder_name == '':
        folder_name = folder_path

    combined_text = '\n\n'.join(combined_parts)
    title = 'Folder: ' + folder_name + ' (' + str(len(loaded_files)) + ' files)'
    doc = Document(title=title, raw_text=combined_text, source_path=folder_path)

    return (doc, loaded_files, skipped_files)


def write_text_lines(file_path, lines):
    '''Write a list of text lines safely to a UTF-8 file.'''
    parent_dir = os.path.dirname(file_path)
    if parent_dir != '':
        os.makedirs(parent_dir, exist_ok=True)

    try:
        with open(file_path, 'w', encoding='utf-8') as f:
            f.writelines(lines)
    except (IOError, OSError) as error:
        raise IOError('Could not write file "' + file_path + '": ' + str(error))


def _sanitize_log_field(value):
    '''Remove tabs and newlines so each log entry stays on one row.'''
    text = str(value)
    text = text.replace('\t', ' ')
    text = text.replace('\n', ' ')
    text = text.replace('\r', ' ')
    return text.strip()


def log_activity(action, *details, **meta):
    '''
    Append one tab-delimited activity record to backups/activity_log.txt.
    Demonstrates *args (details) and **kwargs (meta).
    '''
    # Optional override lets tests write into a temporary log file
    log_path = meta.pop('log_path', ACTIVITY_LOG_PATH)

    parent_dir = os.path.dirname(log_path)
    if parent_dir != '':
        os.makedirs(parent_dir, exist_ok=True)

    timestamp = dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    detail_parts = []
    for item in details:
        detail_parts.append(_sanitize_log_field(item))
    detail_text = '; '.join(detail_parts)

    meta_parts = []
    for key, value in meta.items():
        meta_parts.append(_sanitize_log_field(key) + '=' + _sanitize_log_field(value))
    meta_text = ', '.join(meta_parts)

    record = (
        timestamp + '\t'
        + _sanitize_log_field(action) + '\t'
        + detail_text + '\t'
        + meta_text + '\n'
    )

    try:
        with open(log_path, 'a', encoding='utf-8') as f:
            f.write(record)
    except (IOError, OSError) as error:
        raise IOError('Could not write activity log: ' + str(error))

    return record


def read_recent_logs(max_lines=20, log_path=ACTIVITY_LOG_PATH):
    '''Read up to max_lines most recent entries from the activity log.'''
    if not os.path.exists(log_path):
        return []

    try:
        with open(log_path, 'r', encoding='utf-8') as f:
            raw_lines = f.readlines()
    except (IOError, OSError) as error:
        raise IOError('Could not read activity log: ' + str(error))

    cleaned = []
    for line in raw_lines:
        stripped = line.rstrip('\n')
        if stripped != '':
            cleaned.append(stripped)

    if max_lines <= 0:
        return []
    return cleaned[-max_lines:]
