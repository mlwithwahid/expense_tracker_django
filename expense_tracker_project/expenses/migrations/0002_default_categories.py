from django.db import migrations


DEFAULT_CATEGORIES = [
    ('Food', 'bi-cup-hot', '#E17055'),
    ('Travel', 'bi-airplane', '#0984E3'),
    ('Shopping', 'bi-bag', '#E84393'),
    ('Bills', 'bi-receipt', '#6C5CE7'),
]


def create_default_categories(apps, schema_editor):
    Category = apps.get_model('expenses', 'Category')
    for name, icon, color in DEFAULT_CATEGORIES:
        Category.objects.get_or_create(
            name=name, user=None, defaults={'icon': icon, 'color': color}
        )


def remove_default_categories(apps, schema_editor):
    Category = apps.get_model('expenses', 'Category')
    Category.objects.filter(
        user=None, name__in=[c[0] for c in DEFAULT_CATEGORIES]
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('expenses', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(create_default_categories, remove_default_categories),
    ]
