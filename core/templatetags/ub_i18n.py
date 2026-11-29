from django import template
from core.i18n import get_lang, localize_institution, localize_notice, DONATION_TYPE_LABELS

register = template.Library()


@register.simple_tag(takes_context=True)
def bi(context, ar_text, en_text):
    lang = context.get('ub_lang')
    if not lang and context.get('request'):
        lang = get_lang(context['request'])
    return en_text if lang == 'en' else ar_text


@register.filter
def inst_name(value, lang='ar'):
    return localize_institution(value, lang)


@register.filter
def notice_title_loc(value, lang='ar'):
    title, _ = localize_notice(value or '', '', lang)
    return title


@register.filter
def notice_body_loc(notice, lang='ar'):
    if not notice:
        return ''
    _, body = localize_notice(getattr(notice, 'title', ''), getattr(notice, 'body', ''), lang)
    return body


@register.filter
def donation_type_loc(code, lang='ar'):
    entry = DONATION_TYPE_LABELS.get(code)
    if entry:
        return entry.get(lang, entry['ar'])
    return code
