"""Matching destination spellings in public and assistant catalogue queries."""

import re
import unicodedata

from sqlalchemy import func

_UPPER = 'АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯӨҮҢ'
# Same folding in Python and SQL: separators and soft/hard signs vanish, Kyrgyz and
# similar letters fold to Russian ones, repeated letters collapse ("Иссык" == "Исык").
_FOLD_FROM = 'ёйөүңы'
_FOLD_TO = 'еиоуни'
_DROP = 'ъь \t\n\r\u00a0\u2010\u2011\u2012\u2013\u2014-'
_FOLD = str.maketrans(_FOLD_FROM, _FOLD_TO, _DROP)
_LOWER = str.maketrans(_UPPER, _UPPER.lower())
# unaccent() expansions that Unicode decomposition does not cover.
_LATIN_EXTRA = str.maketrans({'ß': 'ss', 'ø': 'o', 'æ': 'ae', 'œ': 'oe', 'ł': 'l', 'đ': 'd'})


def normalize_search_text(value):
    """Python twin of normalized_sql; both must return identical strings."""
    text = value.translate(_LOWER).lower().translate(_FOLD).translate(_LATIN_EXTRA)
    text = ''.join(
        char for char in unicodedata.normalize('NFKD', text) if not unicodedata.combining(char)
    )
    return re.sub(r'(.)\1+', r'\1', text).replace('сонкол', 'сонкул')


def normalized_sql(expression):
    text = func.lower(func.translate(expression, _UPPER, _UPPER.lower()))
    text = func.unaccent(func.translate(text, _FOLD_FROM + _DROP, _FOLD_TO))
    text = func.regexp_replace(text, r'(.)\1+', r'\1', 'g')
    return func.replace(text, 'сонкол', 'сонкул')
