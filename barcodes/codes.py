"""The number inside a client barcode."""
import re
import secrets

# The letters keep a scan from ever being mistaken for a typed phone number.
PREFIX = 'MHH'
DIGITS = 12
CODE_PATTERN = re.compile(rf'{PREFIX}\d{{{DIGITS}}}')


def new_code():
    """Random, so it says nothing about the client and cannot be guessed from another one."""
    return f'{PREFIX}{secrets.randbelow(10 ** DIGITS):0{DIGITS}d}'


def shown_code(code):
    """The Client ID people see on their card."""
    return code.replace(PREFIX, f'{PREFIX}-', 1)


def clean_code(value):
    """Return a well-formed code, or '' if this is not one of ours."""
    code = re.sub(r'[\s-]', '', str(value or '')).upper()
    return code if CODE_PATTERN.fullmatch(code) else ''
