"""What a new profile can start with from the client's MHH record.

These are only suggestions. Nothing is saved, or shown to employers, until the client keeps it and agrees.
Leave out anything that says something private about someone: no birth date, SSN, gender, race, address,
case notes, or programs and help that hint at their history.
"""
from .profile_forms import line

# program -> (name on the profile, what they studied, types of work, a headline to start from)
PROGRAMS = {
    'capsa': ('CAPSA', 'Construction administration', ['construction', 'office'], 'CAPSA graduate ready for construction office work'),
    'citybuild': ('City Build', 'Construction', ['construction'], 'City Build graduate ready for site work'),
    'guard_card': ('Guard card training', 'Security', ['security'], 'Trained security guard ready to start'),
}
LANGUAGES = {'en': 'English', 'es': 'Spanish', 'zh': 'Chinese', 'vi': 'Vietnamese', 'tl': 'Tagalog'}


def suggestions(client):
    found = {'headline': '', 'fields': [], 'education': [], 'experience': [], 'languages': []}
    program = PROGRAMS.get(client.training_interest)
    # training_interest alone only means they asked about it.
    if program and client.program_completed_date:
        name, study, found['fields'], found['headline'] = program
        found['education'].append({
            'school': f'Mission Hiring Hall, {name}', 'study': study, 'year': str(client.program_completed_date.year)})

    jobs = [(p.job_title, p.employer, p.start_date) for p in client.job_placements.all()[:3]]
    if not jobs:
        jobs = [(client.job_title, client.job_company, client.job_placement_date)]
    for title, company, start in jobs:
        title, company = line(title, 80), line(company, 80)
        if title and company:
            found['experience'].append({
                'title': title, 'company': company, 'start': start.strftime('%Y-%m') if start else '', 'end': '', 'details': ''})

    language = LANGUAGES.get(client.language) or line(client.language_other, 40)
    if language:
        found['languages'].append(language)
    return found
