from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Literal

import polars as pl

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(
    r"(?<!\d)(?:\+\d{1,3}[\s.-]?)?(?:\(\d{3,4}\)|\d{3,4})[\s.-]\d{3}[\s.-]\d{2,4}(?:[\s.-]\d{2})?(?!\d)"
)
IPV4_RE = re.compile(
    r"\b(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\b"
)
SECRET_RE = re.compile(
    r"\b(?:sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{10,})\b"
)
CARD_CANDIDATE_RE = re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)")
INN_RE = re.compile(r"(?<!\d)(?:\d{10}|\d{12})(?!\d)")
SNILS_RE = re.compile(r"(?<!\d)\d{3}[- ]?\d{3}[- ]?\d{3}[- ]?\d{2}(?!\d)")

MaskMode = Literal["token", "mask", "hash"]


def _luhn_valid(digits: str) -> bool:
    """Проверяет номер карты по алгоритму Луна, чтобы отсеять обычные ID."""
    if not (13 <= len(digits) <= 19):
        return False
    total = 0
    reverse_digits = digits[::-1]
    for idx, ch in enumerate(reverse_digits):
        n = int(ch)
        if idx % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def _inn_valid(digits: str) -> bool:
    """Проверяет контрольную сумму ИНН (10 цифр для юрлиц, 12 для физлиц/ИП)."""
    if not digits.isdigit():
        return False
    nums = [int(c) for c in digits]
    if len(nums) == 10:
        weights = (2, 4, 10, 3, 5, 9, 4, 6, 8)
        ctrl = (sum(w * n for w, n in zip(weights, nums[:9])) % 11) % 10
        return ctrl == nums[9]
    if len(nums) == 12:
        w11 = (7, 2, 4, 10, 3, 5, 9, 4, 6, 8)
        w12 = (3, 7, 2, 4, 10, 3, 5, 9, 4, 6, 8)
        c11 = (sum(w * n for w, n in zip(w11, nums[:10])) % 11) % 10
        c12 = (sum(w * n for w, n in zip(w12, nums[:11])) % 11) % 10
        return c11 == nums[10] and c12 == nums[11]
    return False


def _snils_valid(raw: str) -> bool:
    """Проверяет контрольное число СНИЛС (11 цифр)."""
    digits = re.sub(r"[- ]", "", raw)
    if len(digits) != 11 or not digits.isdigit():
        return False
    num_part, ctrl_part = digits[:9], int(digits[9:])
    if num_part <= "001001998":
        return False
    total = sum(int(d) * (9 - i) for i, d in enumerate(num_part))
    if total < 100:
        calc = total
    elif total in (100, 101):
        calc = 0
    else:
        calc = total % 101
        if calc == 100:
            calc = 0
    return calc == ctrl_part


def _init_counters(mapping: dict[str, str]) -> dict[str, int]:
    """Восстанавливает максимальные счетчики токенов из существующего mapping."""
    counters: dict[str, int] = {}
    token_re = re.compile(r"^\[([A-Z]+)_(\d+)\]$")
    for token in mapping:
        m = token_re.match(token)
        if m:
            kind, num = m.group(1), int(m.group(2))
            if num > counters.get(kind, 0):
                counters[kind] = num
    return counters


def _format_replacement(
    value: str,
    kind: str,
    mode: MaskMode,
    mapping: dict[str, str],
    counters: dict[str, int],
) -> str:
    if mode == "mask":
        if kind == "EMAIL" and "@" in value:
            name, dom = value.split("@", 1)
            return f"{name[:1]}***@{dom}"
        if len(value) > 4:
            return f"***{value[-4:]}"
        return "***"

    if mode == "hash":
        digest = hashlib.sha256(value.encode("utf-8")).hexdigest()[:10]
        return f"[{kind}_{digest}]"

    for token, original in mapping.items():
        if original == value:
            return token
    counters[kind] = counters.get(kind, 0) + 1
    token = f"[{kind}_{counters[kind]:03d}]"
    mapping[token] = value
    return token


def scrub_text(
    text: str,
    mode: MaskMode = "token",
    detect_emails: bool = True,
    detect_phones: bool = True,
    detect_cards: bool = True,
    detect_ips: bool = True,
    detect_secrets: bool = True,
    detect_inn: bool = True,
    detect_snils: bool = True,
    custom_words: list[str] | None = None,
    existing_mapping: dict[str, str] | None = None,
) -> tuple[str, dict[str, str], dict[str, int]]:
    """Обезличивает произвольный текст/логи/JSON. Возвращает (текст, mapping, статистику)."""
    mapping: dict[str, str] = dict(existing_mapping) if existing_mapping else {}
    counters: dict[str, int] = _init_counters(mapping)
    stats: dict[str, int] = {}
    out = text

    def replace_pattern(pattern: re.Pattern[str], kind: str, validator=None) -> None:
        nonlocal out

        def _repl(match: re.Match[str]) -> str:
            val = match.group(0)
            if validator and not validator(val):
                return val
            stats[kind] = stats.get(kind, 0) + 1
            return _format_replacement(val, kind, mode, mapping, counters)

        out = pattern.sub(_repl, out)

    if detect_secrets:
        replace_pattern(SECRET_RE, "SECRET")
    if detect_emails:
        replace_pattern(EMAIL_RE, "EMAIL")
    if detect_cards:
        replace_pattern(CARD_CANDIDATE_RE, "CARD", lambda s: _luhn_valid(re.sub(r"[ -]", "", s)))
    if detect_snils:
        replace_pattern(SNILS_RE, "SNILS", _snils_valid)
    if detect_inn:
        replace_pattern(INN_RE, "INN", _inn_valid)
    if detect_phones:
        replace_pattern(PHONE_RE, "PHONE")
    if detect_ips:
        replace_pattern(IPV4_RE, "IP")

    if custom_words:
        for word in [w.strip() for w in custom_words if w.strip()]:
            cw_re = re.compile(re.escape(word), re.IGNORECASE)
            replace_pattern(cw_re, "CUSTOM")

    return out, mapping, stats


def restore_text(scrubbed_text: str, mapping: dict[str, str]) -> str:
    """Возвращает реальные значения вместо токенов (например, в ответе от ChatGPT)."""
    restored = scrubbed_text
    for token, original in mapping.items():
        restored = restored.replace(token, original)
    return restored


def scrub_dataframe(
    df: pl.DataFrame,
    columns: list[str],
    mode: MaskMode = "token",
    **kwargs,
) -> tuple[pl.DataFrame, dict[str, str], dict[str, int]]:
    """Применяет обезличивание к выбранным колонкам таблицы Polars."""
    mapping: dict[str, str] = {}
    total_stats: dict[str, int] = {}
    result = df

    for col in columns:
        if col not in result.columns:
            continue
        vals = result.select(pl.col(col).cast(pl.String)).to_series().to_list()
        new_vals: list[str | None] = []
        for v in vals:
            if v is None:
                new_vals.append(None)
                continue
            cleaned, mapping, st = scrub_text(v, mode=mode, existing_mapping=mapping, **kwargs)
            for k, cnt in st.items():
                total_stats[k] = total_stats.get(k, 0) + cnt
            new_vals.append(cleaned)
        result = result.with_columns(pl.Series(col, new_vals))

    return result, mapping, total_stats


def load_demo_log() -> str:
    return (
        "2026-12-01 10:14:22 ERROR Payment failed for user john.doe@acme-corp.com "
        "(phone: +1-555-234-5678, ip: 192.168.10.45)\n"
        "Card ending failed: 4532-0151-1283-0366 | Order #884920112\n"
        "Contractor: ООО Тест, ИНН 7707083893, СНИЛС 112-233-445 95\n"
        "Auth debug: OPENAI_KEY=sk-proj-abc1234567890xyz9876543210\n"
        "Support contact: Анна Петрова, anna@partner-shop.ru, +7 (999) 456-78-90"
    )


def load_table(path: Path) -> pl.DataFrame:
    ext = path.suffix.lower()
    if ext == ".parquet":
        return pl.read_parquet(path)
    if ext in {".xlsx", ".xls"}:
        return pl.read_excel(path)
    return pl.read_csv(path, encoding="utf8-lossy", ignore_errors=True)


def save_table(df: pl.DataFrame, path: Path) -> None:
    ext = path.suffix.lower()
    if ext == ".parquet":
        df.write_parquet(path)
    elif ext == ".xlsx":
        df.write_excel(path)
    else:
        with path.open("wb") as f:
            f.write(b"\xef\xbb\xbf")
            df.write_csv(f)
