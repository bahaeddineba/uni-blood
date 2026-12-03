import urllib.parse
from django.utils import timezone
from .eligibility import format_interval, platelet_interval_days, whole_blood_interval_months

def format_algerian_phone(phone_str: str) -> str:
    """
    Format Algerian phone number to international format (213XXXXXXXXX).
    e.g., '0661234567' -> '213661234567'
          '+213661234567' -> '213661234567'
          '0771234567' -> '213771234567'
    """
    if not phone_str:
        return ''
    digits = ''.join(c for c in phone_str if c.isdigit())
    if digits.startswith('213'):
        return digits
    if digits.startswith('0'):
        return '213' + digits[1:]
    return '213' + digits

def build_whatsapp_url(phone: str, text: str) -> str:
    """Build a direct WhatsApp click-to-chat URL."""
    int_phone = format_algerian_phone(phone)
    encoded_text = urllib.parse.quote(text)
    return f"https://wa.me/{int_phone}?text={encoded_text}"

def get_urgent_blood_request_message(
    donor_name: str,
    blood_group: str = "",
    faculty: str = "",
    hospital: str = "مصلحة حقن الدم بالمركز الاستشفائي الجامعي",
    urgency_level: str = "عاجلة جداً"
) -> str:
    """Generate official personalized urgent blood donation call via WhatsApp."""
    bg_txt = f"({blood_group})" if blood_group else "المطلوبة"
    fac_txt = f"\n🏛️ الكلية: {faculty}" if faculty else ""
    return (
        f"🚨 نداء استغاثة عاجل للتبرع بالدم | منصة قطرة 🩸\n\n"
        f"السلام عليكم أخي/أختي {donor_name}،\n\n"
        f"نظراً لحاجة طبية {urgency_level} لزمرة الدم الكريمة الخاصة بك {bg_txt} لإنقاذ حالة حرجة بالمستشفى، "
        f"نوجه لك هذا النداء الإنساني بصفتك متبرعاً جامعياً معتمداً ومتاحاً حالياً للمساهمة.\n\n"
        f"🏥 مركز التبرع: {hospital}{fac_txt}\n\n"
        f"قال تعالى: ﴿وَمَنْ أَحْيَاهَا فَكَأَنَّمَا أَحْيَا النَّاسَ جَمِيعاً﴾ 🙏\n\n"
        f"يرجى الرد على هذه الرسالة لتأكيد إمكانية حضورك. جزاكم الله خيراً وجعلها في ميزان حسناتكم."
    )

def get_cooldown_completed_message(donor_name: str, blood_group: str = "") -> str:
    """Generate a message when the configured whole-blood interval ends."""
    bg_txt = f" (فصيلة {blood_group})" if blood_group else ""
    return (
        f"🟢 بشرى سارة | منصة قطرة — بنك الدم الجامعي 🩸\n\n"
        f"أهلاً بك مجدداً أخي/أختي {donor_name}{bg_txt}،\n\n"
        f"يسعدنا إعلامك بأن فترة الراحة البيولوجية المحددة في ملفك قد اكتملت، وعادت حالتك إلى الأهلية المسجلة في المنظومة الرقمية.\n\n"
        f"جسمك الآن في أتم الصحة والجاهزية لتجديد العطاء وإنقاذ الأرواح متى دعت الحاجة.\n\n"
        f"«صنائع المعروف تقي مصارع السوء» 🙏\n\n"
        f"شكراً لنبلك ولمساهمتك المستمرة في إنقاذ حياة المرضى!"
    )

def get_donation_confirmed_message(donor_name: str, next_date_str: str, blood_group: str = "", donation_type: str = "الدم") -> str:
    """Generate confirmation message right after a donation is confirmed."""
    bg_txt = f" (فصيلة {blood_group})" if blood_group else ""
    type_txt = "بالصفائح الدموية 🟡" if "صفائح" in donation_type or donation_type == "PLATELETS" else "بالدم الكامل 🩸"
    cooldown_txt = (
        f"لمدة {format_interval(platelet_interval_days(), 'day')}"
        if "صفائح" in donation_type or donation_type == "PLATELETS"
        else f"لمدة {format_interval(whole_blood_interval_months(), 'month')}"
    )
    return (
        f"🩸 شكر وتقدير | منصة قطرة — بنك الدم الجامعي\n\n"
        f"تقبل الله تبرعك أخي/أختي {donor_name}{bg_txt} {type_txt}، وجعله في ميزان حسناتك.\n\n"
        f"دخلت الآن في فترة راحة بيولوجية {cooldown_txt} لحماية صحتك وتعويض الخلايا.\n"
        f"موعد عودتك للحالة الخضراء 🟢 سيكون بتاريخ: {next_date_str}.\n\n"
        f"«صنائع المعروف تقي مصارع السوء» 🙏"
    )

def get_platelets_urgent_request_message(
    donor_name: str,
    blood_group: str = "",
    faculty: str = "",
    hospital: str = "مصلحة حقن الدم بالمركز الاستشفائي الجامعي",
    urgency_level: str = "عاجلة وحرجة"
) -> str:
    """Generate official personalized urgent platelets donation call via WhatsApp."""
    bg_txt = f"({blood_group})" if blood_group else "المطلوبة"
    fac_txt = f"\n🏛️ الكلية: {faculty}" if faculty else ""
    return (
        f"🟡 نداء استغاثة عاجل للتبرع بالصفائح الدموية (Plaquettes) | قطرة 🩸\n\n"
        f"السلام عليكم أخي/أختي {donor_name}،\n\n"
        f"نظراً لحاجة طبية {urgency_level} لصفائح دموية زمرة {bg_txt} لإنقاذ حياة مريض (حالة أورام/نزيف حاد) بالمستشفى الجامعي، "
        f"نوجه لك هذا النداء الإنساني بصفتك متبرعاً جامعياً معتمداً ومؤهلاً للمساهمة في التبرع بالصفائح اليوم.\n\n"
        f"🏥 مركز التبرع: {hospital}{fac_txt}\n\n"
        f"✨ فترة الأهلية المحددة في النظام بعد التبرع بالصفائح: {format_interval(platelet_interval_days(), 'day')}.\n"
        f"قال تعالى: ﴿وَمَنْ أَحْيَاهَا فَكَأَنَّمَا أَحْيَا النَّاسَ جَمِيعاً﴾ 🙏\n\n"
        f"يرجى الرد على هذه الرسالة لتأكيد حضورك وموعدك بالمركز. جزاكم الله خيراً."
    )

def get_platelets_cooldown_completed_message(donor_name: str, blood_group: str = "") -> str:
    """Generate a message when the configured platelet interval ends."""
    bg_txt = f" (فصيلة {blood_group})" if blood_group else ""
    return (
        f"🟢 بشرى سارة | جاهزية التبرع بالصفائح الدموية | قطرة 🟡\n\n"
        f"أهلاً بك مجدداً أخي/أختي {donor_name}{bg_txt}،\n\n"
        f"نحيطك علماً بأن فترة الراحة المحددة في ملفك بعد تبرعك بالصفائح الدموية قد اكتملت، وأصبحت مؤهلاً وفق بيانات المنصة.\n\n"
        f"صفائح دمك في أتم التجدد والنشاط لتجديد العطاء وإنقاذ مرضى السرطان والعمليات الجراحية متى دعت الحاجة.\n\n"
        f"«صنائع المعروف تقي مصارع السوء» 🙏\n\n"
        f"شكراً لعطائك المستمر!"
    )
