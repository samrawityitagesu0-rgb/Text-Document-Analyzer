'''
SQLite history database wrapper using Python's built-in sqlite3 module.
Every query follows connect -> cursor -> execute -> fetch -> commit -> close.
'''

import os
import sqlite3
from constants import DB_PATH


class HistoryDatabase:
    '''Stores and retrieves saved analysis summaries in SQLite.'''

    def __init__(self, db_path=DB_PATH):
        '''Save database path and ensure the history table exists.'''
        self.db_path = db_path
        parent_dir = os.path.dirname(self.db_path)
        if parent_dir != '':
            os.makedirs(parent_dir, exist_ok=True)
        self.initialize_table()

    def initialize_table(self):
        '''Create the analysis_history table if it does not exist yet.'''
        conn = None
        cur = None
        create_sql = '''
            CREATE TABLE IF NOT EXISTS analysis_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                analysis_date TEXT NOT NULL,
                source_name TEXT NOT NULL,
                total_words INTEGER NOT NULL,
                unique_words INTEGER NOT NULL,
                top_word TEXT NOT NULL,
                top_count INTEGER NOT NULL,
                report_path TEXT NOT NULL
            )
        '''
        try:
            conn = sqlite3.connect(self.db_path)
            cur = conn.cursor()
            cur.execute(create_sql)
            conn.commit()
        finally:
            if cur is not None:
                cur.close()
            if conn is not None:
                conn.close()

    def save_record(self, result, report_path=''):
        '''Insert an AnalysisResult summary row and return its new record ID.'''
        source_name, total_words, unique_words, top_word, top_count, timestamp = (
            result.summary_tuple()
        )
        insert_sql = '''
            INSERT INTO analysis_history
                (analysis_date, source_name, total_words, unique_words, top_word, top_count, report_path)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        '''
        params = (
            timestamp,
            source_name,
            total_words,
            unique_words,
            top_word,
            top_count,
            report_path
        )

        conn = None
        cur = None
        try:
            conn = sqlite3.connect(self.db_path)
            cur = conn.cursor()
            cur.execute(insert_sql, params)
            new_id = cur.lastrowid
            conn.commit()
            return new_id
        finally:
            if cur is not None:
                cur.close()
            if conn is not None:
                conn.close()

    def get_recent_records(self, limit=25):
        '''Return recent history rows ordered from newest to oldest.'''
        select_sql = '''
            SELECT id, analysis_date, source_name, total_words, unique_words,
                   top_word, top_count, report_path
            FROM analysis_history
            ORDER BY id DESC
            LIMIT ?
        '''
        conn = None
        cur = None
        try:
            conn = sqlite3.connect(self.db_path)
            cur = conn.cursor()
            cur.execute(select_sql, (limit,))
            rows = cur.fetchall()
            conn.commit()
            return rows
        finally:
            if cur is not None:
                cur.close()
            if conn is not None:
                conn.close()

    def get_record_by_id(self, record_id):
        '''Return a single history row tuple matching record_id, or None.'''
        select_sql = '''
            SELECT id, analysis_date, source_name, total_words, unique_words,
                   top_word, top_count, report_path
            FROM analysis_history
            WHERE id = ?
        '''
        conn = None
        cur = None
        try:
            conn = sqlite3.connect(self.db_path)
            cur = conn.cursor()
            cur.execute(select_sql, (record_id,))
            row = cur.fetchone()
            conn.commit()
            return row
        finally:
            if cur is not None:
                cur.close()
            if conn is not None:
                conn.close()

    def delete_record(self, record_id):
        '''Delete a history record by its ID. Return True if a row was removed.'''
        delete_sql = 'DELETE FROM analysis_history WHERE id = ?'
        conn = None
        cur = None
        try:
            conn = sqlite3.connect(self.db_path)
            cur = conn.cursor()
            cur.execute(delete_sql, (record_id,))
            deleted = cur.rowcount > 0
            conn.commit()
            return deleted
        finally:
            if cur is not None:
                cur.close()
            if conn is not None:
                conn.close()
