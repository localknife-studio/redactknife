import marimo

app = marimo.App(width="medium")


@app.cell
def _():
    import re
    import marimo as mo
    return mo, re


@app.cell
def _(mo):
    mo.md(
        """
        # 🛡️ RedactKnife Web Demo (100% In-Browser)
        Обезличьте текст и логи прямо в браузере перед отправкой в ChatGPT.  
        *Нужна очистка целых Excel/CSV-таблиц и обратная расшифровка ответов ИИ?* 👉 **[All-Access Bundle ($49)](https://polar.sh/localknife)**
        """
    )
    return


@app.cell
def _(mo):
    sample = (
        "Client: john.doe@acme.com | Phone: +1-555-234-5678\n"
        "Server IP: 10.0.4.25 | Key: sk-proj-abc1234567890xyz9876543210"
    )
    text_in = mo.ui.text_area(value=sample, label="Вставьте текст или лог:", full_width=True, rows=5)
    text_in
    return (text_in,)


@app.cell
def _(mo, re, text_in):
    out = text_in.value
    out = re.sub(r"\b(?:sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{20,})\b", "[SECRET_REDACTED]", out)
    out = re.sub(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", "[EMAIL_REDACTED]", out)
    out = re.sub(
        r"(?<!\d)(?:\+\d{1,3}[\s.-]?)?(?:\(\d{3,4}\)|\d{3,4})[\s.-]\d{3}[\s.-]\d{2,4}(?:[\s.-]\d{2})?(?!\d)",
        "[PHONE_REDACTED]",
        out,
    )
    out = re.sub(r"\b(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\b", "[IP_REDACTED]", out)
    mo.vstack([mo.md("**Безопасно для отправки в ChatGPT:**"), mo.code(out)])
    return
