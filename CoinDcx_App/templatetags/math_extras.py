from django import template

register = template.Library()

@register.filter
def subtract(value, arg):
    try:
        return value - arg
    except:
        return 0

@register.filter
def multiply(value, arg):
    try:
        return value * arg
    except:
        return 0

@register.filter(name='abs')
def abs_filter(value):
    try:
        return abs(value)
    except:
        return value
