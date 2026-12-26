"""OOMP printed labels. Keep this portable module in sync with oom.lt sources.py."""
from functools import lru_cache
import hashlib
from pathlib import Path
import re
import string


def digest_for(identity):
    if not isinstance(identity, str) or not identity.strip():
        raise ValueError("A full OOMP identity is required")
    return hashlib.md5(identity.encode("utf-8"), usedforsecurity=False).hexdigest()


def alpha_codes(digest):
    """Return the legacy base36 prefix and the six-character printable code."""
    if not re.fullmatch(r"[0-9a-fA-F]{32}", digest):
        raise ValueError("Expected a full MD5 digest")
    value = int(digest[:6], 16)
    stem = ""
    while value:
        value, digit = divmod(value, 36)
        stem = (string.digits + string.ascii_lowercase)[digit] + stem
    legacy = stem or "0"
    code = legacy
    tail = int(digest[6:], 16)
    while len(code) < 6:
        # Keep raw six-hex-character MD5 aliases distinct.
        alphabet = string.ascii_lowercase
        if re.fullmatch(r"[0-9a-f]{5}", code):
            alphabet = alphabet[6:]
        tail, index = divmod(tail, len(alphabet))
        code += alphabet[index]
    return legacy, code


@lru_cache(maxsize=1)
def word_list():
    path = Path(__file__).resolve().parent
    file = path / "bip_39_wordlist.txt"
    if not file.is_file():
        file = path / "source/bip_39_wordlist.txt"
    words = file.read_text(encoding="ascii").split()
    if len(set(words)) != 2048 or len(words) != 2048:
        raise ValueError("Expected the 2048-word BIP39 English list")
    return words


def printed_codes(record):
    """Use stored entropy when available, including the fourth word of older records."""
    digest = record.get("md5") or digest_for(record.get("oomp_id") or record.get("id"))
    alpha = alpha_codes(digest)[1]
    words = word_list()
    for field in ("bip_39_4_word_underscore", "bip_39_4_word_space", "bip39_4",
                  "bip_39_word_underscore_4", "bip_39_4_word_array",
                  "bip_39_full_underscore", "bip_39_full_array", "bip_39_word_underscore_12",
                  "bip_39_word_underscore_11", "bip_39_word_underscore_10"):
        source = record.get(field)
        if source:
            phrase = source[:4] if isinstance(source, list) else re.split(r"[_\s-]+", source.lower())[:4]
            if len(phrase) != 4 or not all(word in words for word in phrase):
                raise ValueError(f"Invalid four-word label in {field}")
            return alpha, "_".join(phrase)
    entropy = int(digest, 16)
    return alpha, "_".join(words[(entropy >> shift) & 2047] for shift in (117, 106, 95, 84))
