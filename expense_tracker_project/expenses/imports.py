"""
Helpers for the bulk expense-import feature (CSV / Excel upload).

Parses an uploaded file into plain-dict rows, guessing a category from the
description (or from an explicit "Category" column) so the user only has
to fix the odd mismatch on the review screen instead of typing everything.
"""
import csv
import io
from datetime import datetime, date as date_cls
from decimal import Decimal, InvalidOperation

from django.db.models import Q
from openpyxl import load_workbook

from .models import Category, Expense

MAX_IMPORT_ROWS = 500

# Keyword -> category name. Checked against the description, case-insensitively.
CATEGORY_KEYWORDS = {
    'Food': [
        'swiggy', 'zomato', 'restaurant', 'food', 'cafe', 'coffee', 'dining',
        'starbucks', 'dominos', "domino's", 'pizza', 'lunch', 'dinner',
        'breakfast', 'grocery', 'groceries', 'bigbasket', 'zepto', 'blinkit', 'dmart',
    ],
    'Travel': [
        'uber', 'ola', 'irctc', 'flight', 'indigo', 'spicejet', 'train',
        'taxi', 'cab', 'rapido', 'metro', 'bus', 'airbnb', 'hotel',
        'makemytrip', 'goibibo', 'petrol', 'fuel', 'diesel',
    ],
    'Shopping': [
        'amazon', 'flipkart', 'myntra', 'ajio', 'nykaa', 'meesho', 'mall', 'shopping',
    ],
    'Bills': [
        'electricity', 'recharge', 'broadband', 'wifi', 'rent', 'insurance',
        'emi', 'loan', 'dth', 'gas bill', 'water bill', 'phone bill',
        'mobile bill', 'internet', 'bill payment',
    ],
}

DATE_FORMATS = [
    '%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y', '%m/%d/%Y',
    '%d %b %Y', '%d %B %Y', '%Y/%m/%d', '%d.%m.%Y',
]

# Header names (lowercased) we'll recognise for each logical column.
COLUMN_ALIASES = {
    'date': ['date', 'transaction date', 'txn date', 'value date'],
    'amount': ['amount', 'amt', 'debit', 'withdrawal amt', 'withdrawal amount', 'value'],
    'description': ['description', 'narration', 'particulars', 'details', 'remarks', 'note', 'notes'],
    'category': ['category', 'category name'],
    'expense_type': ['type', 'expense type', 'payment mode', 'mode'],
}


def guess_category_name(description):
    text = (description or '').lower()
    for name, keywords in CATEGORY_KEYWORDS.items():
        if any(kw in text for kw in keywords):
            return name
    return 'Other'


def _match_column(headers, target):
    aliases = COLUMN_ALIASES[target]
    for i, h in enumerate(headers):
        if (h or '').strip().lower() in aliases:
            return i
    return None


def _parse_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date_cls):
        return value
    text = str(value).strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def _parse_amount(value):
    if value is None:
        return None
    text = str(value).strip().replace('₹', '').replace(',', '').replace(' ', '')
    negative = False
    if text.startswith('(') and text.endswith(')'):
        text, negative = text[1:-1], True
    if not text:
        return None
    try:
        amount = Decimal(text)
    except InvalidOperation:
        return None
    return abs(amount) if negative else amount


def parse_import_file(uploaded_file, user):
    """
    Returns (rows, skipped_count).
    `rows` is a list of JSON-serialisable dicts ready to seed the review
    formset: {date, amount, category (pk), expense_type, description}.
    Raises ValueError with a user-friendly message on unrecoverable problems.
    """
    name = uploaded_file.name.lower()

    if name.endswith('.csv'):
        text = uploaded_file.read().decode('utf-8-sig', errors='ignore')
        rows_raw = list(csv.reader(io.StringIO(text)))
    elif name.endswith(('.xlsx', '.xlsm')):
        wb = load_workbook(uploaded_file, data_only=True)
        ws = wb.active
        rows_raw = [list(row) for row in ws.iter_rows(values_only=True)]
    else:
        raise ValueError('Unsupported file type. Please upload a .csv or .xlsx file.')

    if not rows_raw:
        return [], 0

    headers = [str(h) if h is not None else '' for h in rows_raw[0]]
    idx_date = _match_column(headers, 'date')
    idx_amount = _match_column(headers, 'amount')
    idx_description = _match_column(headers, 'description')
    idx_category = _match_column(headers, 'category')
    idx_type = _match_column(headers, 'expense_type')

    if idx_date is None or idx_amount is None:
        raise ValueError(
            "Couldn't find Date and Amount columns. Make sure the first row of "
            "your file has headers like 'Date' and 'Amount'."
        )

    available_categories = list(
        Category.objects.filter(Q(user=user) | Q(user__isnull=True))
    )
    category_by_name = {c.name.strip().lower(): c for c in available_categories}
    fallback_category = category_by_name.get('other') or (
        available_categories[0] if available_categories else None
    )

    type_lookup = {label.lower(): key for key, label in Expense.EXPENSE_TYPE_CHOICES}
    type_lookup.update({key: key for key, _ in Expense.EXPENSE_TYPE_CHOICES})

    def cell(raw, idx):
        return raw[idx] if idx is not None and idx < len(raw) else None

    rows, skipped = [], 0

    for raw in rows_raw[1:]:
        if not raw or all(c in (None, '') for c in raw):
            continue
        if len(rows) >= MAX_IMPORT_ROWS:
            skipped += 1
            continue

        parsed_date = _parse_date(cell(raw, idx_date))
        parsed_amount = _parse_amount(cell(raw, idx_amount))

        if parsed_date is None or parsed_amount is None or parsed_amount <= 0:
            skipped += 1
            continue

        description = str(cell(raw, idx_description) or '').strip()[:255]

        category_obj = None
        category_text = str(cell(raw, idx_category) or '').strip()
        if category_text:
            category_obj = category_by_name.get(category_text.lower())
        if category_obj is None:
            guessed_name = guess_category_name(description)
            category_obj = category_by_name.get(guessed_name.lower(), fallback_category)

        expense_type = 'other'
        type_text = str(cell(raw, idx_type) or '').strip().lower()
        if type_text in type_lookup:
            expense_type = type_lookup[type_text]

        rows.append({
            'date': parsed_date.isoformat(),
            'amount': str(parsed_amount),
            'category': category_obj.pk if category_obj else None,
            'expense_type': expense_type,
            'description': description,
        })

    return rows, skipped