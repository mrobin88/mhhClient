"""Checks what a client puts on their work profile."""
import io
import re
from decimal import Decimal, InvalidOperation

from django.utils import timezone
from PIL import Image, ImageOps

from .hire_forms import FormError
from .models import Job, WorkProfile

TIME = re.compile(r'([01]\d|2[0-3]):[0-5]\d')
MONTH = re.compile(r'(19|20)\d\d-(0[1-9]|1[0-2])')
MAX_PHOTO_BYTES = 15 * 1024 * 1024
PHOTO_SIZE = 480


def line(value, limit):
    return ' '.join(value.split())[:limit] if isinstance(value, str) else ''


def block(value, limit):
    return value.strip()[:limit] if isinstance(value, str) else ''


def rows(value, most):
    if not isinstance(value, list) or len(value) > most or not all(isinstance(row, dict) for row in value):
        raise FormError(f'Use a list of up to {most}.')
    return value


def words(value, most, limit=40):
    if not isinstance(value, list):
        raise FormError('That list did not come through. Try again.')
    found = {}
    for item in value:
        item = line(item, limit)
        if item:
            found.setdefault(item.lower(), item)
    if len(found) > most:
        raise FormError(f'Pick your best {most}.')
    return list(found.values())


def read_hours(value):
    """{'mon': [['09:00', '17:00']]}. An end at or before the start means the next day."""
    if not isinstance(value, dict):
        raise FormError('Check your hours.')
    hours = {}
    for day, _ in WorkProfile.DAYS:
        times = value.get(day) or []
        if not isinstance(times, list) or len(times) > 3:
            raise FormError('Use up to 3 times for each day.')
        for pair in times:
            if not (isinstance(pair, list) and len(pair) == 2
                    and all(isinstance(t, str) and TIME.fullmatch(t) for t in pair)):
                raise FormError('Pick a start and an end time for each day.')
        if times:
            hours[day] = sorted(times)
    return hours


def read_experience(value):
    result = []
    for row in rows(value, 12):
        title, company = line(row.get('title'), 80), line(row.get('company'), 80)
        start, end = row.get('start') or '', row.get('end') or ''
        if not title or not company:
            raise FormError('Add a job title and where you worked.')
        if any(month and not (isinstance(month, str) and MONTH.fullmatch(month)) for month in (start, end)):
            raise FormError('Check the dates.')
        if start and end and end < start:
            raise FormError(f'{title} ends before it starts. Check the dates.')
        result.append({
            'title': title, 'company': company, 'start': start, 'end': end, 'details': block(row.get('details'), 500)})
    # Current jobs first, then the most recent.
    return sorted(result, key=lambda row: (not row['end'], row['end'], row['start']), reverse=True)


def read_education(value):
    result = []
    for row in rows(value, 8):
        school, year = line(row.get('school'), 100), line(row.get('year'), 4)
        if not school:
            raise FormError('Add the name of the school or program.')
        if year and not (year.isdigit() and 1940 <= int(year) <= timezone.localdate().year + 6):
            raise FormError('Check the year.')
        result.append({'school': school, 'study': line(row.get('study'), 100), 'year': year})
    return result


def read_fields(value):
    picked = [key for key, _ in WorkProfile.FIELDS if isinstance(value, list) and key in value]
    if not picked:
        raise FormError('Pick at least one type of work.')
    return picked


def read_headline(value):
    headline = line(value, 100)
    if not headline:
        raise FormError('Add a short line about the work you do.')
    return headline


READERS = {
    'headline': read_headline,
    'fields': read_fields,
    'about': lambda value: block(value, 1500),
    'color': lambda value: value if value in dict(WorkProfile.COLORS) else 'orange',
    'hours': read_hours,
    'hours_note': lambda value: line(value, 120),
    'experience': read_experience,
    'education': read_education,
    'skills': lambda value: words(value, 20),
    'languages': lambda value: words(value, 8),
    'show_resume': lambda value: value is True,
}


def read_profile(data):
    """Only the sections that were sent, so each one can be saved by itself."""
    return {key: read(data[key]) for key, read in READERS.items() if key in data}


def read_pay(value, per):
    try:
        amount = Decimal(str(value).replace(',', '').replace('$', '').strip()).quantize(Decimal('0.01'))
    except InvalidOperation:
        raise FormError('Type the pay as a number, like 27 or 27.50.') from None
    low, high = (1, 500) if per == 'hour' else (1000, 1_000_000)
    if amount.is_nan() or not low <= amount <= high:
        raise FormError('Check the pay, and whether it is for each hour or each year.')
    return amount


def read_job(data):
    def pick(key, choices, problem):
        if data.get(key) not in [value for value, _ in choices]:
            raise FormError(problem)
        return data[key]

    job = {
        'title': line(data.get('title'), 80),
        'field': pick('field', WorkProfile.FIELDS, 'Pick a type of work.'),
        'kind': pick('kind', Job.KINDS, 'Pick full time, part time or temporary.'),
        'pay_per': pick('pay_per', [('hour', ''), ('year', '')], 'Pick pay for each hour or each year.'),
        'area': pick('area', Job.AREAS, 'Pick the area the job is in.'),
        'address': line(data.get('address'), 120),
        'hours': read_hours(data.get('hours')),
        'credential': line(data.get('credential'), 100),
        'details': block(data.get('details'), 1000),
    }
    if not job['title']:
        raise FormError('Add a job title.')
    if not job['hours']:
        raise FormError('Check at least one day and pick the hours.')
    job['pay_min'] = read_pay(data.get('pay_min'), job['pay_per'])
    top = data.get('pay_max')
    job['pay_max'] = None if top in (None, '') else read_pay(top, job['pay_per'])
    if job['pay_max'] is not None and job['pay_max'] < job['pay_min']:
        raise FormError('The top pay is lower than the starting pay.')
    if job['pay_max'] == job['pay_min']:
        job['pay_max'] = None
    return job


def read_photo(upload):
    """A small square JPEG. Saving it again also drops the location phones hide inside photos."""
    if not upload:
        raise FormError('Choose a photo.')
    if upload.size > MAX_PHOTO_BYTES:
        raise FormError('That photo is too big. Use one under 15 MB.')
    try:
        image = Image.open(upload, formats=['JPEG', 'PNG', 'WEBP'])
        if image.width * image.height > 60_000_000:
            raise FormError('That photo is too big.')
        image = ImageOps.exif_transpose(image).convert('RGB')
    except FormError:
        raise
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise FormError('Use a JPG or PNG photo.') from None
    out = io.BytesIO()
    ImageOps.fit(image, (PHOTO_SIZE, PHOTO_SIZE), centering=(0.5, 0.35)).save(out, 'JPEG', quality=82)
    return out.getvalue()
