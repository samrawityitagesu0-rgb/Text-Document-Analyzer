'''
Model class storing summary metrics and ranked word frequencies.
'''

import datetime as dt
from constants import DEFAULT_TOP_N, SORT_FREQUENCY
from models.document import WordStat


class AnalysisResult:
    '''Stores the output of a single text analysis run.'''

    def __init__(
        self,
        source_name,
        total_chars,
        total_words,
        unique_words,
        sentence_count,
        avg_word_length,
        longest_word,
        top_word,
        top_count,
        top_word_pct,
        word_counts,
        ranked_words,
        sort_mode=SORT_FREQUENCY,
        ignore_stop_words=True,
        min_length=1,
        timestamp=None
    ):
        '''Initialize summary metrics and copy mutable collections safely.'''
        self.source_name = source_name
        self.total_chars = total_chars
        self.total_words = total_words
        self.unique_words = unique_words
        self.sentence_count = sentence_count
        self.avg_word_length = avg_word_length
        self.longest_word = longest_word
        self.top_word = top_word
        self.top_count = top_count
        self.top_word_pct = top_word_pct

        # Make shallow copies so caller edits do not change this result
        self.word_counts = dict(word_counts)
        self.ranked_words = list(ranked_words)

        self.sort_mode = sort_mode
        self.ignore_stop_words = ignore_stop_words
        self.min_length = min_length

        if timestamp is None:
            self.timestamp = dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        else:
            self.timestamp = timestamp

    def get_top_n(self, top_n=DEFAULT_TOP_N):
        '''Return up to top_n ranked (word, count) tuples.'''
        if top_n <= 0:
            return []
        return list(self.ranked_words[:top_n])

    def get_word_stats(self, top_n=DEFAULT_TOP_N):
        '''Return a list of WordStat objects for the top N words.'''
        stats_list = []
        top_items = self.get_top_n(top_n)

        for word, count in top_items:
            try:
                percentage = (count / self.total_words) * 100.0
            except ZeroDivisionError:
                percentage = 0.0
            stats_list.append(WordStat(word, count, percentage))

        return stats_list

    def summary_tuple(self):
        '''Return core metrics as a tuple suitable for unpacking.'''
        return (
            self.source_name,
            self.total_words,
            self.unique_words,
            self.top_word,
            self.top_count,
            self.timestamp
        )

    def __iter__(self):
        '''Allow iterating or unpacking directly over ranked (word, count) pairs.'''
        return iter(self.ranked_words)

    def __len__(self):
        '''Return the number of ranked unique words.'''
        return len(self.ranked_words)

    def __str__(self):
        '''Return a concise text summary of the analysis result.'''
        ratio = self.top_word_pct / 100.0
        return (
            self.source_name + ' | Words: ' + format(self.total_words, ',d')
            + ' | Unique: ' + format(self.unique_words, ',d')
            + ' | Top: ' + self.top_word
            + ' (' + format(self.top_count, ',d') + ', ' + format(ratio, '.1%') + ')'
        )
