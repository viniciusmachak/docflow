"""Language-aware Jinja filters used inside the DOCX templates."""

from datetime import date

from jinja2 import Environment

_MONTHS = {
    "pt": [
        "janeiro",
        "fevereiro",
        "março",
        "abril",
        "maio",
        "junho",
        "julho",
        "agosto",
        "setembro",
        "outubro",
        "novembro",
        "dezembro",
    ],
    "en": [
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    ],
}

_CURRENCY_SYMBOLS = {"BRL": "R$", "USD": "US$", "EUR": "€"}

# Human labels for enum values, per language.
_LABELS = {
    "pt": {
        "contract_type": {
            "clt": "CLT (prazo indeterminado)",
            "pj": "prestação de serviços (PJ)",
            "internship": "estágio",
            "temporary": "contrato temporário",
        },
        "payment_status": {"pending": "Pendente", "paid": "Pago", "overdue": "Em atraso"},
        "payment_method": {
            "pix": "PIX",
            "bank_transfer": "transferência bancária",
            "cash": "dinheiro",
            "card": "cartão",
            "boleto": "boleto",
        },
    },
    "en": {
        "contract_type": {
            "clt": "permanent employment",
            "pj": "independent contractor",
            "internship": "internship",
            "temporary": "temporary contract",
        },
        "payment_status": {"pending": "Pending", "paid": "Paid", "overdue": "Overdue"},
        "payment_method": {
            "pix": "PIX instant transfer",
            "bank_transfer": "bank transfer",
            "cash": "cash",
            "card": "card",
            "boleto": "bank slip (boleto)",
        },
    },
}


def format_number(value: float | int | None, language: str, decimals: int = 2) -> str:
    if value is None:
        return ""
    text = f"{float(value):,.{decimals}f}"
    if language == "pt":  # 1,234.56 -> 1.234,56
        text = text.replace(",", "_").replace(".", ",").replace("_", ".")
    return text


def format_money(value: float | int | None, currency: str, language: str) -> str:
    if value is None:
        return ""
    symbol = _CURRENCY_SYMBOLS.get(currency, currency)
    return f"{symbol} {format_number(value, language)}"


def format_date(value: str | date | None, language: str) -> str:
    if not value:
        return ""
    day = value if isinstance(value, date) else date.fromisoformat(str(value)[:10])
    month = _MONTHS[language][day.month - 1]
    if language == "pt":
        return f"{day.day} de {month} de {day.year}"
    return f"{month} {day.day}, {day.year}"


def label(value: str | None, field: str, language: str) -> str:
    if value is None:
        return ""
    return _LABELS.get(language, {}).get(field, {}).get(value, value)


def jinja_environment(language: str) -> Environment:
    env = Environment(autoescape=True)
    env.filters["money"] = lambda value, currency="BRL": format_money(value, currency, language)
    env.filters["number"] = lambda value, decimals=2: format_number(value, language, decimals)
    env.filters["date"] = lambda value: format_date(value, language)
    env.filters["label"] = lambda value, field: label(value, field, language)
    return env
