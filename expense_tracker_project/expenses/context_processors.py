from django.db.models import Q

from .models import Category


def categories_processor(request):
    """Make the current user's available categories accessible in every template
    (used for the quick-filter dropdown in the navbar and elsewhere)."""
    if request.user.is_authenticated:
        categories = Category.objects.filter(
            Q(user=request.user) | Q(user__isnull=True)
        ).order_by('name')
        return {'nav_categories': categories}
    return {'nav_categories': []}
