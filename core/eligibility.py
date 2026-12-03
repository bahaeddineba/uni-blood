from django.conf import settings


def whole_blood_interval_months():
    return max(1, int(getattr(settings, 'DONATION_ELIGIBILITY_INTERVAL_MONTHS', 3)))


def platelet_interval_days():
    return max(1, int(getattr(settings, 'PLATELETS_ELIGIBILITY_INTERVAL_DAYS', 30)))


def blood_to_platelets_interval_days():
    default = platelet_interval_days()
    return max(1, int(getattr(settings, 'BLOOD_TO_PLATELETS_ELIGIBILITY_INTERVAL_DAYS', default)))


def format_interval(value, unit, lang='ar'):
    value = int(value)
    if lang == 'en':
        unit_text = {'month': 'month' if value == 1 else 'months', 'day': 'day' if value == 1 else 'days'}[unit]
        return f'{value} {unit_text}'

    if unit == 'month':
        if value == 1:
            return 'شهر واحد'
        if value == 2:
            return 'شهران'
        return f'{value} أشهر' if 3 <= value <= 10 else f'{value} شهراً'

    if value == 1:
        return 'يوم واحد'
    if value == 2:
        return 'يومان'
    return f'{value} أيام' if 3 <= value <= 10 else f'{value} يوماً'
