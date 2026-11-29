from django.conf import settings
from django.utils import translation
from .i18n import SUPPORTED_LANGS, DEFAULT_LANG, get_dir


class PreferredLanguageMiddleware:
    """
    Keep Arabic ('ar', RTL) as the authoritative default unless the user
    explicitly selects English ('en', LTR) via the language switcher.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        lang = DEFAULT_LANG
        if hasattr(request, 'session'):
            sess_lang = request.session.get('ub_lang')
            if sess_lang in SUPPORTED_LANGS:
                lang = sess_lang
            else:
                cookie_lang = request.COOKIES.get(getattr(settings, 'LANGUAGE_COOKIE_NAME', 'django_language'))
                if cookie_lang in SUPPORTED_LANGS:
                    lang = cookie_lang
        else:
            cookie_lang = request.COOKIES.get(getattr(settings, 'LANGUAGE_COOKIE_NAME', 'django_language'))
            if cookie_lang in SUPPORTED_LANGS:
                lang = cookie_lang

        translation.activate(lang)
        request.LANGUAGE_CODE = lang
        request.ub_lang = lang
        request.ub_dir = get_dir(lang)

        response = self.get_response(request)
        translation.deactivate()
        return response
