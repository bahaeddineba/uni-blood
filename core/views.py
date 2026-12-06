import csv
import json
import logging
from datetime import timedelta
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.models import User
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db import transaction
from django.db.models import Count, Prefetch, Q
from django.db.models.functions import TruncMonth
from django.http import JsonResponse, HttpResponse
from django.utils import timezone, translation
from django.utils.http import urlsafe_base64_encode, url_has_allowed_host_and_scheme
from django.utils.encoding import force_bytes
from django.conf import settings
from django.urls import reverse
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from .forms import RegisterForm, ProfileUpdateForm
from .models import DonorProfile, Donation, University, Campus, Faculty, Notice
from .eligibility import (
    format_interval,
    platelet_interval_days,
    whole_blood_interval_months,
)
from .i18n import (
    SUPPORTED_LANGS, DEFAULT_LANG, get_lang, bi, MONTH_NAMES,
    COMPATIBILITY_MAP, PLATELETS_COMPATIBILITY_MAP,
    STOCK_STATUS_LABELS, DONATION_TYPE_LABELS, localize_institution,
)
from .whatsapp import (
    build_whatsapp_url,
    get_urgent_blood_request_message,
    get_cooldown_completed_message,
    get_platelets_urgent_request_message,
    get_platelets_cooldown_completed_message,
)

logger = logging.getLogger(__name__)


def switch_language(request):
    lang = (request.POST.get('lang') or request.GET.get('lang') or '').strip().lower()
    if lang not in SUPPORTED_LANGS:
        lang = DEFAULT_LANG

    next_url = (request.POST.get('next') or request.GET.get('next') or request.META.get('HTTP_REFERER') or '/').strip()
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        next_url = '/'

    if hasattr(request, 'session'):
        request.session['ub_lang'] = lang
    translation.activate(lang)

    response = redirect(next_url)
    response.set_cookie(
        getattr(settings, 'LANGUAGE_COOKIE_NAME', 'django_language'),
        lang,
        max_age=365 * 24 * 60 * 60,
        samesite='Lax',
    )
    return response


def home(request):
    return redirect('login')


def register(request):
    lang = get_lang(request)
    form = RegisterForm(request.POST or None, lang=lang)
    if request.method == 'POST' and form.is_valid():
        try:
            with transaction.atomic():
                form.save()
        except Exception:
            logger.exception('Donor account creation failed.')
            form.add_error(None, bi(
                'تعذر حفظ التسجيل. راجع البيانات وحاول مجدداً.',
                'We could not save your registration. Please review the details and try again.',
                lang
            ))
        else:
            messages.success(request, bi(
                'تم إنشاء الحساب بنجاح. يمكنك تسجيل الدخول، وسيبقى الحساب بانتظار مراجعة الإدارة الجامعية.',
                'Your account was created successfully. You can sign in now; it will remain pending university approval.',
                lang
            ))
            return redirect('login')

    registration_faculties = Faculty.objects.filter(is_active=True)
    registration_campuses = Campus.objects.filter(is_active=True, university__is_active=True).prefetch_related(
        Prefetch('faculties', queryset=registration_faculties)
    )
    registration_universities = University.objects.filter(is_active=True).prefetch_related(
        Prefetch('campuses', queryset=registration_campuses)
    )
    university_campuses_map = {
        str(u.id): [
            {'id': c.id, 'name': localize_institution(c.name, lang)}
            for c in u.campuses.all()
        ]
        for u in registration_universities
    }
    campus_faculties_map = {
        str(c.id): [
            {'id': f.id, 'name': localize_institution(f.name, lang)}
            for f in c.faculties.all()
        ]
        for c in registration_campuses
    }
    return render(request, 'registration/register.html', {
        'form': form,
        'university_campuses_json': json.dumps(university_campuses_map, ensure_ascii=False),
        'campus_faculties_json': json.dumps(campus_faculties_map, ensure_ascii=False),
        'current_user': request.user if request.user.is_authenticated else None,
    })


@login_required
def dashboard(request):
    if request.user.is_staff:
        return redirect('admin_dashboard')
    try:
        profile = request.user.donor_profile
    except DonorProfile.DoesNotExist:
        return redirect('login')

    lang = get_lang(request)
    today = timezone.localdate()
    days_remaining = 0
    progress_pct = 100
    if profile.next_eligibility_date and profile.next_eligibility_date > today:
        days_remaining = (profile.next_eligibility_date - today).days
        if profile.last_donation_date:
            total_interval_days = max(1, (profile.next_eligibility_date - profile.last_donation_date).days)
            passed = max(0, total_interval_days - days_remaining)
            progress_pct = min(100, max(5, int((passed / total_interval_days) * 100)))
        else:
            progress_pct = 5

    donations_count = profile.donations.count()
    blood_donations_count = profile.donations.filter(donation_type='BLOOD').count()
    platelets_donations_count = profile.donations.filter(donation_type='PLATELETS').count()
    volume_ml = blood_donations_count * 450
    lives_saved = (blood_donations_count * 3) + (platelets_donations_count * 2)

    platelets_days_remaining = 0
    platelets_progress_pct = 100
    if profile.next_platelets_eligibility_date and profile.next_platelets_eligibility_date > today:
        platelets_days_remaining = (profile.next_platelets_eligibility_date - today).days
        track_dates = [d for d in (profile.last_platelets_date, profile.last_donation_date) if d]
        platelets_start_date = max(track_dates) if track_dates else None
        total_plt_days = (
            (profile.next_platelets_eligibility_date - platelets_start_date).days
            if platelets_start_date else platelet_interval_days()
        )
        total_plt_days = max(1, total_plt_days)
        plt_passed = max(0, total_plt_days - platelets_days_remaining)
        platelets_progress_pct = min(100, max(5, int((plt_passed / total_plt_days) * 100)))

    compat = COMPATIBILITY_MAP.get(lang, COMPATIBILITY_MAP['ar']).get(profile.blood_group, {'give': [], 'receive': [], 'role': ''})
    platelets_compat = PLATELETS_COMPATIBILITY_MAP.get(lang, PLATELETS_COMPATIBILITY_MAP['ar']).get(
        profile.blood_group, {'give': [], 'receive': [], 'role': '', 'notes': ''}
    )

    milestone = profile.get_milestone(lang)
    badges = [
        {
            'id': 'bronze',
            'title': bi('المتبرع البرونزي', 'Bronze Donor', lang),
            'desc': bi('تسجيل أول عملية تبرع مؤكدة بنجاح', 'First confirmed donation recorded', lang),
            'unlocked': donations_count >= 1,
            'color': '#d97706',
            'target': 1,
        },
        {
            'id': 'silver',
            'title': bi('المتبرع الفضي', 'Silver Donor', lang),
            'desc': bi('إتمام 3 عمليات تبرع مؤكدة بالدم أو الصفائح', 'Complete 3 confirmed blood or platelet donations', lang),
            'unlocked': donations_count >= 3,
            'color': '#94a3b8',
            'target': 3,
        },
        {
            'id': 'gold',
            'title': bi('المتبرع الذهبي', 'Gold Donor', lang),
            'desc': bi('إتمام 5 عمليات تبرع مؤكدة ونبيلة', 'Complete 5 confirmed donations', lang),
            'unlocked': donations_count >= 5,
            'color': '#f59e0b',
            'target': 5,
        },
        {
            'id': 'ambassador',
            'title': bi('سفير الحياة الجامعي', 'University Life Ambassador', lang),
            'desc': bi('إتمام 10 تبرعات — مؤهل لشهادة تكريم رئيس الجامعة', 'Complete 10 donations — eligible for Dean annual honor', lang),
            'unlocked': donations_count >= 10,
            'color': '#38bdf8',
            'target': 10,
        },
    ]

    profile_form = ProfileUpdateForm(
        user=request.user,
        profile=profile,
        lang=lang,
        initial={
            'first_name': request.user.first_name,
            'last_name': request.user.last_name,
            'email': request.user.email,
            'phone': profile.phone,
            'contact_consent': profile.contact_consent,
        }
    )
    password_form = PasswordChangeForm(user=request.user)

    can_view_card = profile.is_approved
    verify_url = (
        request.build_absolute_uri(reverse('verify_donor', args=[profile.registration_number]))
        if can_view_card else ''
    )
    qr_code_svg = profile.build_qr_svg(verify_url) if can_view_card else ''

    active_tab = request.GET.get('tab', 'overview')
    if request.GET.get('open_settings') == '1' or request.GET.get('settings') == '1':
        active_tab = 'profile'
    if active_tab not in ('overview', 'card', 'history', 'profile'):
        active_tab = 'overview'

    recent_donations = profile.donations.select_related('confirmed_by').order_by('-donation_date', '-confirmed_at')
    recent_notices = request.user.notices.all()[:20]

    return render(request, 'donors/dashboard.html', {
        'profile': profile,
        'can_view_card': can_view_card,
        'qr_code_svg': qr_code_svg,
        'verify_url': verify_url,
        'milestone': milestone,
        'availability_label': profile.get_availability_label(lang),
        'platelets_availability_label': profile.get_platelets_availability_label(lang),
        'whole_blood_role': profile.get_whole_blood_role_badge(lang),
        'platelets_role': profile.get_platelets_role_badge(lang),
        'verification_label': profile.get_verification_status_label(lang),
        'days_remaining': days_remaining,
        'progress_pct': progress_pct,
        'platelets_days_remaining': platelets_days_remaining,
        'platelets_progress_pct': platelets_progress_pct,
        'badges': badges,
        'donations_count': donations_count,
        'blood_donations_count': blood_donations_count,
        'platelets_donations_count': platelets_donations_count,
        'volume_ml': volume_ml,
        'lives_saved': lives_saved,
        'compatibility': compat,
        'platelets_compatibility': platelets_compat,
        'today': today,
        'profile_form': profile_form,
        'password_form': password_form,
        'recent_donations': recent_donations,
        'recent_notices': recent_notices,
        'active_tab': active_tab,
        'profile_subtab': 'security' if request.GET.get('sub') == 'security' or request.GET.get('tab') == 'security' else 'contact',
    })


def staff_required(user):
    return user.is_authenticated and user.is_staff


@login_required
def directory(request):
    return redirect('admin_dashboard')


@user_passes_test(staff_required)
def export_donors_csv(request):
    """Export donors list to CSV with BOM for Arabic Excel support."""
    export_all = request.GET.get('scope') == 'all'
    filename = 'uni_blood_all_donors.csv' if export_all else 'uni_blood_donors.csv'
    response = HttpResponse(content_type='text/csv; charset=utf-8-sig')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    writer = csv.writer(response)
    writer.writerow([
        'الاسم الكامل', 'اسم المستخدم', 'زمرة الدم', 'رقم الهاتف', 'البريد الإلكتروني',
        'الجامعة', 'القطب', 'الكلية', 'رقم التسجيل', 'حالة التوثيق', 'الحالة',
        'عدد التبرعات', 'الوسام', 'تاريخ آخر تبرع بالدم', 'تاريخ آخر تبرع بالصفائح',
        'موافقة التواصل', 'تاريخ التسجيل',
    ])

    donors = DonorProfile.objects.select_related('user', 'university', 'campus', 'faculty').annotate(
        _donation_count=Count('donations', distinct=True)
    )
    if not export_all:
        donors = donors.filter(verification_status='APPROVED')
    for d in donors:
        writer.writerow([
            d.user.get_full_name() or d.user.username,
            d.user.username,
            d.blood_group,
            d.phone,
            d.user.email,
            d.university.name if d.university else '—',
            d.campus.name if d.campus else '—',
            d.faculty.name if d.faculty else '—',
            d.registration_number,
            d.get_verification_status_display(),
            'متاح للتبرع' if d.is_available else 'غير متاح حالياً',
            d._donation_count,
            d.milestone.get('name', ''),
            d.last_donation_date.strftime('%Y-%m-%d') if d.last_donation_date else '—',
            d.last_platelets_date.strftime('%Y-%m-%d') if d.last_platelets_date else '—',
            'نعم' if d.contact_consent else 'لا',
            d.created_at.strftime('%Y-%m-%d %H:%M') if d.created_at else '—',
        ])
    return response


@user_passes_test(staff_required)
def export_full_json(request):
    """Export complete database (users, structure, donors, donations, notices) as JSON backup."""
    from django.core import serializers as sz
    all_objects = []
    for Model in [User, University, Campus, Faculty, DonorProfile, Donation, Notice]:
        all_objects.extend(Model.objects.all())
    # Never export password hashes or session-sensitive auth fields.
    data = sz.serialize('json', all_objects, indent=2, fields=None, use_natural_foreign_keys=False)
    import json as _json
    records = _json.loads(data)
    for rec in records:
        if rec.get('model') == 'auth.user':
            for secret in ('password', 'last_login'):
                rec['fields'].pop(secret, None)
    data = _json.dumps(records, ensure_ascii=False, indent=2)
    response = HttpResponse(data, content_type='application/json; charset=utf-8')
    ts = timezone.now().strftime('%Y%m%d_%H%M%S')
    response['Content-Disposition'] = f'attachment; filename="uniblood_backup_{ts}.json"'
    return response


def _get_monthly_donations(lang='ar'):
    """Return donations per month for the last 6 months."""
    now = timezone.now()
    six_months_ago = now - timedelta(days=180)
    qs = Donation.objects.filter(donation_date__gte=six_months_ago)\
        .annotate(month=TruncMonth('donation_date'))\
        .values('month')\
        .annotate(count=Count('id'))\
        .order_by('month')
    months_dict = MONTH_NAMES.get(lang, MONTH_NAMES['ar'])
    return [
        {
            'month': months_dict.get(entry['month'].month, str(entry['month'].month)),
            'count': entry['count']
        }
        for entry in qs
    ]


def _get_blood_group_stats():
    """Return blood group distribution for approved donors."""
    approved = DonorProfile.objects.filter(verification_status='APPROVED')
    return list(approved.values('blood_group').annotate(total=Count('id')).order_by('blood_group'))


@user_passes_test(staff_required)
def admin_dashboard(request):
    lang = get_lang(request)
    profiles = DonorProfile.objects.select_related('user', 'faculty', 'campus', 'university')
    approved = profiles.filter(verification_status='APPROVED').annotate(
        _donation_count=Count('donations', distinct=True),
        _blood_donation_count=Count(
            'donations', filter=Q(donations__donation_type='BLOOD'), distinct=True
        ),
        _platelets_donation_count=Count(
            'donations', filter=Q(donations__donation_type='PLATELETS'), distinct=True
        ),
    ).prefetch_related(Prefetch(
        'donations',
        queryset=Donation.objects.select_related('confirmed_by').order_by(
            '-donation_date', '-confirmed_at'
        )[:12],
        to_attr='recent_donations_cached',
    ))
    available = sum(1 for p in approved if p.is_available)
    pending = profiles.filter(verification_status='PENDING').order_by('-created_at')

    q = request.GET.get('q', '').strip()
    bg = request.GET.get('blood_group', '').strip()
    status_filter = request.GET.get('status', '').strip()
    track = request.GET.get('track', 'all').strip()
    campus_filter = request.GET.get('campus', '').strip()

    donors_qs = approved.select_related('user', 'faculty', 'campus', 'university')
    today = timezone.localdate()

    if campus_filter:
        donors_qs = donors_qs.filter(campus_id=campus_filter)

    eligibility_field = (
        'next_platelets_eligibility_date' if track == 'platelets'
        else 'next_eligibility_date'
    )
    eligible_filter = (
        Q(**{f'{eligibility_field}__isnull': True})
        | Q(**{f'{eligibility_field}__lte': today})
    )
    ineligible_filter = Q(**{f'{eligibility_field}__gt': today})

    if status_filter == 'green':
        donors_qs = donors_qs.filter(eligible_filter)
    elif status_filter == 'red':
        donors_qs = donors_qs.filter(ineligible_filter)
    elif track in ('blood', 'platelets'):
        # With no status selected, keep the track filter scoped to eligible donors.
        donors_qs = donors_qs.filter(eligible_filter)

    if bg:
        donors_qs = donors_qs.filter(blood_group=bg)
    if q:
        donors_qs = donors_qs.filter(
            Q(user__first_name__icontains=q) |
            Q(user__last_name__icontains=q) |
            Q(user__username__icontains=q) |
            Q(registration_number__icontains=q) |
            Q(phone__icontains=q)
        )

    for d in donors_qs:
        name = d.user.get_full_name() or d.user.username
        fac_name = d.faculty.name if d.faculty else ''
        # WhatsApp outreach is only generated for donors who explicitly consented to contact.
        if d.contact_consent:
            d.wa_urgent_url = build_whatsapp_url(d.phone, get_urgent_blood_request_message(name, d.blood_group, faculty=fac_name))
            d.wa_platelets_url = build_whatsapp_url(d.phone, get_platelets_urgent_request_message(name, d.blood_group, faculty=fac_name))
            d.wa_cooldown_done_url = build_whatsapp_url(d.phone, get_cooldown_completed_message(name, d.blood_group))
            d.wa_platelets_cooldown_done_url = build_whatsapp_url(d.phone, get_platelets_cooldown_completed_message(name, d.blood_group))
        else:
            d.wa_urgent_url = ''
            d.wa_platelets_url = ''
            d.wa_cooldown_done_url = ''
            d.wa_platelets_cooldown_done_url = ''

    all_blood_choices = [b[0] for b in DonorProfile._meta.get_field('blood_group').choices]
    blood_groups_with_counts = []
    for bg_choice in all_blood_choices:
        bg_donors = [p for p in approved if p.blood_group == bg_choice]
        total_bg = len(bg_donors)
        avail_blood = sum(1 for p in bg_donors if p.is_available)
        avail_platelets = sum(1 for p in bg_donors if p.is_available_platelets)

        if avail_blood < 3:
            stock_status = 'critical'
            stock_label = STOCK_STATUS_LABELS['critical'][lang]
            stock_color = '#ef4444'
            stock_bg = 'rgba(239, 68, 68, 0.12)'
            stock_pct = min(100, max(12, int((avail_blood / 3) * 33)))
        elif avail_blood <= 8:
            stock_status = 'moderate'
            stock_label = STOCK_STATUS_LABELS['moderate'][lang]
            stock_color = '#f59e0b'
            stock_bg = 'rgba(245, 158, 11, 0.12)'
            stock_pct = min(100, int(35 + ((avail_blood - 3) / 5) * 45))
        else:
            stock_status = 'safe'
            stock_label = STOCK_STATUS_LABELS['safe'][lang]
            stock_color = '#10b981'
            stock_bg = 'rgba(16, 185, 129, 0.12)'
            stock_pct = min(100, int(80 + ((avail_blood - 8) / 10) * 20))

        blood_groups_with_counts.append({
            'group': bg_choice,
            'count': total_bg,
            'available_blood': avail_blood,
            'available_platelets': avail_platelets,
            'stock_status': stock_status,
            'stock_label': stock_label,
            'stock_color': stock_color,
            'stock_bg': stock_bg,
            'stock_pct': stock_pct,
            'is_universal_blood': (bg_choice == 'O-'),
            'is_universal_platelets': (bg_choice in ['AB+', 'AB-']),
        })

    critical_stock_count = sum(1 for b in blood_groups_with_counts if b['stock_status'] == 'critical')
    moderate_stock_count = sum(1 for b in blood_groups_with_counts if b['stock_status'] == 'moderate')
    safe_stock_count = sum(1 for b in blood_groups_with_counts if b['stock_status'] == 'safe')
    red_count = approved.count() - available
    available_platelets_count = sum(1 for p in approved if p.is_available_platelets)
    blood_donations_total = Donation.objects.filter(donation_type='BLOOD').count()
    platelets_donations_total = Donation.objects.filter(donation_type='PLATELETS').count()

    available_donors_data = [
        {
            'id': p.id,
            'name': p.user.get_full_name() or p.user.username,
            'first_name': p.user.first_name or (p.user.get_full_name() or p.user.username).split()[0],
            'phone': p.phone,
            'blood_group': p.blood_group,
            'faculty': localize_institution(p.faculty.name, lang) if p.faculty else '',
            'campus': localize_institution(p.campus.name, lang) if p.campus else '',
            'campus_id': p.campus_id,
            'university': localize_institution(p.university.name, lang) if p.university else '',
            'reg_number': p.registration_number,
            'is_available': p.is_available,
            'is_available_platelets': p.is_available_platelets,
            'contact_consent': p.contact_consent,
            'milestone': p.get_milestone(lang),
            'wa_urgent_url': build_whatsapp_url(
                p.phone,
                get_urgent_blood_request_message(
                    donor_name=p.user.get_full_name() or p.user.username,
                    blood_group=p.blood_group,
                    faculty=p.faculty.name if p.faculty else ''
                )
            ) if p.contact_consent else '',
            'wa_platelets_url': build_whatsapp_url(
                p.phone,
                get_platelets_urgent_request_message(
                    donor_name=p.user.get_full_name() or p.user.username,
                    blood_group=p.blood_group,
                    faculty=p.faculty.name if p.faculty else ''
                )
            ) if p.contact_consent else '',
        }
        for p in approved if p.contact_consent and (p.is_available or p.is_available_platelets)
    ]

    cooldown_ended_donors = [
        d for d in approved if (d.is_available or d.is_available_platelets) and (d.last_donation_date is not None or d.last_platelets_date is not None)
    ]
    for cd in cooldown_ended_donors:
        if not cd.contact_consent:
            cd.wa_cooldown_done_url = ''
            continue
        cd_name = cd.user.get_full_name() or cd.user.username
        cd.wa_cooldown_done_url = build_whatsapp_url(cd.phone, get_cooldown_completed_message(cd_name, cd.blood_group))

    donors_list_data = {}
    for d in donors_qs:
        name = d.user.get_full_name() or d.user.username
        donations_list = [
            {
                'date': don.donation_date.strftime('%Y/%m/%d'),
                'type': DONATION_TYPE_LABELS.get(don.donation_type, {}).get(lang, don.get_donation_type_display()),
                'type_code': don.donation_type,
                'by': don.confirmed_by.get_full_name() or don.confirmed_by.username,
            }
            for don in d.recent_donations_cached
        ]
        donors_list_data[str(d.id)] = {
            'id': d.id,
            'name': name,
            'username': d.user.username,
            'phone': d.phone if d.contact_consent else '',
            'contact_consent': d.contact_consent,
            'email': d.user.email or '—',
            'blood_group': d.blood_group,
            'faculty': localize_institution(d.faculty.name, lang) if d.faculty else '—',
            'campus': localize_institution(d.campus.name, lang) if d.campus else '—',
            'campus_id': d.campus_id,
            'reg_number': d.registration_number,
            'verify_url': reverse('verify_donor', args=[d.registration_number]),
            'is_available': d.is_available,
            'is_available_platelets': d.is_available_platelets,
            'days_until': d.days_until_eligible,
            'days_until_platelets': d.days_until_platelets_eligible,
            'last_donation': d.last_donation_date.strftime('%Y/%m/%d') if d.last_donation_date else None,
            'last_platelets': d.last_platelets_date.strftime('%Y/%m/%d') if d.last_platelets_date else None,
            'next_eligibility': d.next_eligibility_date.strftime('%Y/%m/%d') if d.next_eligibility_date else None,
            'next_platelets_eligibility': d.next_platelets_eligibility_date.strftime('%Y/%m/%d') if d.next_platelets_eligibility_date else None,
            'donations_count': d._donation_count,
            'blood_donations_count': d._blood_donation_count,
            'platelets_donations_count': d._platelets_donation_count,
            'milestone': d.get_milestone(lang),
            'donations': donations_list,
            'wa_urgent_url': d.wa_urgent_url,
            'wa_platelets_url': d.wa_platelets_url,
            'wa_cooldown_done_url': d.wa_cooldown_done_url,
        }

    pending_list_data = {}
    for p in pending:
        pending_list_data[str(p.id)] = {
            'id': p.id,
            'name': p.user.get_full_name() or p.user.username,
            'username': p.user.username,
            'email': p.user.email or '—',
            'phone': p.phone,
            'blood_group': p.blood_group,
            'reg_number': p.registration_number,
            'university': localize_institution(p.university.name, lang) if p.university else '—',
            'campus': localize_institution(p.campus.name, lang) if p.campus else '—',
            'faculty': localize_institution(p.faculty.name, lang) if p.faculty else '—',
            'created_at': p.created_at.strftime('%Y/%m/%d %H:%M') if p.created_at else '—',
            'contact_consent': p.contact_consent,
            'approve_url': reverse('approve_donor', args=[p.id]),
            'reject_url': reverse('reject_donor', args=[p.id]),
        }

    recent_donations = Donation.objects.select_related(
        'donor__user', 'donor__faculty', 'donor__campus', 'confirmed_by'
    ).order_by('-donation_date', '-confirmed_at')[:60]

    active_faculties = Prefetch('faculties', queryset=Faculty.objects.filter(is_active=True))
    active_campuses = Prefetch('campuses', queryset=Campus.objects.filter(is_active=True).prefetch_related(active_faculties))
    universities = University.objects.filter(is_active=True).prefetch_related(active_campuses)
    academic_stats = {
        'universities': universities.count(),
        'campuses': Campus.objects.filter(is_active=True, university__is_active=True).count(),
        'faculties': Faculty.objects.filter(is_active=True, campus__is_active=True, campus__university__is_active=True).count(),
    }

    has_active_filters = bool(q or bg or status_filter or campus_filter or (track and track != 'all'))
    active_tab = request.GET.get('tab', '').strip()
    if not active_tab:
        active_tab = 'donors' if has_active_filters else 'overview'
    if active_tab not in ('overview', 'approvals', 'donors', 'donations', 'academic'):
        active_tab = 'overview'

    monthly_stats = _get_monthly_donations(lang)
    blood_stats = _get_blood_group_stats()

    return render(request, 'adminpanel/dashboard.html', {
        'total': profiles.count(),
        'approved_count': approved.count(),
        'available_count': available,
        'available_platelets_count': available_platelets_count,
        'pending': pending,
        'pending_count': pending.count(),
        'donors': donors_qs,
        'cooldown_ended_donors': cooldown_ended_donors,
        'recent_donations': recent_donations,
        'universities': universities,
        'academic_stats': academic_stats,
        'selected_group': bg,
        'selected_status': status_filter,
        'selected_track': track,
        'selected_campus': campus_filter,
        'has_active_filters': has_active_filters,
        'active_tab': active_tab,
        'campuses': Campus.objects.filter(is_active=True, university__is_active=True),
        'search_q': q,
        'blood_groups': all_blood_choices,
        'blood_groups_with_counts': blood_groups_with_counts,
        'critical_stock_count': critical_stock_count,
        'moderate_stock_count': moderate_stock_count,
        'safe_stock_count': safe_stock_count,
        'red_count': red_count,
        'total_donations': Donation.objects.count(),
        'blood_donations_total': blood_donations_total,
        'platelets_donations_total': platelets_donations_total,
        'available_donors_json': json.dumps(available_donors_data, ensure_ascii=False),
        'donors_dossier_json': json.dumps(donors_list_data, ensure_ascii=False),
        'pending_dossier_json': json.dumps(pending_list_data, ensure_ascii=False),
        'chart_blood_groups_json': json.dumps(blood_stats),
        'chart_monthly_donations_json': json.dumps(monthly_stats, ensure_ascii=False),
        'chart_blood_groups': blood_stats,
        'chart_monthly_donations': monthly_stats,
    })


@user_passes_test(staff_required)
def bulk_approve_donors(request):
    """Approve multiple pending donor requests in one click."""
    lang = get_lang(request)
    if request.method == 'POST':
        ids = request.POST.getlist('selected_profiles')
        if ids:
            profiles_to_approve = DonorProfile.objects.filter(id__in=ids, verification_status='PENDING')
            count = 0
            for p in profiles_to_approve:
                p.verification_status = 'APPROVED'
                p.approved_at = timezone.now()
                p.save(update_fields=['verification_status', 'approved_at'])
                Notice.objects.create(
                    user=p.user,
                    title='تم قبول طلبك',
                    body='تم اعتماد حسابك في منصة قطرة.'
                )
                count += 1
            messages.success(request, bi(
                f'تم قبول واعتماد {count} متبرع دفعة واحدة بنجاح.',
                f'{count} donor applications were approved.',
                lang
            ))
        else:
            messages.warning(request, bi(
                'يرجى تحديد طلب واحد على الأقل للاعتماد.',
                'Please select at least one pending request.',
                lang
            ))
    return redirect(f"{reverse('admin_dashboard')}?tab=approvals")


@user_passes_test(staff_required)
def admin_stats_api(request):
    """JSON API endpoint for chart data (blood group distribution & monthly donations)."""
    lang = get_lang(request)
    groups = _get_blood_group_stats()
    monthly = _get_monthly_donations(lang)
    return JsonResponse({
        'blood_groups': groups,
        'monthly_donations': monthly,
    })


@user_passes_test(staff_required)
def approve_donor(request, profile_id):
    lang = get_lang(request)
    if request.method == 'POST':
        p = get_object_or_404(DonorProfile, pk=profile_id)
        p.verification_status = 'APPROVED'
        p.approved_at = timezone.now()
        p.save(update_fields=['verification_status', 'approved_at'])
        Notice.objects.create(
            user=p.user,
            title='تم قبول طلبك',
            body='تم اعتماد حسابك في منصة قطرة.'
        )
        name = p.user.get_full_name() or p.user.username
        messages.success(request, bi(
            f'تم قبول المتبرع {name} بنجاح.',
            f'Donor {name} has been approved.',
            lang
        ))
    return redirect(f"{reverse('admin_dashboard')}?tab=approvals")


@user_passes_test(staff_required)
def reject_donor(request, profile_id):
    lang = get_lang(request)
    if request.method == 'POST':
        p = get_object_or_404(DonorProfile, pk=profile_id)
        p.verification_status = 'REJECTED'
        p.save(update_fields=['verification_status'])
        name = p.user.get_full_name() or p.user.username
        messages.success(request, bi(
            f'تم رفض طلب {name}.',
            f'Application for {name} was rejected.',
            lang
        ))
    return redirect(f"{reverse('admin_dashboard')}?tab=approvals")


@user_passes_test(staff_required)
def confirm_donation(request, profile_id):
    lang = get_lang(request)
    if request.method == 'POST':
        p = get_object_or_404(DonorProfile, pk=profile_id, verification_status='APPROVED')
        donation_type = request.POST.get('donation_type', 'BLOOD')
        notes = request.POST.get('notes', '').strip()
        from django.db import transaction
        with transaction.atomic():
            Donation.objects.create(
                donor=p,
                donation_date=timezone.localdate(),
                donation_type=donation_type,
                notes=notes,
                confirmed_by=request.user
            )
            p.refresh_from_db()
            name = p.user.get_full_name() or p.user.username

            if donation_type == 'PLATELETS':
                days = platelet_interval_days()
                interval_label = format_interval(days, 'day', lang)
                Notice.objects.create(
                    user=p.user,
                    title='تم تسجيل عملية التبرع بالصفائح الدموية',
                    body=f'شكراً لمساهمتك النبيلة بالتبرع بالصفائح الدموية اليوم {timezone.localdate()}. دخلت في فترة راحة {interval_label}، وموعد الأهلية القادم: {p.next_platelets_eligibility_date}.'
                )
                messages.success(request, bi(
                    f'تم تسجيل تبرع {name} بالصفائح الدموية بنجاح. فترة راحة {interval_label} (حتى {p.next_platelets_eligibility_date}).',
                    f'Platelet donation confirmed for {name}. Recovery interval: {format_interval(days, "day", "en")} (until {p.next_platelets_eligibility_date}).',
                    lang
                ))
            else:
                months = whole_blood_interval_months()
                interval_label = format_interval(months, 'month', lang)
                Notice.objects.create(
                    user=p.user,
                    title='تم تسجيل عملية التبرع بالدم',
                    body=f'شكراً لمساهمتك النبيلة اليوم {timezone.localdate()}. دخلت في فترة راحة بيولوجية لمدة {interval_label}، وموعد الأهلية القادم: {p.next_eligibility_date}.'
                )
                messages.success(request, bi(
                    f'تم تسجيل تبرع {name} بالدم بنجاح، ودخوله فترة راحة طبية لمدة {interval_label} حتى {p.next_eligibility_date}.',
                    f'Whole blood donation confirmed for {name}. Recovery interval: {format_interval(months, "month", "en")} (until {p.next_eligibility_date}).',
                    lang
                ))
    return redirect(f"{reverse('admin_dashboard')}?tab=donors")


@user_passes_test(staff_required)
def reset_eligibility(request, profile_id):
    lang = get_lang(request)
    if request.method == 'POST':
        p = get_object_or_404(DonorProfile, pk=profile_id, verification_status='APPROVED')
        reset_type = request.POST.get('reset_type', 'all')
        name = p.user.get_full_name() or p.user.username
        if reset_type == 'platelets':
            p.next_platelets_eligibility_date = None
            p.save(update_fields=['next_platelets_eligibility_date'])
            messages.success(request, bi(
                f'تمت إعادة تعيين أهلية الصفائح الدموية لـ {name} بنجاح.',
                f'Platelet eligibility reset for {name}.',
                lang
            ))
        else:
            p.next_eligibility_date = None
            p.next_platelets_eligibility_date = None
            p.save(update_fields=['next_eligibility_date', 'next_platelets_eligibility_date'])
            messages.success(request, bi(
                f'تمت إعادة تفعيل أهلية {name} للتبرع فوراً بنجاح.',
                f'Donation eligibility restored immediately for {name}.',
                lang
            ))
    return redirect(f"{reverse('admin_dashboard')}?tab=donors")


@login_required
def profile(request):
    """Account settings handler integrated seamlessly with Donor and Admin workspaces."""
    lang = get_lang(request)
    profile_obj = getattr(request.user, 'donor_profile', None)

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'update_profile' and profile_obj:
            profile_form = ProfileUpdateForm(request.POST, user=request.user, profile=profile_obj, lang=lang)
            if profile_form.is_valid():
                try:
                    with transaction.atomic():
                        profile_form.save()
                except Exception:
                    logger.exception('Profile update failed.')
                    messages.error(request, bi(
                        'تعذر حفظ التعديل. راجع البيانات وحاول مجدداً.',
                        'We could not save the changes. Review the details and try again.',
                        lang
                    ))
                    return redirect('/dashboard/?tab=profile&sub=contact')
                messages.success(request, bi(
                    'تم تحديث بيانات الاتصال بنجاح.',
                    'Contact information updated successfully.',
                    lang
                ))
                return redirect('admin_dashboard' if request.user.is_staff else f"{reverse('dashboard')}?tab=profile")
            else:
                error_msgs = [err for errs in profile_form.errors.values() for err in errs]
                detailed_error = " ".join(error_msgs) if error_msgs else bi('يرجى مراجعة الحقول.', 'Please check your input.', lang)
                messages.error(request, bi(
                    f'تعذر تحديث البيانات: {detailed_error}',
                    f'Could not update profile: {detailed_error}',
                    lang
                ))
                if request.user.is_staff:
                    return redirect('/admin-panel/?open_settings=1')
                return redirect('/dashboard/?tab=profile&sub=contact')
        elif action == 'change_password':
            password_form = PasswordChangeForm(user=request.user, data=request.POST)
            if password_form.is_valid():
                user = password_form.save()
                update_session_auth_hash(request, user)
                messages.success(request, bi(
                    'تم تغيير كلمة المرور بنجاح.',
                    'Password changed successfully.',
                    lang
                ))
                if request.user.is_staff:
                    return redirect('admin_dashboard')
                return redirect(f"{reverse('dashboard')}?tab=profile")
            else:
                error_msgs = [err for errs in password_form.errors.values() for err in errs]
                detailed_error = " ".join(error_msgs) if error_msgs else bi(
                    'يرجى التأكد من صحة كلمة المرور الحالية وتطابق الحقلين.',
                    'Please verify your current password and ensure the new passwords match.',
                    lang
                )
                messages.error(request, bi(
                    f'تعذر تغيير كلمة المرور: {detailed_error}',
                    f'Could not change password: {detailed_error}',
                    lang
                ))
                if request.user.is_staff:
                    return redirect('/admin-panel/?open_settings=1')
                return redirect('/dashboard/?tab=profile&sub=security')
        return redirect('admin_dashboard' if request.user.is_staff else 'dashboard')

    if request.user.is_staff:
        return redirect('/admin-panel/?open_settings=1')
    if not profile_obj:
        return redirect('login')
    return redirect('/dashboard/?tab=profile')


def custom_password_reset(request):
    """
    Non-enumerating password reset handler.
    Does not leak whether an email or username exists in the database.
    Password-reset messages are stored by the local file-based email backend.
    """
    lang = get_lang(request)
    error = None

    if request.method == 'POST':
        query = request.POST.get('email', '').strip()
        if not query:
            error = bi(
                'يرجى إدخال البريد الإلكتروني أو اسم المستخدم.',
                'Please enter your email address or username.',
                lang
            )
        else:
            user = User.objects.filter(Q(email__iexact=query) | Q(username__iexact=query)).first()
            reset_payload = {'submitted': True}
            if user and user.email:
                uid = urlsafe_base64_encode(force_bytes(user.pk))
                token = default_token_generator.make_token(user)
                reset_path = reverse('password_reset_confirm', kwargs={'uidb64': uid, 'token': token})
                reset_url = request.build_absolute_uri(reset_path)

                try:
                    subject = bi(
                        'استعادة كلمة المرور | منصة قطرة',
                        'Password Reset | Qatra Platform',
                        lang
                    )
                    message = bi(
                        f"مرحباً {user.get_full_name() or user.username}،\n\nلاستعادة كلمة المرور الخاصة بحسابك، يرجى النقر على الرابط التالي:\n{reset_url}\n\nفريق قطرة",
                        f"Hello {user.get_full_name() or user.username},\n\nTo reset your Qatra account password, please visit:\n{reset_url}\n\nQatra Team",
                        lang
                    )
                    send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=True)
                except Exception:
                    pass

                if settings.DEBUG and not user.is_staff:
                    reset_payload['dev_reset_url'] = reset_url

            request.session['reset_success_data'] = reset_payload
            return redirect('password_reset_done')

    return render(request, 'registration/password_reset_form.html', {'custom_error': error})


def custom_password_reset_done(request):
    reset_data = request.session.get('reset_success_data', {})
    return render(request, 'registration/password_reset_done.html', {
        'reset_data': reset_data,
    })


@login_required
def mark_notices_read(request):
    if request.method == 'POST':
        request.user.notices.filter(is_read=False).update(is_read=True)
        return JsonResponse({'status': 'ok'})
    return JsonResponse({'status': 'error'}, status=400)


def manifest_view(request):
    lang = get_lang(request)
    manifest_data = {
        "name": bi("قَطْرَة — جامعة قاصدي مرباح ورقلة", "Qatra — Kasdi Merbah University Ouargla", lang),
        "short_name": bi("قَطْرَة", "Qatra", lang),
        "description": bi(
            "المنظومة الرقمية للتبرع بالدم بجامعة قاصدي مرباح - ورقلة",
            "Digital blood donation network at Kasdi Merbah University - Ouargla",
            lang
        ),
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "background_color": "#08090C",
        "theme_color": "#E31845",
        "orientation": "portrait-primary",
        "dir": "rtl" if lang == 'ar' else "ltr",
        "lang": lang,
        "categories": ["medical", "health", "education"],
        "icons": [
            {"src": "/static/img/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": "/static/img/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
            {"src": "/static/img/icon-maskable.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
            {"src": "/static/img/apple-touch-icon.png", "sizes": "180x180", "type": "image/png"}
        ],
        "shortcuts": [
            {
                "name": bi("لوحة المتبرع", "Donor Workspace", lang),
                "short_name": bi("لوحتي", "Dashboard", lang),
                "description": bi("الوصول السريع إلى حالة الأهلية والبطاقة الرقمية", "Quick access to eligibility and digital pass", lang),
                "url": "/dashboard/",
                "icons": [{"src": "/static/img/icon-192.png", "sizes": "192x192"}]
            },
            {
                "name": bi("تسجيل متبرع جديد", "Create Donor Account", lang),
                "short_name": bi("تسجيل", "Register", lang),
                "description": bi("الانضمام إلى قائمة المتبرعين المعتمدين بالجامعة", "Join the university blood donor registry", lang),
                "url": "/register/",
                "icons": [{"src": "/static/img/icon-192.png", "sizes": "192x192"}]
            },
            {
                "name": bi("مركز الإدارة الموحد", "Admin Console", lang),
                "short_name": bi("الإدارة", "Admin", lang),
                "description": bi("إدارة المتابعة الطبية وحملات التبرع بالجامعة", "Manage donor approvals and clinical operations", lang),
                "url": "/admin-panel/",
                "icons": [{"src": "/static/img/icon-192.png", "sizes": "192x192"}]
            }
        ]
    }
    response = HttpResponse(
        json.dumps(manifest_data, ensure_ascii=False, indent=2),
        content_type='application/manifest+json; charset=utf-8'
    )
    response['Cache-Control'] = 'public, max-age=86400'
    return response


def service_worker_view(request):
    sw_path = settings.BASE_DIR / 'static' / 'js' / 'sw.js'
    try:
        with open(sw_path, 'r', encoding='utf-8') as f:
            content = f.read()
    except Exception:
        content = "console.warn('SW script not found');"
    response = HttpResponse(content, content_type='application/javascript; charset=utf-8')
    response['Service-Worker-Allowed'] = '/'
    response['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    return response


def offline_view(request):
    return render(request, 'offline.html')


def verify_donor(request, registration_number):
    lang = get_lang(request)
    registration_number = registration_number.strip()
    donor = DonorProfile.objects.select_related('user', 'university', 'campus', 'faculty')\
        .prefetch_related('donations')\
        .filter(registration_number=registration_number).first()
    return render(request, 'donors/verify_pass.html', {
        'donor': donor,
        'donor_milestone': donor.get_milestone(lang) if donor else None,
        'donor_status_label': donor.get_verification_status_label(lang) if donor else None,
        'reg_number': registration_number,
        'now': timezone.now(),
    })
