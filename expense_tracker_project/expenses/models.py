from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.urls import reverse


class Category(models.Model):
    """
    Expense category. Categories with user=None are 'default' categories
    visible to everyone (Food, Travel, Shopping, Bills). Categories with a
    user set are custom categories created by that specific user.
    """

    ICON_CHOICES = [
        ('bi-cup-hot', 'Food & Drink'),
        ('bi-airplane', 'Travel'),
        ('bi-bag', 'Shopping'),
        ('bi-receipt', 'Bills & Utilities'),
        ('bi-heart-pulse', 'Health'),
        ('bi-mortarboard', 'Education'),
        ('bi-controller', 'Entertainment'),
        ('bi-house', 'Home & Rent'),
        ('bi-car-front', 'Transport'),
        ('bi-gift', 'Gifts & Donations'),
        ('bi-piggy-bank', 'Savings & Investment'),
        ('bi-three-dots', 'Other'),
    ]

    COLOR_CHOICES = [
        ('#6C5CE7', 'Violet'),
        ('#00B894', 'Emerald'),
        ('#0984E3', 'Sky Blue'),
        ('#E17055', 'Terracotta'),
        ('#FDCB6E', 'Amber'),
        ('#E84393', 'Pink'),
        ('#00CEC9', 'Teal'),
        ('#636E72', 'Slate'),
    ]

    name = models.CharField(max_length=60)
    icon = models.CharField(max_length=40, choices=ICON_CHOICES, default='bi-three-dots')
    color = models.CharField(max_length=10, choices=COLOR_CHOICES, default='#6C5CE7')
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='categories',
        null=True,
        blank=True,
        help_text='Leave blank for a global/default category.',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = 'Categories'
        ordering = ['name']
        constraints = [
            models.UniqueConstraint(fields=['name', 'user'], name='unique_category_per_user'),
        ]

    def __str__(self):
        return self.name

    @property
    def is_default(self):
        return self.user_id is None

    def is_in_use(self):
        return self.expenses.exists()


class Expense(models.Model):
    CASH = 'cash'
    CREDIT_CARD = 'credit_card'
    DEBIT_CARD = 'debit_card'
    UPI = 'upi'
    BANK_TRANSFER = 'bank_transfer'
    OTHER = 'other'

    EXPENSE_TYPE_CHOICES = [
        (CASH, 'Cash'),
        (CREDIT_CARD, 'Credit Card'),
        (DEBIT_CARD, 'Debit Card'),
        (UPI, 'UPI'),
        (BANK_TRANSFER, 'Bank Transfer'),
        (OTHER, 'Other'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='expenses',
    )
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'), message='Amount must be greater than zero.')],
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name='expenses',
    )
    expense_type = models.CharField(max_length=20, choices=EXPENSE_TYPE_CHOICES, default=CASH)
    date = models.DateField()
    description = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-date', '-created_at']
        indexes = [
            models.Index(fields=['user', 'date']),
            models.Index(fields=['user', 'category']),
        ]

    def __str__(self):
        return f'{self.category} - {self.amount} on {self.date}'

    def get_absolute_url(self):
        return reverse('expense_detail', kwargs={'pk': self.pk})
