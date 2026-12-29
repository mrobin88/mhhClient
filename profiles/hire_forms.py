"""Checks what an employer typed, and prints it onto the real OEWD form."""
import base64
import binascii
import io
import logging
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.utils import timezone
from django.utils.dateparse import parse_date
from fpdf import FPDF
from PIL import Image
from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject

from .models import HireForm

TEMPLATE = Path(__file__).resolve().parent / 'forms' / 'oewd-employment-verification-06-26.pdf'
FONT = Path(__file__).resolve().parent.parent / 'clients' / 'fonts' / 'DejaVuSans.ttf'
MAX_SIGNATURE = 300_000

# Where each answer goes: left, bottom, right, in points from the bottom left of the page.
# The form's own box names are not used, because several are wrong (the box named
# "Covered by Unemployment Insurance" is the "Other" line, and the yes/no boxes have no name).
LINES = {
    'participant': (164, 626, 556), 'employer': (190, 592, 552), 'address': (120, 571, 554),
    'city': (101, 550, 325), 'state': (366, 550, 424), 'zip_code': (485, 550, 552),
    'job_title': (123, 509, 347), 'start_date': (432, 509, 556), 'duties': (131, 488, 553),
    'hourly_wage': (144, 468, 185), 'weekly_hours': (275, 468, 309), 'category_other': (310, 426, 524),
}
CHECKS = {
    'unsubsidized': (408, 465), 'subsidized': (490, 465),
    'regular': (185, 445), 'apprenticeship': (304, 445),
    'internship': (72, 424), 'work_based': (137, 424), 'other': (260, 424),
    'benefits_yes': (201, 403), 'benefits_no': (237, 403),
    'insurance_yes': (491, 403), 'insurance_no': (527, 403),
}


class FormError(ValueError):
    pass


def read_signature(data):
    """(name, image bytes). They draw it, or tick the box to use their typed name."""
    name = data.get('signer_name')
    name = name.strip()[:50] if isinstance(name, str) else ''
    if not name:
        raise FormError('Type your full name next to your signature.')
    if data.get('sign_typed') is True:
        return name, b''
    raw = data.get('signature')
    prefix = 'data:image/png;base64,'
    if not isinstance(raw, str) or not raw.startswith(prefix) or len(raw) > MAX_SIGNATURE:
        raise FormError('Sign in the box, or choose to use your typed name.')
    try:
        image = Image.open(io.BytesIO(base64.b64decode(raw[len(prefix):], validate=True)), formats=['PNG'])
        if image.width > 2400 or image.height > 1200:
            raise FormError('That signature image is too big.')
        image = image.convert('RGBA')
    except FormError:
        raise
    except (binascii.Error, OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise FormError('We could not read that signature. Clear it and sign again.') from None
    box = image.getchannel('A').getbbox()
    if not box or box[2] - box[0] < 15:
        raise FormError('Sign in the box, or choose to use your typed name.')
    out = io.BytesIO()
    image.crop(box).save(out, 'PNG')
    return name, out.getvalue()


def _number(data, key, label, top):
    try:
        value = Decimal(str(data.get(key)).strip().lstrip('$'))
    except InvalidOperation:
        raise FormError(f'Check the {label}.') from None
    if not value.is_finite() or not 0 < value <= top:
        raise FormError(f'Check the {label}.')
    return round(value, 2 if key == 'hourly_wage' else 1)


def read_form(data):
    values = {}
    for key, label in (
        ('address', 'address'), ('city', 'city'), ('zip_code', 'zip code'),
        ('job_title', 'job title'), ('duties', 'job duties'),
    ):
        value = data.get(key)
        value = ' '.join(value.split()) if isinstance(value, str) else ''
        if not value:
            raise FormError(f'Add the {label}.')
        if len(value) > HireForm._meta.get_field(key).max_length:
            raise FormError(f'Make the {label} shorter. It has to fit on one line of the form.')
        values[key] = value
    state = str(data.get('state') or '').strip().upper()
    if len(state) != 2 or not state.isalpha():
        raise FormError('Use the two-letter state, like CA.')
    try:
        start = parse_date(str(data.get('start_date') or ''))
    except ValueError:
        start = None
    if not start or not 2000 <= start.year <= timezone.localdate().year + 2:
        raise FormError('Check the start date.')
    if data.get('employment_type') not in dict(HireForm.TYPES):
        raise FormError('Choose unsubsidized or subsidized.')
    if data.get('category') not in dict(HireForm.CATEGORIES):
        raise FormError('Choose the kind of employment.')
    other = str(data.get('category_other') or '').strip()[:60] if data['category'] == 'other' else ''
    if data['category'] == 'other' and not other:
        raise FormError('Say what kind of employment it is.')
    for key in ('benefits', 'unemployment_insurance'):
        if not isinstance(data.get(key), bool):
            raise FormError('Answer yes or no for benefits and unemployment insurance.')
        values[key] = data[key]
    return {
        **values, 'state': state, 'start_date': start,
        'hourly_wage': _number(data, 'hourly_wage', 'hourly wage', 1000),
        'weekly_hours': _number(data, 'weekly_hours', 'hours per week', 168),
        'employment_type': data['employment_type'], 'category': data['category'], 'category_other': other,
    }


def _date(value):
    return value.strftime('%m/%d/%Y')


def render(form):
    """The filled-in form as PDF bytes. Flat, so nobody can edit the answers afterwards."""
    logging.getLogger('fontTools').setLevel(logging.WARNING)
    pdf = FPDF(unit='pt', format=(612, 792))
    pdf.set_auto_page_break(False)
    pdf.add_page()
    pdf.add_font('DejaVu', '', str(FONT))

    def write(text, left, bottom, right, size=9.5):
        text = str(text)
        pdf.set_font('DejaVu', '', size)
        while size > 4.5 and pdf.get_string_width(text) > right - left:
            size -= 0.25
            pdf.set_font('DejaVu', '', size)
        pdf.text(left, 792 - bottom, text)

    def sign(image, name, left, bottom, right):
        if image:
            pdf.image(io.BytesIO(bytes(image)), x=left, y=792 - bottom - 14, w=right - left, h=17, keep_aspect_ratio=True)
        else:
            write(f'/s/ {name}', left, bottom, right, 11)

    contact = form.contact
    answers = {
        'participant': contact.client.full_name,
        'employer': contact.employer.company,
        'start_date': _date(form.start_date),
        'weekly_hours': f'{form.weekly_hours.normalize():f}',
    }
    for key, (left, bottom, right) in LINES.items():
        write(answers.get(key, getattr(form, key, '')), left, bottom, right)
    for key in (
        form.employment_type, form.category,
        'benefits_yes' if form.benefits else 'benefits_no',
        'insurance_yes' if form.unemployment_insurance else 'insurance_no',
    ):
        left, bottom = CHECKS[key]
        pdf.set_line_width(1.4)
        pdf.line(left + 2, 792 - bottom, left + 10, 784 - bottom)
        pdf.line(left + 2, 784 - bottom, left + 10, 792 - bottom)

    sign(form.signature, form.signer_name, 80, 117, 230)
    if form.signature:
        write(form.signer_name, 240, 117, 425)
    write(_date(timezone.localtime(form.signed_at)), 440, 117, 540)
    if form.provider_signed_at:
        write(f'Mission Hiring Hall, {form.provider_name}', 80, 86, 285)
        sign(form.provider_signature, form.provider_name, 292, 86, 430)
        write(_date(timezone.localtime(form.provider_signed_at)), 440, 86, 540)

    writer = PdfWriter(clone_from=PdfReader(TEMPLATE))
    page = writer.pages[0]
    page.merge_page(PdfReader(io.BytesIO(bytes(pdf.output()))).pages[0])
    page.pop(NameObject('/Annots'), None)
    writer.root_object.pop(NameObject('/AcroForm'), None)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()
