from django.contrib import admin
from django.db.models import Sum

from .models import Category, Expense


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'colored_swatch', 'icon', 'owner_display', 'total_spent', 'created_at')
    list_filter = ('user',)
    search_fields = ('name',)
    ordering = ('name',)

    @admin.display(description='Color')
    def colored_swatch(self, obj):
        from django.utils.html import format_html
        return format_html(
            '<span style="display:inline-block;width:16px;height:16px;border-radius:4px;'
            'background:{}"></span> {}', obj.color, obj.color
        )

    @admin.display(description='Owner')
    def owner_display(self, obj):
        return obj.user.username if obj.user_id else 'Default (all users)'

    @admin.display(description='Total spent')
    def total_spent(self, obj):
        total = obj.expenses.aggregate(total=Sum('amount'))['total'] or 0
        return f'₹{total:,.2f}'


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ('date', 'user', 'category', 'expense_type', 'amount', 'short_description', 'created_at')
    list_filter = ('category', 'expense_type', 'date', 'user')
    search_fields = ('description', 'amount', 'user__username', 'category__name')
    date_hierarchy = 'date'
    ordering = ('-date',)
    list_per_page = 50
    autocomplete_fields = ['category']

    @admin.display(description='Description')
    def short_description(self, obj):
        return (obj.description[:40] + '…') if len(obj.description) > 40 else obj.description

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('user', 'category')
