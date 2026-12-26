'''
OOP data models for documents and individual word statistics.
'''

import os
from constants import SUPPORTED_EXTENSIONS


class Document:
    '''Represents a loaded text document with encapsulated raw text.'''

    # Class variables shared across all Document instances
    SUPPORTED_EXTENSIONS = SUPPORTED_EXTENSIONS
    total_loaded = 0

    def __init__(self, title, raw_text, source_path='Pasted Text'):
        '''Create a document and validate its initial text.'''
        if not isinstance(title, str) or title.strip() == '':
            raise ValueError('Document title must be a non-empty string.')

        self.title = title.strip()
        self._source_path = ''       # Protected attribute
        self.__raw_text = ''         # Private attribute (name-mangled)

        self.set_source_path(source_path)
        self.set_text(raw_text)

        # Track how many Document objects have been created
        Document.increment_loaded()

    def get_text(self):
        '''Return the stored raw text.'''
        return self.__raw_text

    def set_text(self, new_text):
        '''Validate and update the document raw text.'''
        if not isinstance(new_text, str):
            raise TypeError('Document text must be a string.')
        if new_text.strip() == '':
            raise ValueError('Document text cannot be empty.')
        self.__raw_text = new_text

    def get_source_path(self):
        '''Return the protected source path.'''
        return self._source_path

    def set_source_path(self, new_path):
        '''Validate and update the protected source path.'''
        if not isinstance(new_path, str):
            raise TypeError('Source path must be a string.')
        cleaned = new_path.strip()
        if cleaned == '':
            self._source_path = 'Pasted Text'
        else:
            self._source_path = cleaned

    @classmethod
    def increment_loaded(cls):
        '''Increase the class-level loaded document counter by one.'''
        cls.total_loaded += 1

    @classmethod
    def get_total_loaded(cls):
        '''Return how many documents have been loaded so far.'''
        return cls.total_loaded

    @classmethod
    def reset_total_loaded(cls):
        '''Reset the loaded document counter back to zero.'''
        cls.total_loaded = 0

    @staticmethod
    def is_supported_file(filename):
        '''Check whether a filename has one of the supported extensions.'''
        if not isinstance(filename, str) or filename.strip() == '':
            return False
        _, ext = os.path.splitext(filename.lower())
        return ext in Document.SUPPORTED_EXTENSIONS

    def __str__(self):
        '''Return a short readable description of the document.'''
        char_count = format(len(self.__raw_text), ',d')
        return 'Document("' + self.title + '", ' + char_count + ' chars)'


class WordStat:
    '''Stores frequency data for a single word.'''

    def __init__(self, word, count, percentage=0.0):
        '''Initialize a word statistic with basic validation.'''
        if not isinstance(word, str) or word.strip() == '':
            raise ValueError('Word must be a non-empty string.')
        if not isinstance(percentage, (int, float)) or percentage < 0:
            raise ValueError('Percentage must be a non-negative number.')

        self.__word = word
        self.__count = 0
        self.__percentage = float(percentage)
        self.set_count(count)

    def get_word(self):
        '''Return the word text.'''
        return self.__word

    def get_count(self):
        '''Return how many times the word appeared.'''
        return self.__count

    def set_count(self, new_count):
        '''Validate and update the word count.'''
        if isinstance(new_count, bool) or not isinstance(new_count, int):
            raise TypeError('Word count must be an integer.')
        if new_count < 0:
            raise ValueError('Word count cannot be negative.')
        self.__count = new_count

    def get_percentage(self):
        '''Return the word share as a percentage (0 to 100).'''
        return self.__percentage

    def to_tuple(self):
        '''Return a (word, count) tuple.'''
        return (self.__word, self.__count)

    def __str__(self):
        '''Return a formatted string for display.'''
        ratio = self.__percentage / 100.0
        return (
            self.__word + ': ' + format(self.__count, ',d')
            + ' (' + format(ratio, '.1%') + ')'
        )
