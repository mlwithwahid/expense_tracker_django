from django.db import migrations


def create_other_category(apps, schema_editor):
    Category = apps.get_model('expenses', 'Category')
    Category.objects.get_or_create(
        name='Other', user=None, defaults={'icon': 'bi-three-dots', 'color': '#636E72'}
    )


def remove_other_category(apps, schema_editor):
    Category = apps.get_model('expenses', 'Category')
    Category.objects.filter(user=None, name='Other').delete()


class Migration(migrations.Migration):

    dependencies = [
        ('expenses', '0002_default_categories'),
    ]

    operations = [
        migrations.RunPython(create_other_category, remove_other_category),
    ]