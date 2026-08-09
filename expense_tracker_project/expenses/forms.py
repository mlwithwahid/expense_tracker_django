from decimal import Decimal

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.db.models import Q

from .models import Category, Expense


class DateInput(forms.DateInput):
    input_type = 'date'


class ExpenseForm(forms.ModelForm):
    class Meta:
        model = Expense
        fields = ['amount', 'category', 'expense_type', 'date', 'description']
        widgets = {
            'date': DateInput(),
            'description': forms.TextInput(attrs={'placeholder': 'Optional note (e.g. lunch with team)'}),
            'amount': forms.NumberInput(attrs={'step': '0.01', 'min': '0.01', 'placeholder': '0.00'}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            self.fields['category'].queryset = Category.objects.filter(
                Q(user=user) | Q(user__isnull=True)
            ).order_by('name')
        for name, field in self.fields.items():
            existing = field.widget.attrs.get('class', '')
            if isinstance(field.widget, (forms.CheckboxInput,)):
                field.widget.attrs['class'] = (existing + ' form-check-input').strip()
            elif isinstance(field.widget, forms.Select):
                field.widget.attrs['class'] = (existing + ' form-select').strip()
            else:
                field.widget.attrs['class'] = (existing + ' form-control').strip()

    def clean_amount(self):
        amount = self.cleaned_data['amount']
        if amount is None or amount <= 0:
            raise forms.ValidationError('Amount must be a positive number.')
        return amount


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ['name', 'icon', 'color']

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            existing = field.widget.attrs.get('class', '')
            if isinstance(field.widget, forms.Select):
                field.widget.attrs['class'] = (existing + ' form-select').strip()
            else:
                field.widget.attrs['class'] = (existing + ' form-control').strip()

    def clean_name(self):
        name = self.cleaned_data['name'].strip()
        if not name:
            raise forms.ValidationError('Category name is required.')
        qs = Category.objects.filter(name__iexact=name).filter(
            Q(user=self.user) | Q(user__isnull=True)
        )
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError('A category with this name already exists.')
        return name


class ExpenseFilterForm(forms.Form):
    q = forms.CharField(required=False, label='Search')
    category = forms.ModelChoiceField(queryset=Category.objects.none(), required=False)
    expense_type = forms.ChoiceField(
        choices=[('', 'All types')] + list(Expense.EXPENSE_TYPE_CHOICES), required=False
    )
    date_from = forms.DateField(required=False, widget=DateInput())
    date_to = forms.DateField(required=False, widget=DateInput())
    month = forms.ChoiceField(
        choices=[('', 'All months')] + [(str(i), name) for i, name in enumerate(
            ['January', 'February', 'March', 'April', 'May', 'June',
             'July', 'August', 'September', 'October', 'November', 'December'], start=1
        )],
        required=False,
    )
    year = forms.ChoiceField(required=False, choices=[])
    amount_min = forms.DecimalField(required=False, min_value=0)
    amount_max = forms.DecimalField(required=False, min_value=0)
    sort = forms.ChoiceField(
        required=False,
        choices=[
            ('-date', 'Date (newest first)'),
            ('date', 'Date (oldest first)'),
            ('-amount', 'Amount (high to low)'),
            ('amount', 'Amount (low to high)'),
            ('category__name', 'Category (A-Z)'),
        ],
    )

    def __init__(self, *args, user=None, years=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            self.fields['category'].queryset = Category.objects.filter(
                Q(user=user) | Q(user__isnull=True)
            ).order_by('name')
        year_choices = [('', 'All years')]
        for y in (years or []):
            year_choices.append((str(y), str(y)))
        self.fields['year'].choices = year_choices
        for name, field in self.fields.items():
            existing = field.widget.attrs.get('class', '')
            if isinstance(field.widget, forms.Select):
                field.widget.attrs['class'] = (existing + ' form-select form-select-sm').strip()
            else:
                field.widget.attrs['class'] = (existing + ' form-control form-control-sm').strip()


class ImportUploadForm(forms.Form):
    file = forms.FileField(
        label='Bills / statement file',
        help_text='CSV or Excel (.xlsx) file with at least Date and Amount columns.',
        widget=forms.ClearableFileInput(attrs={'accept': '.csv,.xlsx,.xlsm', 'class': 'form-control'}),
    )

    def clean_file(self):
        f = self.cleaned_data['file']
        if not f.name.lower().endswith(('.csv', '.xlsx', '.xlsm')):
            raise forms.ValidationError('Please upload a .csv or .xlsx file.')
        if f.size > 5 * 1024 * 1024:
            raise forms.ValidationError('File is too large (max 5 MB).')
        return f


class ImportRowForm(forms.Form):
    include = forms.BooleanField(required=False, initial=True)
    date = forms.DateField(widget=DateInput(attrs={'class': 'form-control form-control-sm'}))
    amount = forms.DecimalField(
        min_value=Decimal('0.01'),
        widget=forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control form-control-sm'}),
    )
    category = forms.ModelChoiceField(
        queryset=Category.objects.none(),
        widget=forms.Select(attrs={'class': 'form-select form-select-sm'}),
    )
    expense_type = forms.ChoiceField(
        choices=Expense.EXPENSE_TYPE_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select form-select-sm'}),
    )
    description = forms.CharField(
        required=False, max_length=255,
        widget=forms.TextInput(attrs={'class': 'form-control form-control-sm'}),
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            self.fields['category'].queryset = Category.objects.filter(
                Q(user=user) | Q(user__isnull=True)
            ).order_by('name')
        self.fields['include'].widget.attrs['class'] = 'form-check-input'


ImportRowFormSet = forms.formset_factory(ImportRowForm, extra=0)


class RegisterForm(UserCreationForm):
    email = forms.EmailField(required=True)
    first_name = forms.CharField(required=False, max_length=150)
    last_name = forms.CharField(required=False, max_length=150)

    class Meta:
        model = User
        fields = ['username', 'first_name', 'last_name', 'email', 'password1', 'password2']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            field.widget.attrs['class'] = 'form-control'

    def clean_email(self):
        email = self.cleaned_data['email']
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('A user with this email already exists.')
        return email