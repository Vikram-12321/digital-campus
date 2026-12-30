import os

from django import template

register = template.Library()

@register.filter
def endswith(value, suffix):
    return str(value).lower().endswith(suffix)

@register.filter
def basename(value):
    return os.path.basename(str(value))
