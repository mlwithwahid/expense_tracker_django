# 💜 Expense Tracker

A modern, full-featured personal expense tracker built with **Django**, **Bootstrap 5**, and **Chart.js** — complete with dashboards, reports, search & filtering, PDF/CSV/Excel export, and a beautiful light/dark UI.

![Django](https://img.shields.io/badge/Django-5.2-092E20?logo=django&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![Bootstrap](https://img.shields.io/badge/Bootstrap-5.3-7952B3?logo=bootstrap&logoColor=white)

---

## ✨ Features

- **Dashboard** — total / monthly / yearly totals, recent activity, category breakdown, and interactive Chart.js visualizations (spending trend, category pie, payment-type distribution)
- **Expense CRUD** — add, edit, delete, and browse expenses with amount, category, payment type, date, and optional notes
- **Categories** — built-in defaults (Food, Travel, Shopping, Bills) plus unlimited custom categories per user, with icon + color pickers. Categories in use can't be deleted (data integrity is enforced)
- **Search & Filtering** — full-text search plus filters for category, expense type, date range, month, year, and amount range — all combinable, with sortable results and pagination
- **Reports** — monthly report (pie + daily bar chart, highest expense, category breakdown) and yearly report (month-wise bar chart, category summary, year-over-year comparison, average monthly spend)
- **Export** — download filtered expenses as CSV or Excel, and reports as PDF
- **Authentication** — registration, login/logout, password change, and password reset (console email backend by default — see below to enable real email)
- **Per-user data isolation** — every user only ever sees their own expenses and custom categories
- **Light / Dark mode** — toggle persists across sessions via `localStorage`
- **Responsive** — collapsible sidebar navigation on mobile, fully usable on any screen size
- **Django Admin** — customized admin for managing expenses/categories with search, filters, and a date hierarchy

---

## 🗂 Project Structure

```
expense_tracker_project/
├── expense_tracker/        # Project settings, root URLs
├── expenses/                # Main app
│   ├── models.py            # Category, Expense
│   ├── views.py              # Dashboard, CRUD, reports, exports
│   ├── forms.py               # ExpenseForm, CategoryForm, filters, registration
│   ├── admin.py                # Customized Django admin
│   ├── urls.py
│   ├── context_processors.py   # Injects categories into every template
│   ├── migrations/
│   │   └── 0002_default_categories.py   # Seeds Food/Travel/Shopping/Bills
│   └── tests.py                 # Automated test suite
├── templates/
│   ├── base.html                 # Sidebar + topbar shell, dark mode
│   ├── dashboard.html
│   ├── expenses/                  # list/form/delete/reports templates
│   └── registration/                # login/register/password reset/profile
├── static/
│   ├── css/style.css                # Design system (CSS variables, cards, tables)
│   └── js/main.js                     # Theme toggle, sidebar toggle, alerts
├── requirements.txt
└── manage.py
```

---

## 🚀 Getting Started

### 1. Prerequisites
- Python 3.10+
- pip

### 2. Set up a virtual environment

```bash
cd expense_tracker_project
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Run migrations

This also seeds the four default categories (Food, Travel, Shopping, Bills):

```bash
python manage.py migrate
```

### 5. Create an admin account

```bash
python manage.py createsuperuser
```

### 6. Run the development server

```bash
python manage.py runserver
```

Visit **http://127.0.0.1:8000/** — you'll land on the login page. Click **Create one** to register a new account, or sign in with the superuser you just created.

The Django admin is available at **http://127.0.0.1:8000/admin/**.

---

## ⚙️ Configuration

The app reads a few settings from environment variables (all optional, with sane local defaults baked in):

| Variable | Default | Purpose |
|---|---|---|
| `DJANGO_SECRET_KEY` | a dev key baked into `settings.py` | **Set a real secret key in production** |
| `DJANGO_DEBUG` | `True` | Set to `False` in production |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated list of allowed hosts |

Example:

```bash
export DJANGO_SECRET_KEY="a-long-random-string"
export DJANGO_DEBUG=False
export DJANGO_ALLOWED_HOSTS="yourdomain.com,www.yourdomain.com"
```

### Switching to PostgreSQL

By default the app uses SQLite (`db.sqlite3`) — nothing to configure. To move to PostgreSQL:

1. `pip install psycopg2-binary` (already listed, commented out, in `requirements.txt`)
2. In `expense_tracker/settings.py`, replace the `DATABASES` block with:

```python
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.environ.get('DB_NAME', 'expense_tracker'),
        'USER': os.environ.get('DB_USER', 'postgres'),
        'PASSWORD': os.environ.get('DB_PASSWORD', ''),
        'HOST': os.environ.get('DB_HOST', 'localhost'),
        'PORT': os.environ.get('DB_PORT', '5432'),
    }
}
```

3. Run `python manage.py migrate` again against the new database.

### Enabling real email for password reset

By default, password reset emails are printed to the console (`EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'` in `settings.py`) — perfect for local development. For production, swap it for an SMTP backend, e.g.:

```python
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.your-provider.com'
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER')
EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD')
```

---

## 🧪 Running Tests

```bash
python manage.py test expenses
```

Covers model behavior (category "in use" protection), the full expense-creation flow, validation (negative amounts are rejected), per-user data isolation, and CSV export.

---

## 📦 Deployment Notes

Before deploying to production:

1. Set `DJANGO_DEBUG=False` and configure `DJANGO_ALLOWED_HOSTS`
2. Set a real `DJANGO_SECRET_KEY`
3. Run `python manage.py collectstatic` and serve `staticfiles/` via your web server or a CDN
4. Put Django behind a production WSGI/ASGI server (gunicorn, uwsgi, daphne) — never use `runserver` in production
5. Configure a real database (PostgreSQL recommended) and a real email backend
6. Serve everything over HTTPS

---

## 🛠 Tech Stack

- **Backend:** Django 5.2, Django ORM, Django Auth
- **Database:** SQLite by default (PostgreSQL-ready)
- **Frontend:** Bootstrap 5.3, Bootstrap Icons, Chart.js 4, vanilla JS
- **Exports:** `csv` (stdlib), `openpyxl` (Excel), `reportlab` (PDF)
- **Forms:** `django-widget-tweaks` for clean Bootstrap-styled form rendering

---

## 📝 License

This project was generated as a starting point for your own use — customize freely.
