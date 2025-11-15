from django import template

register = template.Library()

@register.filter
def has_group(user, group_name: str) -> bool:
    try:
        return user.is_authenticated and user.groups.filter(name=group_name).exists()
    except Exception:
        return False

@register.filter
def inr(value):
    """Format value as INR currency"""
    try:
        return f"₹{value}"
    except:
        return value
