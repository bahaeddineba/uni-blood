from .i18n import get_lang, get_dir, is_rtl


def language_context(request):
    lang = get_lang(request)
    unread_notices_count = 0
    if getattr(request, 'user', None) and request.user.is_authenticated and not request.user.is_staff:
        try:
            unread_notices_count = request.user.notices.filter(is_read=False).count()
        except Exception:
            unread_notices_count = 0

    return {
        'ub_lang': lang,
        'ub_dir': get_dir(lang),
        'ub_is_rtl': is_rtl(lang),
        'ub_next_lang': 'en' if lang == 'ar' else 'ar',
        'ub_next_lang_label': 'English' if lang == 'ar' else 'العربية',
        'unread_notices_count': unread_notices_count,
    }
