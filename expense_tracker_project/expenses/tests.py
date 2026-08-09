from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Category, Expense


class CategoryModelTests(TestCase):
    def test_default_category_has_no_user(self):
        cat = Category.objects.create(name='Food', user=None)
        self.assertTrue(cat.is_default)

    def test_category_in_use_detection(self):
        user = User.objects.create_user('alice', password='pass12345')
        cat = Category.objects.create(name='Travel', user=None)
        self.assertFalse(cat.is_in_use())
        Expense.objects.create(user=user, amount=Decimal('10.00'), category=cat, date=date.today())
        self.assertTrue(cat.is_in_use())


class ExpenseFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('bob', password='pass12345')
        self.category = Category.objects.create(name='Bills', user=None)
        self.client.login(username='bob', password='pass12345')

    def test_dashboard_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 302)

    def test_create_expense(self):
        response = self.client.post(reverse('expense_create'), {
            'amount': '250.00',
            'category': self.category.pk,
            'expense_type': 'upi',
            'date': str(date.today()),
            'description': 'Internet bill',
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Expense.objects.filter(user=self.user).count(), 1)

    def test_negative_amount_rejected(self):
        response = self.client.post(reverse('expense_create'), {
            'amount': '-10',
            'category': self.category.pk,
            'expense_type': 'cash',
            'date': str(date.today()),
        })
        self.assertEqual(response.status_code, 200)  # re-rendered with errors
        self.assertEqual(Expense.objects.count(), 0)

    def test_user_only_sees_own_expenses(self):
        other = User.objects.create_user('carol', password='pass12345')
        Expense.objects.create(user=other, amount=Decimal('99.00'), category=self.category, date=date.today())
        response = self.client.get(reverse('expense_list'))
        self.assertNotContains(response, '99.00')

    def test_cannot_delete_category_in_use(self):
        custom_cat = Category.objects.create(name='Custom', user=self.user)
        Expense.objects.create(user=self.user, amount=Decimal('50.00'), category=custom_cat, date=date.today())
        response = self.client.post(reverse('category_delete', args=[custom_cat.pk]), follow=True)
        self.assertTrue(Category.objects.filter(pk=custom_cat.pk).exists())

    def test_csv_export_status(self):
        response = self.client.get(reverse('export_expenses_csv'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'text/csv')
