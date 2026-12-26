'''
Text cleaning, dictionary word counting, recursive merge sort, and set comparison.
Supports both ASCII and Ethiopic/Amharic text without regular expressions (re)
or collections.Counter.
'''

import constants
from models.analysis_result import AnalysisResult


def validate_top_n(
    raw_value,
    min_value=constants.MIN_TOP_N,
    max_value=constants.MAX_TOP_N
):
    '''
    Validate Top N input and return an integer between min_value and max_value.
    Rejects booleans, decimals, non-numeric text, and out-of-range numbers.
    '''
    if isinstance(raw_value, bool):
        raise ValueError(
            'Top N Words must be a whole number from '
            + str(min_value) + ' to ' + str(max_value) + '.'
        )

    if isinstance(raw_value, int):
        value = raw_value
    elif isinstance(raw_value, str):
        cleaned = raw_value.strip()
        if cleaned == '':
            raise ValueError(
                'Top N Words must be a whole number from '
                + str(min_value) + ' to ' + str(max_value) + '.'
            )
        try:
            value = int(cleaned)
        except ValueError:
            raise ValueError(
                'Top N Words must be a whole number from '
                + str(min_value) + ' to ' + str(max_value) + '.'
            )
    else:
        raise ValueError(
            'Top N Words must be a whole number from '
            + str(min_value) + ' to ' + str(max_value) + '.'
        )

    if value < min_value or value > max_value:
        raise ValueError(
            'Top N Words must be between '
            + str(min_value) + ' and ' + str(max_value) + '.'
        )

    return value


def count_sentences(text):
    '''
    Count sentences by scanning for ASCII (., !, ?) and Ethiopic (።, ፧, ፨)
    sentence-ending marks without double-counting consecutive marks.
    '''
    if not isinstance(text, str) or text.strip() == '':
        return 0

    count = 0
    in_terminator = False

    for ch in text:
        if ch in constants.SENTENCE_ENDINGS:
            if not in_terminator:
                count += 1
                in_terminator = True
        else:
            in_terminator = False

    # If the text has words but no ending mark, treat it as 1 sentence
    if count == 0:
        return 1
    return count


def clean_and_tokenize(
    text,
    ignore_stop_words=True,
    min_length=constants.DEFAULT_MIN_LENGTH,
    stop_words=constants.STOP_WORDS
):
    '''
    Lowercase text, replace Ethiopic wordspace (፡) and punctuation characters
    with spaces, split into words, and filter by minimum length and stop words.
    '''
    if not isinstance(text, str):
        raise TypeError('Input text must be a string.')

    # Replace Ethiopic wordspace with a regular space so words split cleanly
    normalized = text.lower().replace(constants.ETHIOPIC_WORDSPACE, ' ')
    cleaned_chars = []

    for ch in normalized:
        if ch in constants.PUNCTUATION_CHARS:
            cleaned_chars.append(' ')
        else:
            cleaned_chars.append(ch)

    cleaned_text = ''.join(cleaned_chars)
    raw_tokens = cleaned_text.split()

    tokens = []
    for word in raw_tokens:
        if len(word) < min_length:
            continue
        if ignore_stop_words and word in stop_words:
            continue
        tokens.append(word)

    return tokens


def count_words(tokens):
    '''Count word frequencies manually using a Python dictionary.'''
    counts = {}
    for word in tokens:
        counts[word] = counts.get(word, 0) + 1
    return counts


def _merge_lists(left, right, key_func, reverse):
    '''Merge two already-sorted lists into one new sorted list.'''
    merged = []
    left_index = 0
    right_index = 0

    while left_index < len(left) and right_index < len(right):
        left_val = key_func(left[left_index])
        right_val = key_func(right[right_index])

        if reverse:
            take_left = left_val >= right_val
        else:
            take_left = left_val <= right_val

        if take_left:
            merged.append(left[left_index])
            left_index += 1
        else:
            merged.append(right[right_index])
            right_index += 1

    # Append any leftover items from either half
    while left_index < len(left):
        merged.append(left[left_index])
        left_index += 1

    while right_index < len(right):
        merged.append(right[right_index])
        right_index += 1

    return merged


def merge_sort_items(items, key_func=None, reverse=False):
    '''
    Sort a list using recursive merge sort without mutating the caller's list.
    '''
    # Copy the list first instead of writing data = items (avoids aliasing)
    data = list(items)

    if key_func is None:
        key_func = lambda item: item

    # import pdb; pdb.set_trace()  # Uncomment to trace recursive splits

    # Base case: a list with 0 or 1 element is already sorted
    if len(data) <= 1:
        return data

    mid = len(data) // 2
    left_half = merge_sort_items(data[:mid], key_func=key_func, reverse=reverse)
    right_half = merge_sort_items(data[mid:], key_func=key_func, reverse=reverse)

    return _merge_lists(left_half, right_half, key_func, reverse)


def sort_word_counts(word_counts, sort_mode=constants.SORT_FREQUENCY):
    '''Convert a word-count dict to (word, count) tuples and sort via match/case.'''
    pairs = list(word_counts.items())

    match sort_mode:
        case constants.SORT_ALPHA:
            return merge_sort_items(pairs, key_func=lambda item: item[0], reverse=False)
        case constants.SORT_LENGTH:
            # Sort longest words first, breaking ties alphabetically
            return merge_sort_items(
                pairs,
                key_func=lambda item: (-len(item[0]), item[0]),
                reverse=False
            )
        case constants.SORT_FREQUENCY:
            # Sort highest count first, breaking ties alphabetically
            return merge_sort_items(
                pairs,
                key_func=lambda item: (-item[1], item[0]),
                reverse=False
            )
        case _:
            return merge_sort_items(
                pairs,
                key_func=lambda item: (-item[1], item[0]),
                reverse=False
            )


def analyze_text(
    text,
    source_name='Pasted Text',
    ignore_stop_words=True,
    min_length=constants.DEFAULT_MIN_LENGTH,
    sort_mode=constants.SORT_FREQUENCY
):
    '''Run full word-frequency analysis and return an AnalysisResult object.'''
    if not isinstance(text, str):
        raise TypeError('Text to analyze must be a string.')
    if isinstance(min_length, bool) or not isinstance(min_length, int) or min_length < 1:
        raise ValueError('Minimum word length must be an integer >= 1.')

    total_chars = len(text)
    sentence_count = count_sentences(text)
    tokens = clean_and_tokenize(
        text,
        ignore_stop_words=ignore_stop_words,
        min_length=min_length
    )

    word_counts = count_words(tokens)
    total_words = len(tokens)
    unique_words = len(word_counts)

    # Calculate average word length and longest word from cleaned tokens only
    total_word_chars = 0
    longest_word = '-'
    for word in tokens:
        total_word_chars += len(word)
        if longest_word == '-' or len(word) > len(longest_word):
            longest_word = word

    try:
        avg_word_length = total_word_chars / total_words
    except ZeroDivisionError:
        avg_word_length = 0.0

    # Rank words using recursive merge sort
    ranked_words = sort_word_counts(word_counts, sort_mode=sort_mode)

    # Always find the highest-frequency word for the summary card
    freq_ranked = sort_word_counts(word_counts, sort_mode=constants.SORT_FREQUENCY)
    if len(freq_ranked) > 0:
        top_word, top_count = freq_ranked[0]
    else:
        top_word = '-'
        top_count = 0

    try:
        top_word_pct = (top_count / total_words) * 100.0
    except ZeroDivisionError:
        top_word_pct = 0.0

    return AnalysisResult(
        source_name=source_name,
        total_chars=total_chars,
        total_words=total_words,
        unique_words=unique_words,
        sentence_count=sentence_count,
        avg_word_length=avg_word_length,
        longest_word=longest_word,
        top_word=top_word,
        top_count=top_count,
        top_word_pct=top_word_pct,
        word_counts=word_counts,
        ranked_words=ranked_words,
        sort_mode=sort_mode,
        ignore_stop_words=ignore_stop_words,
        min_length=min_length
    )


def compare_documents(
    text_one,
    text_two,
    ignore_stop_words=True,
    min_length=constants.DEFAULT_MIN_LENGTH
):
    '''
    Compare vocabularies of two documents using Python set operations:
    union (|), intersection (&), difference (-), and symmetric difference (^).
    '''
    tokens_one = clean_and_tokenize(
        text_one,
        ignore_stop_words=ignore_stop_words,
        min_length=min_length
    )
    tokens_two = clean_and_tokenize(
        text_two,
        ignore_stop_words=ignore_stop_words,
        min_length=min_length
    )

    set_one = set(tokens_one)
    set_two = set(tokens_two)

    union_words = set_one | set_two
    shared_words = set_one & set_two
    only_first = set_one - set_two
    only_second = set_two - set_one
    symmetric_diff = set_one ^ set_two

    try:
        similarity = len(shared_words) / len(union_words)
    except ZeroDivisionError:
        similarity = 0.0

    return {
        'doc1_unique_count': len(set_one),
        'doc2_unique_count': len(set_two),
        'union': sorted(union_words),
        'intersection': sorted(shared_words),
        'only_first': sorted(only_first),
        'only_second': sorted(only_second),
        'symmetric_diff': sorted(symmetric_diff),
        'similarity': similarity
    }


def format_summary(*notes, **stats):
    '''
    Build a readable multi-line summary text from arbitrary notes and key/value stats.
    Demonstrates *args and **kwargs naturally.
    '''
    lines = []

    for note in notes:
        lines.append(str(note))

    for label, value in stats.items():
        clean_label = label.replace('_', ' ').title()
        if isinstance(value, float):
            formatted_val = format(value, '.2f')
        elif isinstance(value, int) and not isinstance(value, bool):
            formatted_val = format(value, ',d')
        else:
            formatted_val = str(value)
        lines.append(clean_label + ': ' + formatted_val)

    return '\n'.join(lines)
