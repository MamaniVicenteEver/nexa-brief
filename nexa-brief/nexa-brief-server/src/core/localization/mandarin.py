"""Shared Mandarin text comparison for editorial validation, Whisper and cues."""

from bisect import bisect_right
from decimal import Decimal
from functools import lru_cache
import re
import unicodedata


HAN = r"[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002fa1f\U00030000-\U000323af]"
_DIGITS = {ch: str(n) for n, ch in enumerate("零一二三四五六七八九")}
_DIGITS.update({"〇": "0", "两": "2", "兩": "2"})
_SMALL = {"十": 10, "百": 100, "千": 1000}
_LARGE = {"万": 10_000, "萬": 10_000, "亿": 100_000_000, "億": 100_000_000}
_DIGIT = r"[\d零〇一二两兩三四五六七八九]"
_DECIMAL = rf"(?:\d{{1,3}}(?:,\d{{3}})+|\d+|[零〇一二两兩三四五六七八九十百千]+)[.点點]{_DIGIT}+"
_CARDINAL = rf"(?:\d{{1,3}}(?:,\d{{3}})+|{_DIGIT}|十)[\d零〇一二两兩三四五六七八九十百千万萬亿億]*"
_NUMBER = rf"[-−负負]?(?:{_DECIMAL}[万萬亿億]?|{_CARDINAL})"
_LEXER = re.compile(rf"(?P<percent>百分之\s*{_NUMBER}|{_NUMBER}\s*%)|(?P<number>{_NUMBER})|{HAN}|(?:(?!{HAN})\w)+")
_FIGURES = re.compile(_NUMBER)
_DATED_MONTH = re.compile(rf"{_DIGIT}{{4}}\s*年\s*(?P<month>{_CARDINAL})\s*月")


def is_mandarin(locale: str) -> bool:
    return locale.split("-", 1)[0].lower() in {"zh", "cmn"}


def contains_han(text: str) -> bool:
    return re.search(HAN, text) is not None


def _digits(text: str) -> str:
    return "".join(_DIGITS.get(ch, ch) for ch in text)


def _integer(text: str) -> Decimal:
    total, section, digits = Decimal(0), Decimal(0), ""
    for ch in _digits(text):
        if ch.isdecimal():
            digits += ch
        elif ch in _SMALL:
            section += Decimal(digits or "1") * _SMALL[ch]
            digits = ""
        elif ch in _LARGE:
            scale = _LARGE[ch]
            value = section + Decimal(digits or "0")
            if total and scale > total:
                total = (total + value) * scale
            else:
                total += value * scale
            section, digits = Decimal(0), ""
    return total + section + Decimal(digits or "0")


def _numeric_value(text: str) -> Decimal:
    text = text.replace(",", "")
    sign = -1 if text[0] in "-−负負" else 1
    if sign < 0:
        text = text[1:]
    text = text.replace("点", ".").replace("點", ".")
    if "." not in text:
        return sign * _integer(text)
    scale = _LARGE.get(text[-1], 1)
    if scale != 1:
        text = text[:-1]
    whole, fraction = text.split(".")
    return sign * scale * (_integer(whole) + Decimal("0." + _digits(fraction)))


def numbers(text: str) -> set[Decimal]:
    """Compare years, quantities and percentages in Han or Arabic notation."""
    return {_numeric_value(m[0]) for m in _FIGURES.finditer(unicodedata.normalize("NFKC", text))}


def date_months(text: str) -> set[Decimal]:
    """Read months in calendar dates without interpreting durations as dates."""
    return {_numeric_value(m["month"]) for m in _DATED_MONTH.finditer(unicodedata.normalize("NFKC", text))}


def quantity_units(text: str) -> set[str]:
    value = unicodedata.normalize("NFKC", text).casefold()
    # Quantities qualify the unit locally. A year and an unrelated user/second
    # somewhere else in the same sentence do not represent a user count/time.
    aliases = {
        "percent": rf"{_NUMBER}\s*%|百分之\s*{_NUMBER}",
        "usd": rf"(?:美元|美金|usd|\$)\s*{_NUMBER}|{_NUMBER}\s*(?:美元|美金|usd)",
        "eur": rf"(?:欧元|歐元|eur|€)\s*{_NUMBER}|{_NUMBER}\s*(?:欧元|歐元|eur)",
        "seconds": rf"{_NUMBER}\s*秒(?![杀殺])",
        "users": rf"{_NUMBER}\s*[名位个個]?\s*(?:[日月]活[跃躍]?|注册|註冊|付费|付費)?用[户戶]",
    }
    return {name for name, pattern in aliases.items() if re.search(pattern, value)}


def _comparison(text: str):
    """Produce tokens with offsets into normalized input."""
    for match in _LEXER.finditer(text):
        token = match[0].casefold()
        if match["percent"]:
            percent = token.removeprefix("百分之").removesuffix("%").strip()
            token = f"{_numeric_value(percent).normalize():f}%"
        elif match["number"]:
            token = format(_numeric_value(token).normalize(), "f")
        elif re.fullmatch(HAN, token):
            token = simplified(token)
        yield token, match.start()


def tokens(text: str) -> list[str]:
    return [token for token, _ in _comparison(unicodedata.normalize("NFKC", text))]


def timed_tokens(words: list[dict]) -> tuple[list[str], list[int]]:
    """Keep the owning Whisper piece even if a numeral spans several pieces."""
    pieces, ends, length = [], [], 0
    for word in words:
        piece = unicodedata.normalize("NFKC", word["word"])
        pieces.append(piece)
        length += len(piece)
        ends.append(length)
    pieces_with_owners = [(token, bisect_right(ends, offset)) for token, offset in _comparison("".join(pieces))]
    return [token for token, _ in pieces_with_owners], [owner for _, owner in pieces_with_owners]


def spoken_units(text: str) -> int:
    """Han characters and Latin runs as a practical size estimate for TTS."""
    return len(re.findall(rf"{HAN}|(?:(?!{HAN})\w)+", text))


@lru_cache(maxsize=3)
def _converter(preset):
    from opencc import OpenCC

    return OpenCC(preset)


def simplified(text: str) -> str:
    return _converter("t2s").convert(text)


def traditional(text: str, *, editorial=False) -> str:
    return _converter("s2twp" if editorial else "s2tw").convert(text)
