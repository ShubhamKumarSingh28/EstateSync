"""CSV utility functions for secure export."""


def sanitize_csv_value(value):
    """Prevent CSV injection by prefixing dangerous characters with '."""
    if value is None:
        return ''
    value_str = str(value)
    if value_str and value_str[0] in ('=', '+', '-', '@'):
        return "'" + value_str
    return value_str
