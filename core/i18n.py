from django.conf import settings

SUPPORTED_LANGS = ('ar', 'en')
DEFAULT_LANG = 'ar'


def get_lang(request=None, lang=None):
    if lang in SUPPORTED_LANGS:
        return lang
    if request is not None:
        req_lang = getattr(request, 'ub_lang', None) or getattr(request, 'LANGUAGE_CODE', None)
        if req_lang in SUPPORTED_LANGS:
            return req_lang
        if hasattr(request, 'session'):
            sess_lang = request.session.get('ub_lang')
            if sess_lang in SUPPORTED_LANGS:
                return sess_lang
        cookie_lang = request.COOKIES.get(getattr(settings, 'LANGUAGE_COOKIE_NAME', 'django_language'))
        if cookie_lang in SUPPORTED_LANGS:
            return cookie_lang
    return DEFAULT_LANG


def is_rtl(lang):
    return get_lang(lang=lang) == 'ar'


def get_dir(lang):
    return 'rtl' if is_rtl(lang) else 'ltr'


def bi(ar_text, en_text, lang='ar'):
    return en_text if get_lang(lang=lang) == 'en' else ar_text


MONTH_NAMES = {
    'ar': {
        1: 'يناير', 2: 'فبراير', 3: 'مارس', 4: 'أبريل',
        5: 'مايو', 6: 'يونيو', 7: 'يوليو', 8: 'أغسطس',
        9: 'سبتمبر', 10: 'أكتوبر', 11: 'نوفمبر', 12: 'ديسمبر',
    },
    'en': {
        1: 'Jan', 2: 'Feb', 3: 'Mar', 4: 'Apr',
        5: 'May', 6: 'Jun', 7: 'Jul', 8: 'Aug',
        9: 'Sep', 10: 'Oct', 11: 'Nov', 12: 'Dec',
    },
}

VERIFICATION_LABELS = {
    'PENDING': {'ar': 'قيد المراجعة', 'en': 'Pending Review'},
    'APPROVED': {'ar': 'معتمد', 'en': 'Approved'},
    'REJECTED': {'ar': 'مرفوض', 'en': 'Rejected'},
    'SUSPENDED': {'ar': 'موقوف', 'en': 'Suspended'},
}

DONATION_TYPE_LABELS = {
    'BLOOD': {'ar': 'تبرع بالدم الكامل', 'en': 'Whole Blood Donation'},
    'PLATELETS': {'ar': 'تبرع بالصفائح الدموية', 'en': 'Platelet Donation'},
}

STOCK_STATUS_LABELS = {
    'critical': {'ar': 'حرج', 'en': 'Critical'},
    'moderate': {'ar': 'متوسط', 'en': 'Moderate'},
    'safe': {'ar': 'آمن', 'en': 'Adequate'},
}

MILESTONE_TRANSLATIONS = {
    'ambassador': {
        'ar': {
            'name': 'سفير الحياة الجامعي',
            'tier_title': 'أرفع وسام إنساني جامعي — مؤهل لشهادة التكريم السنوية من عميد الجامعة',
            'desc': 'أرفع وسام إنساني جامعي — مؤهل لشهادة التكريم السنوية',
        },
        'en': {
            'name': 'University Life Ambassador',
            'tier_title': 'Highest university humanitarian tier — eligible for the annual Dean recognition certificate',
            'desc': '10+ confirmed donations — eligible for annual honors',
        },
    },
    'gold': {
        'ar': {
            'name': 'المتبرع الذهبي',
            'tier_title': 'عطاء استثنائي ومستمر عند 5 تبرعات مؤكدة',
            'desc': 'عطاء استثنائي ومستمر — 5 تبرعات مؤكدة',
        },
        'en': {
            'name': 'Gold Donor',
            'tier_title': 'Sustained humanitarian commitment at 5 confirmed donations',
            'desc': '5 confirmed donations milestone',
        },
    },
    'silver': {
        'ar': {
            'name': 'المتبرع الفضي',
            'tier_title': 'عضو وفيّ ومبادر في بنك الدم عند 3 تبرعات مؤكدة',
            'desc': 'عضو وفيّ ومبادر في بنك الدم — 3 تبرعات مؤكدة',
        },
        'en': {
            'name': 'Silver Donor',
            'tier_title': 'Dedicated university blood bank contributor at 3 confirmed donations',
            'desc': '3 confirmed donations milestone',
        },
    },
    'bronze': {
        'ar': {
            'name': 'المتبرع البرونزي',
            'tier_title': 'انطلاقة مسيرة العطاء وإنقاذ الأرواح — أول تبرع مؤكد',
            'desc': 'انطلاقة مسيرة العطاء وإنقاذ الأرواح',
        },
        'en': {
            'name': 'Bronze Donor',
            'tier_title': 'First confirmed donation recorded in the university blood bank',
            'desc': 'First confirmed donation milestone',
        },
    },
    'starter': {
        'ar': {
            'name': 'متبرع مسجل',
            'tier_title': 'جاهز لأول عملية تبرع بالدم أو الصفائح',
            'desc': 'جاهز لأول عملية تبرع بالدم أو الصفائح',
        },
        'en': {
            'name': 'Registered Donor',
            'tier_title': 'Ready for your first confirmed blood or platelet donation',
            'desc': 'Ready for first blood or platelet donation',
        },
    },
}

INSTITUTION_EN_MAP = {
    'جامعة قاصدي مرباح - ورقلة': 'Kasdi Merbah University - Ouargla',
    'جامعة قاصدي مرباح ورقلة': 'Kasdi Merbah University - Ouargla',
    'القطب الجامعي الرئيسي': 'Main University Campus',
    'القطب الجامعي الأول': 'University Campus 1',
    'القطب الجامعي الثاني': 'University Campus 2',
    'القطب الجامعي الثالث': 'University Campus 3',
    'القطب الجامعي الرابع': 'University Campus 4',
    'القطب الجامعي 01': 'University Campus 01',
    'القطب الجامعي 02': 'University Campus 02',
    'القطب الجامعي 03': 'University Campus 03',
    'قطب وسط المدينة / ملحقة الطب': 'City Center Campus / Medicine Annex',
    'كلية الرياضيات وعلوم المادة': 'Faculty of Mathematics & Material Sciences',
    'كلية الطب': 'Faculty of Medicine',
    'كلية علوم الطبيعة والحياة': 'Faculty of Natural & Life Sciences',
    'كلية العلوم الاقتصادية والتجارية وعلوم التسيير': 'Faculty of Economics, Commerce & Management',
    'كلية العلوم الاقتصادية والعلوم التجارية وعلوم التسيير': 'Faculty of Economics, Commerce & Management',
    'كلية العلوم الإنسانية والاجتماعية': 'Faculty of Humanities & Social Sciences',
    'كلية التكنولوجيات الحديثة للمعلومات والاتصال (NTIC)': 'Faculty of New Information & Communication Technologies (NTIC)',
    'كلية التكنولوجيات الحديثة للمعلومات والاتصال': 'Faculty of New Information & Communication Technologies',
    'كلية المحروقات والطاقات المتجددة وعلوم الأرض والكون': 'Faculty of Hydrocarbons, Renewable Energies & Earth Sciences',
    'كلية العلوم التطبيقية': 'Faculty of Applied Sciences',
    'كلية التكنولوجيا': 'Faculty of Technology',
    'معهد التكنولوجيا التطبيقية (IUT)': 'Institute of Applied Technology (IUT)',
    'معهد علوم وتقنيات النشاطات البدنية والرياضية (STAPS)': 'Institute of Sports Sciences & Physical Activities (STAPS)',
    'ملحقة كلية الطب والصيدلة (Faculté de Médecine)': 'Medicine & Pharmacy Faculty Annex',
    'كلية الحقوق والعلوم السياسية': 'Faculty of Law & Political Science',
    'كلية الآداب واللغات': 'Faculty of Letters & Languages',
}


def localize_institution(name, lang='ar'):
    if not name:
        return ''
    if get_lang(lang=lang) == 'en':
        return INSTITUTION_EN_MAP.get(name.strip(), name)
    return name


COMPATIBILITY_MAP = {
    'ar': {
        'O-': {'give': ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'], 'receive': ['O-'], 'role': 'المعطي العام الشامل لكريات الدم الحمراء'},
        'O+': {'give': ['A+', 'B+', 'AB+', 'O+'], 'receive': ['O+', 'O-'], 'role': 'معطي إيجابي شائع يغطي معظم الحالات الطارئة'},
        'A-': {'give': ['A+', 'A-', 'AB+', 'AB-'], 'receive': ['A-', 'O-'], 'role': 'متوافق مع فصائل A و AB السالبة والموجبة'},
        'A+': {'give': ['A+', 'AB+'], 'receive': ['A+', 'A-', 'O+', 'O-'], 'role': 'معطي لزمر A+ و AB+ الأكثر انتشاراً في المشافي'},
        'B-': {'give': ['B+', 'B-', 'AB+', 'AB-'], 'receive': ['B-', 'O-'], 'role': 'متوافق مع فصائل B و AB السالبة والموجبة'},
        'B+': {'give': ['B+', 'AB+'], 'receive': ['B+', 'B-', 'O+', 'O-'], 'role': 'معطي لزمر B+ و AB+'},
        'AB-': {'give': ['AB+', 'AB-'], 'receive': ['AB-', 'A-', 'B-', 'O-'], 'role': 'فصيلة نادرة مستقبلة للكريات السالبة'},
        'AB+': {'give': ['AB+'], 'receive': ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'], 'role': 'المستقبل العام الشامل لكريات الدم الحمراء'},
    },
    'en': {
        'O-': {'give': ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'], 'receive': ['O-'], 'role': 'Universal Red Blood Cell Donor'},
        'O+': {'give': ['A+', 'B+', 'AB+', 'O+'], 'receive': ['O+', 'O-'], 'role': 'Broad Positive Red Cell Donor'},
        'A-': {'give': ['A+', 'A-', 'AB+', 'AB-'], 'receive': ['A-', 'O-'], 'role': 'Compatible with A and AB (Rh+ / Rh-)'},
        'A+': {'give': ['A+', 'AB+'], 'receive': ['A+', 'A-', 'O+', 'O-'], 'role': 'Red Cell Donor for A+ and AB+'},
        'B-': {'give': ['B+', 'B-', 'AB+', 'AB-'], 'receive': ['B-', 'O-'], 'role': 'Compatible with B and AB (Rh+ / Rh-)'},
        'B+': {'give': ['B+', 'AB+'], 'receive': ['B+', 'B-', 'O+', 'O-'], 'role': 'Red Cell Donor for B+ and AB+'},
        'AB-': {'give': ['AB+', 'AB-'], 'receive': ['AB-', 'A-', 'B-', 'O-'], 'role': 'Rare Rh-Negative Red Cell Recipient'},
        'AB+': {'give': ['AB+'], 'receive': ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'], 'role': 'Universal Red Blood Cell Recipient'},
    },
}

PLATELETS_COMPATIBILITY_MAP = {
    'ar': {
        'AB+': {'give': ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'], 'receive': ['AB+', 'AB-'], 'role': 'معطي عام للصفائح الدموية والبلازما', 'notes': 'بلازما هذه الزمرة خالية من الأجسام المضادة، ما يجعل صفائحها خياراً حاسماً لمرضى الأورام واللوكيميا.'},
        'AB-': {'give': ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'], 'receive': ['AB-'], 'role': 'معطي عام للصفائح الدموية والبلازما', 'notes': 'معطي عام للصفائح لجميع الفصائل دون تفاعل مناعي.'},
        'A+': {'give': ['A+', 'A-', 'AB+', 'AB-'], 'receive': ['A+', 'A-', 'O+', 'O-'], 'role': 'متبرع صفائح لزمر A و AB', 'notes': 'تسهم صفائح هذه الزمرة في تغطية نسبة عالية من الحالات السريرية.'},
        'A-': {'give': ['A+', 'A-', 'AB+', 'AB-'], 'receive': ['A-', 'O-'], 'role': 'متبرع صفائح لزمر A و AB السالبة والموجبة', 'notes': 'صفائح حيوية لحالات النزيف الحاد وأمراض الدم.'},
        'B+': {'give': ['B+', 'B-', 'AB+', 'AB-'], 'receive': ['B+', 'B-', 'O+', 'O-'], 'role': 'متبرع صفائح لزمر B و AB', 'notes': 'صفائح أساسية لجراحات القلب وأمراض الدم.'},
        'B-': {'give': ['B+', 'B-', 'AB+', 'AB-'], 'receive': ['B-', 'O-'], 'role': 'متبرع صفائح لزمر B و AB السالبة والموجبة', 'notes': 'فصيلة مطلوبة عند انخفاض مخزون مصالح حقن الدم.'},
        'O+': {'give': ['O+', 'O-'], 'receive': ['O+', 'A+', 'B+', 'AB+'], 'role': 'المعطي الأوسع للدم الكامل ومستقبل آمن للصفائح', 'notes': 'تمنح صفائحك لزمرة O، وتستقبل الصفائح بأمان من الزمر الموجبة المتوافقة.'},
        'O-': {'give': ['O-'], 'receive': ['O-', 'O+', 'A-', 'A+', 'B-', 'B+', 'AB-', 'AB+'], 'role': 'المعطي العام للدم الكامل ومستقبل آمن للصفائح', 'notes': 'حاملو هذه الزمرة معطي عام للدم الكامل، ويمكنهم استقبال الصفائح من أي متبرع.'},
    },
    'en': {
        'AB+': {'give': ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'], 'receive': ['AB+', 'AB-'], 'role': 'Universal Platelet & Plasma Donor', 'notes': 'AB plasma lacks anti-A and anti-B antibodies, making platelets safely compatible across all groups.'},
        'AB-': {'give': ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'], 'receive': ['AB-'], 'role': 'Universal Platelet & Plasma Donor', 'notes': 'Universal platelet compatibility across blood groups without antibody reaction.'},
        'A+': {'give': ['A+', 'A-', 'AB+', 'AB-'], 'receive': ['A+', 'A-', 'O+', 'O-'], 'role': 'Platelet Donor for Groups A & AB', 'notes': 'Supports high hospital demand in hematology and surgery wards.'},
        'A-': {'give': ['A+', 'A-', 'AB+', 'AB-'], 'receive': ['A-', 'O-'], 'role': 'Platelet Donor for A & AB (Rh+ / Rh-)', 'notes': 'Critical supply for acute bleeding and oncology care.'},
        'B+': {'give': ['B+', 'B-', 'AB+', 'AB-'], 'receive': ['B+', 'B-', 'O+', 'O-'], 'role': 'Platelet Donor for Groups B & AB', 'notes': 'Essential for hematology, bone marrow, and cardiac surgery support.'},
        'B-': {'give': ['B+', 'B-', 'AB+', 'AB-'], 'receive': ['B-', 'O-'], 'role': 'Platelet Donor for B & AB (Rh+ / Rh-)', 'notes': 'High-priority group during hospital platelet shortages.'},
        'O+': {'give': ['O+', 'O-'], 'receive': ['O+', 'A+', 'B+', 'AB+'], 'role': 'Broad Whole Blood Donor & Safe Platelet Recipient', 'notes': 'Donates platelets to O recipients and can safely receive compatible platelets.'},
        'O-': {'give': ['O-'], 'receive': ['O-', 'O+', 'A-', 'A+', 'B-', 'B+', 'AB-', 'AB+'], 'role': 'Universal Whole Blood Donor & Safe Platelet Recipient', 'notes': 'Universal red cell donor and universally compatible platelet recipient.'},
    },
}


def localize_notice(title, body, lang='ar'):
    if get_lang(lang=lang) != 'en':
        # Strip emojis cleanly even in Arabic UI
        clean_title = title
        for emoji in ('🎉', '🥉', '🥈', '🥇', '💎', '🟢', '🟡', '🩸', '🚨'):
            clean_title = clean_title.replace(emoji, '').strip()
        return clean_title, body

    t_low = title.strip()
    if 'قبول طلبك' in t_low:
        return 'Account Approved', 'Your Qatra donor account has been approved by the medical administration.'
    if 'اكتملت فترة الراحة' in t_low:
        return 'Eligibility Restored', 'Your configured recovery interval is complete. Check your current eligibility in the donor workspace.'
    if 'اكتملت فترة الأهلية للصفائح' in t_low:
        return 'Platelet Eligibility Restored', 'Your configured platelet eligibility interval is complete. Check your current eligibility in the donor workspace.'
    if 'الصفائح الدموية' in t_low:
        return 'Platelet Donation Recorded', 'Thank you for your platelet donation. Your configured recovery interval is now active.'
    if 'عملية التبرع بالدم' in t_low:
        return 'Whole Blood Donation Recorded', 'Thank you for your blood donation. Your configured recovery interval is now active.'
    if 'البرونزي' in t_low:
        return 'Bronze Donor Milestone Unlocked', 'Awarded for completing your first confirmed donation in Qatra.'
    if 'الفضي' in t_low:
        return 'Silver Donor Milestone Unlocked', 'Awarded for completing 3 confirmed donations in the university blood bank.'
    if 'الذهبي' in t_low:
        return 'Gold Donor Milestone Unlocked', 'Awarded for completing 5 confirmed donations in Qatra.'
    if 'سفير الحياة' in t_low:
        return 'University Life Ambassador Unlocked', 'Highest humanitarian tier (10 confirmed donations) — eligible for annual honors.'
    return title, body
