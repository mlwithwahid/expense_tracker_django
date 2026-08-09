import calendar
import csv
import json
from datetime import date
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from .forms import CategoryForm, ExpenseFilterForm, ExpenseForm, ImportRowFormSet, ImportUploadForm, RegisterForm
from .imports import parse_import_file
from .models import Category, Expense

MONTH_NAMES = ['', 'January', 'February', 'March', 'April', 'May', 'June',
               'July', 'August', 'September', 'October', 'November', 'December']


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

def register_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f'Welcome aboard, {user.first_name or user.username}! Your account is ready.')
            return redirect('dashboard')
    else:
        form = RegisterForm()
    return render(request, 'registration/register.html', {'form': form})


@login_required
def profile_view(request):
    total_expenses = Expense.objects.filter(user=request.user).count()
    total_categories = Category.objects.filter(Q(user=request.user)).count()
    member_since = request.user.date_joined
    return render(request, 'registration/profile.html', {
        'total_expenses': total_expenses,
        'total_categories': total_categories,
        'member_since': member_since,
    })


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

@login_required
def dashboard(request):
    user = request.user
    today = timezone.localdate()
    expenses_qs = Expense.objects.filter(user=user)

    total_expenses = expenses_qs.aggregate(total=Sum('amount'))['total'] or Decimal('0')

    month_expenses = expenses_qs.filter(date__year=today.year, date__month=today.month)
    month_total = month_expenses.aggregate(total=Sum('amount'))['total'] or Decimal('0')

    year_expenses = expenses_qs.filter(date__year=today.year)
    year_total = year_expenses.aggregate(total=Sum('amount'))['total'] or Decimal('0')

    recent_transactions = expenses_qs.select_related('category')[:8]

    # Category summary cards for the current month
    category_summary = (
        month_expenses.values('category__name', 'category__color', 'category__icon')
        .annotate(total=Sum('amount'), count=Count('id'))
        .order_by('-total')[:6]
    )
    category_summary = list(category_summary)
    for row in category_summary:
        row['percent'] = float(row['total']) / float(month_total) * 100 if month_total else 0

    # --- Chart data ---
    # 1. Monthly trend: last 6 months (including current)
    trend_labels, trend_values = [], []
    year_cursor, month_cursor = today.year, today.month
    months_back = []
    for i in range(5, -1, -1):
        m = month_cursor - i
        y = year_cursor
        while m <= 0:
            m += 12
            y -= 1
        months_back.append((y, m))
    for y, m in months_back:
        total = expenses_qs.filter(date__year=y, date__month=m).aggregate(t=Sum('amount'))['t'] or 0
        trend_labels.append(f'{MONTH_NAMES[m][:3]} {y}')
        trend_values.append(float(total))

    # 2. Category-wise pie (current month)
    pie_qs = (
        month_expenses.values('category__name', 'category__color')
        .annotate(total=Sum('amount'))
        .order_by('-total')
    )
    pie_labels = [row['category__name'] for row in pie_qs]
    pie_values = [float(row['total']) for row in pie_qs]
    pie_colors = [row['category__color'] for row in pie_qs]

    # 3. Expense type distribution (current month)
    type_qs = (
        month_expenses.values('expense_type')
        .annotate(total=Sum('amount'))
        .order_by('-total')
    )
    type_dict = dict(Expense.EXPENSE_TYPE_CHOICES)
    type_labels = [type_dict.get(row['expense_type'], row['expense_type']) for row in type_qs]
    type_values = [float(row['total']) for row in type_qs]

    context = {
        'total_expenses': total_expenses,
        'month_total': month_total,
        'year_total': year_total,
        'recent_transactions': recent_transactions,
        'category_summary': category_summary,
        'current_month_name': MONTH_NAMES[today.month],
        'current_year': today.year,
        'transaction_count': expenses_qs.count(),
        'chart_trend': json.dumps({'labels': trend_labels, 'values': trend_values}),
        'chart_pie': json.dumps({'labels': pie_labels, 'values': pie_values, 'colors': pie_colors}),
        'chart_type': json.dumps({'labels': type_labels, 'values': type_values}),
        'has_month_data': bool(pie_values),
    }
    return render(request, 'dashboard.html', context)


# ---------------------------------------------------------------------------
# Expense CRUD
# ---------------------------------------------------------------------------

def _apply_filters(request, base_qs):
    """Shared filter/search/sort logic used by list + all export views."""
    years = sorted({d.year for d in base_qs.dates('date', 'year')}, reverse=True)
    form = ExpenseFilterForm(request.GET or None, user=request.user, years=years)
    qs = base_qs

    if form.is_valid():
        data = form.cleaned_data
        query = data.get('q')
        if query:
            qs = qs.filter(
                Q(description__icontains=query)
                | Q(category__name__icontains=query)
                | Q(expense_type__icontains=query)
                | Q(amount__icontains=query)
                | Q(date__icontains=query)
            )
        if data.get('category'):
            qs = qs.filter(category=data['category'])
        if data.get('expense_type'):
            qs = qs.filter(expense_type=data['expense_type'])
        if data.get('date_from'):
            qs = qs.filter(date__gte=data['date_from'])
        if data.get('date_to'):
            qs = qs.filter(date__lte=data['date_to'])
        if data.get('month'):
            qs = qs.filter(date__month=int(data['month']))
        if data.get('year'):
            qs = qs.filter(date__year=int(data['year']))
        if data.get('amount_min') is not None:
            qs = qs.filter(amount__gte=data['amount_min'])
        if data.get('amount_max') is not None:
            qs = qs.filter(amount__lte=data['amount_max'])
        sort = data.get('sort') or '-date'
        qs = qs.order_by(sort, '-created_at')
    else:
        qs = qs.order_by('-date', '-created_at')

    return qs, form


@login_required
def expense_list(request):
    base_qs = Expense.objects.filter(user=request.user).select_related('category')
    qs, form = _apply_filters(request, base_qs)

    total_filtered = qs.aggregate(total=Sum('amount'))['total'] or Decimal('0')

    paginator = Paginator(qs, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    # Preserve querystring (minus 'page') for pagination links
    querydict = request.GET.copy()
    querydict.pop('page', None)
    query_string = querydict.urlencode()

    return render(request, 'expenses/expense_list.html', {
        'page_obj': page_obj,
        'form': form,
        'total_filtered': total_filtered,
        'result_count': qs.count(),
        'query_string': query_string,
    })


@login_required
def expense_create(request):
    if request.method == 'POST':
        form = ExpenseForm(request.POST, user=request.user)
        if form.is_valid():
            expense = form.save(commit=False)
            expense.user = request.user
            expense.save()
            messages.success(request, 'Expense added successfully.')
            return redirect('expense_list')
    else:
        form = ExpenseForm(user=request.user, initial={'date': timezone.localdate()})
    return render(request, 'expenses/expense_form.html', {'form': form, 'title': 'Add Expense'})


@login_required
def expense_update(request, pk):
    expense = get_object_or_404(Expense, pk=pk, user=request.user)
    if request.method == 'POST':
        form = ExpenseForm(request.POST, instance=expense, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Expense updated successfully.')
            return redirect('expense_list')
    else:
        form = ExpenseForm(instance=expense, user=request.user)
    return render(request, 'expenses/expense_form.html', {'form': form, 'title': 'Edit Expense', 'expense': expense})


@login_required
def expense_delete(request, pk):
    expense = get_object_or_404(Expense, pk=pk, user=request.user)
    if request.method == 'POST':
        expense.delete()
        messages.success(request, 'Expense deleted.')
        return redirect('expense_list')
    return render(request, 'expenses/expense_confirm_delete.html', {'expense': expense})


# ---------------------------------------------------------------------------
# Bulk import (CSV / Excel)
# ---------------------------------------------------------------------------

IMPORT_SESSION_KEY = 'expense_import_rows'


@login_required
def expense_import_upload(request):
    if request.method == 'POST':
        form = ImportUploadForm(request.POST, request.FILES)
        if form.is_valid():
            try:
                rows, skipped = parse_import_file(form.cleaned_data['file'], request.user)
            except ValueError as e:
                messages.error(request, str(e))
                return render(request, 'expenses/expense_import_upload.html', {'form': form})

            if not rows:
                messages.error(
                    request,
                    "Couldn't find any valid rows in that file. Double-check the Date and Amount columns."
                )
                return render(request, 'expenses/expense_import_upload.html', {'form': form})

            request.session[IMPORT_SESSION_KEY] = rows
            if skipped:
                messages.warning(
                    request,
                    f'{skipped} row(s) were skipped (missing/invalid date or amount).'
                )
            messages.success(
                request,
                f'{len(rows)} row(s) parsed. Review the categories below, then confirm.'
            )
            return redirect('expense_import_preview')
    else:
        form = ImportUploadForm()
    return render(request, 'expenses/expense_import_upload.html', {'form': form})


@login_required
def expense_import_preview(request):
    rows = request.session.get(IMPORT_SESSION_KEY)
    if not rows:
        messages.error(request, 'No import in progress. Please upload a file first.')
        return redirect('expense_import_upload')

    if request.method == 'POST':
        formset = ImportRowFormSet(request.POST, form_kwargs={'user': request.user})
        if formset.is_valid():
            new_expenses = []
            for row_form in formset:
                data = row_form.cleaned_data
                if not data or not data.get('include'):
                    continue
                new_expenses.append(Expense(
                    user=request.user,
                    amount=data['amount'],
                    category=data['category'],
                    expense_type=data['expense_type'],
                    date=data['date'],
                    description=data.get('description', ''),
                ))
            if new_expenses:
                Expense.objects.bulk_create(new_expenses)
            del request.session[IMPORT_SESSION_KEY]
            messages.success(request, f'Imported {len(new_expenses)} expense(s).')
            return redirect('expense_list')
    else:
        formset = ImportRowFormSet(initial=rows, form_kwargs={'user': request.user})

    return render(request, 'expenses/expense_import_preview.html', {
        'formset': formset,
        'row_count': len(rows),
    })


# ---------------------------------------------------------------------------
# Category CRUD
# ---------------------------------------------------------------------------

@login_required
def category_list(request):
    categories = Category.objects.filter(Q(user=request.user) | Q(user__isnull=True)).annotate(
        expense_count=Count('expenses')
    ).order_by('name')
    return render(request, 'expenses/category_list.html', {'categories': categories})


@login_required
def category_create(request):
    if request.method == 'POST':
        form = CategoryForm(request.POST, user=request.user)
        if form.is_valid():
            category = form.save(commit=False)
            category.user = request.user
            category.save()
            messages.success(request, f'Category "{category.name}" created.')
            return redirect('category_list')
    else:
        form = CategoryForm(user=request.user)
    return render(request, 'expenses/category_form.html', {'form': form, 'title': 'Add Category'})


@login_required
def category_update(request, pk):
    category = get_object_or_404(Category, pk=pk, user=request.user)
    if request.method == 'POST':
        form = CategoryForm(request.POST, instance=category, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Category updated.')
            return redirect('category_list')
    else:
        form = CategoryForm(instance=category, user=request.user)
    return render(request, 'expenses/category_form.html', {'form': form, 'title': 'Edit Category', 'category': category})


@login_required
def category_delete(request, pk):
    category = get_object_or_404(Category, pk=pk, user=request.user)
    if category.is_in_use():
        messages.error(request, f'"{category.name}" is used by existing expenses and cannot be deleted.')
        return redirect('category_list')
    if request.method == 'POST':
        category.delete()
        messages.success(request, 'Category deleted.')
        return redirect('category_list')
    return render(request, 'expenses/category_confirm_delete.html', {'category': category})


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------

@login_required
def monthly_report(request, year=None, month=None):
    today = timezone.localdate()
    year = int(year) if year else today.year
    month = int(month) if month else today.month

    qs = Expense.objects.filter(user=request.user, date__year=year, date__month=month).select_related('category')
    total = qs.aggregate(t=Sum('amount'))['t'] or Decimal('0')
    count = qs.count()
    highest = qs.order_by('-amount').first()

    category_breakdown = list(
        qs.values('category__name', 'category__color').annotate(total=Sum('amount')).order_by('-total')
    )
    for row in category_breakdown:
        row['percent'] = float(row['total']) / float(total) * 100 if total else 0

    day_breakdown = (
        qs.values('date').annotate(total=Sum('amount')).order_by('date')
    )
    day_labels = [row['date'].strftime('%d %b') for row in day_breakdown]
    day_values = [float(row['total']) for row in day_breakdown]

    # Navigation to prev/next month
    prev_month, prev_year = (month - 1, year) if month > 1 else (12, year - 1)
    next_month, next_year = (month + 1, year) if month < 12 else (1, year + 1)

    context = {
        'year': year,
        'month': month,
        'month_name': MONTH_NAMES[month],
        'total': total,
        'count': count,
        'highest': highest,
        'category_breakdown': category_breakdown,
        'chart_pie': json.dumps({
            'labels': [r['category__name'] for r in category_breakdown],
            'values': [float(r['total']) for r in category_breakdown],
            'colors': [r['category__color'] for r in category_breakdown],
        }),
        'chart_bar': json.dumps({'labels': day_labels, 'values': day_values}),
        'prev_month': prev_month, 'prev_year': prev_year,
        'next_month': next_month, 'next_year': next_year,
        'is_current_month': (year == today.year and month == today.month),
        'expenses': qs.order_by('-date')[:100],
    }
    return render(request, 'expenses/monthly_report.html', context)


@login_required
def yearly_report(request, year=None):
    today = timezone.localdate()
    year = int(year) if year else today.year

    qs = Expense.objects.filter(user=request.user, date__year=year)
    total = qs.aggregate(t=Sum('amount'))['t'] or Decimal('0')

    month_totals = []
    for m in range(1, 13):
        t = qs.filter(date__month=m).aggregate(t=Sum('amount'))['t'] or 0
        month_totals.append(float(t))

    months_with_data = sum(1 for t in month_totals if t > 0)
    average_monthly = (total / months_with_data) if months_with_data else Decimal('0')
    highest_month_index = month_totals.index(max(month_totals)) if any(month_totals) else None
    highest_month_name = MONTH_NAMES[highest_month_index + 1] if highest_month_index is not None else None

    category_summary = list(
        qs.values('category__name', 'category__color').annotate(total=Sum('amount')).order_by('-total')
    )
    for row in category_summary:
        row['percent'] = float(row['total']) / float(total) * 100 if total else 0

    # Year-over-year comparison (last 3 years including current)
    yoy_labels, yoy_values = [], []
    for y in range(year - 2, year + 1):
        t = Expense.objects.filter(user=request.user, date__year=y).aggregate(t=Sum('amount'))['t'] or 0
        yoy_labels.append(str(y))
        yoy_values.append(float(t))

    context = {
        'year': year,
        'total': total,
        'month_labels': json.dumps([MONTH_NAMES[m][:3] for m in range(1, 13)]),
        'month_values': json.dumps(month_totals),
        'average_monthly': average_monthly,
        'highest_month_name': highest_month_name,
        'highest_month_value': max(month_totals) if month_totals else 0,
        'category_summary': category_summary,
        'chart_category': json.dumps({
            'labels': [r['category__name'] for r in category_summary],
            'values': [float(r['total']) for r in category_summary],
            'colors': [r['category__color'] for r in category_summary],
        }),
        'chart_yoy': json.dumps({'labels': yoy_labels, 'values': yoy_values}),
        'transaction_count': qs.count(),
    }
    return render(request, 'expenses/yearly_report.html', context)


# ---------------------------------------------------------------------------
# Exports
# ---------------------------------------------------------------------------

@login_required
def export_expenses_csv(request):
    base_qs = Expense.objects.filter(user=request.user).select_related('category')
    qs, _ = _apply_filters(request, base_qs)

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="expenses.csv"'
    writer = csv.writer(response)
    writer.writerow(['Date', 'Category', 'Expense Type', 'Amount', 'Description'])
    for e in qs:
        writer.writerow([e.date, e.category.name, e.get_expense_type_display(), e.amount, e.description])
    return response


@login_required
def export_expenses_excel(request):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    base_qs = Expense.objects.filter(user=request.user).select_related('category')
    qs, _ = _apply_filters(request, base_qs)

    wb = Workbook()
    ws = wb.active
    ws.title = 'Expenses'

    headers = ['Date', 'Category', 'Expense Type', 'Amount', 'Description']
    ws.append(headers)
    header_fill = PatternFill(start_color='6C5CE7', end_color='6C5CE7', fill_type='solid')
    for col_num, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_num)
        cell.font = Font(bold=True, color='FFFFFF')
        cell.fill = header_fill

    total = Decimal('0')
    for e in qs:
        ws.append([e.date.strftime('%Y-%m-%d'), e.category.name, e.get_expense_type_display(),
                   float(e.amount), e.description])
        total += e.amount

    ws.append([])
    ws.append(['', '', '', 'Total', float(total)])
    ws.cell(row=ws.max_row, column=4).font = Font(bold=True)
    ws.cell(row=ws.max_row, column=5).font = Font(bold=True)

    for i, width in enumerate([12, 18, 16, 14, 40], 1):
        ws.column_dimensions[get_column_letter(i)].width = width

    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = 'attachment; filename="expenses.xlsx"'
    wb.save(response)
    return response


def _build_pdf_response(filename, title, subtitle, table_rows, table_header, total_label, total_value):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet

    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'

    doc = SimpleDocTemplate(response, pagesize=A4, topMargin=20 * mm, bottomMargin=20 * mm)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(title, styles['Title']),
        Paragraph(subtitle, styles['Normal']),
        Spacer(1, 10 * mm),
    ]

    data = [table_header] + table_rows
    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#6C5CE7')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#DDDDDD')),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F7F7FB')]),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 8 * mm))
    elements.append(Paragraph(f'<b>{total_label}: {total_value}</b>', styles['Heading3']))

    doc.build(elements)
    return response


@login_required
def export_monthly_report_pdf(request, year, month):
    year, month = int(year), int(month)
    qs = Expense.objects.filter(user=request.user, date__year=year, date__month=month).select_related('category').order_by('date')
    total = qs.aggregate(t=Sum('amount'))['t'] or Decimal('0')
    rows = [[e.date.strftime('%d %b %Y'), e.category.name, e.get_expense_type_display(),
             f'₹{e.amount:,.2f}', e.description or '-'] for e in qs]
    return _build_pdf_response(
        f'monthly_report_{year}_{month:02d}.pdf',
        f'Monthly Expense Report — {MONTH_NAMES[month]} {year}',
        f'{qs.count()} transactions',
        rows,
        ['Date', 'Category', 'Type', 'Amount', 'Description'],
        'Total spent', f'₹{total:,.2f}',
    )


@login_required
def export_yearly_report_pdf(request, year):
    year = int(year)
    qs = Expense.objects.filter(user=request.user, date__year=year)
    total = qs.aggregate(t=Sum('amount'))['t'] or Decimal('0')
    rows = []
    for m in range(1, 13):
        m_total = qs.filter(date__month=m).aggregate(t=Sum('amount'))['t'] or 0
        rows.append([MONTH_NAMES[m], str(qs.filter(date__month=m).count()), f'₹{m_total:,.2f}'])
    return _build_pdf_response(
        f'yearly_report_{year}.pdf',
        f'Yearly Expense Report — {year}',
        f'{qs.count()} transactions across the year',
        rows,
        ['Month', 'Transactions', 'Amount'],
        'Total spent', f'₹{total:,.2f}',
    )