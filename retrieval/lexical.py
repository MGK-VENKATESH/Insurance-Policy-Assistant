"""Edition-local BM25 tokens. Use the same normalizer for text and queries."""
import re
import unicodedata

# Include Indic combining signs. Python's \w alone can split vowel signs away
# from the consonants. Danda is punctuation, so exclude it from the word range.
WORDS = re.compile(r'[a-z0-9]+(?:\.[0-9]+)*|[\u0900-\u0963\u0966-\u0dff]+')
CODE = re.compile(r'\b[a-z0-9]+(?:[-/][a-z0-9]+)+\b')
DASHES = str.maketrans({c:'-' for c in '‐‑‒–—−'})

def lexical_tokens(text):
    text = unicodedata.normalize('NFC', text).lower().translate(DASHES)
    words = WORDS.findall(text)
    # Keep components for ordinary queries. Add a compact code for a UIN
    # written with separators, without joining arbitrary hyphenated words.
    for match in CODE.finditer(text):
        code = match.group()
        if any(c.isdigit() for c in code) and any(c.isalpha() for c in code):
            words.append(code.replace('-', '').replace('/', ''))
    return words
