from django import template

register = template.Library()


@register.filter
def is_starred(item):
    return bool(getattr(item, "is_starred", False))
