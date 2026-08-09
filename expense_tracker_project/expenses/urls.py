from django.urls import path

from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),

    # Expenses
    path('expenses/', views.expense_list, name='expense_list'),
    path('expenses/add/', views.expense_create, name='expense_create'),
    path('expenses/<int:pk>/edit/', views.expense_update, name='expense_update'),
    path('expenses/<int:pk>/delete/', views.expense_delete, name='expense_delete'),
    path('expenses/export/csv/', views.export_expenses_csv, name='export_expenses_csv'),
    path('expenses/export/excel/', views.export_expenses_excel, name='export_expenses_excel'),
    path('expenses/import/', views.expense_import_upload, name='expense_import_upload'),
    path('expenses/import/preview/', views.expense_import_preview, name='expense_import_preview'),

    # Categories
    path('categories/', views.category_list, name='category_list'),
    path('categories/add/', views.category_create, name='category_create'),
    path('categories/<int:pk>/edit/', views.category_update, name='category_update'),
    path('categories/<int:pk>/delete/', views.category_delete, name='category_delete'),

    # Reports
    path('reports/monthly/', views.monthly_report, name='monthly_report_current'),
    path('reports/monthly/<int:year>/<int:month>/', views.monthly_report, name='monthly_report'),
    path('reports/monthly/<int:year>/<int:month>/export/pdf/', views.export_monthly_report_pdf, name='export_monthly_report_pdf'),
    path('reports/yearly/', views.yearly_report, name='yearly_report_current'),
    path('reports/yearly/<int:year>/', views.yearly_report, name='yearly_report'),
    path('reports/yearly/<int:year>/export/pdf/', views.export_yearly_report_pdf, name='export_yearly_report_pdf'),

    # Auth extras
    path('accounts/register/', views.register_view, name='register'),
    path('accounts/profile/', views.profile_view, name='profile'),
]