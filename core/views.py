import csv
import json
from datetime import timedelta
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import login, update_session_auth_hash
from django.contrib.auth.models import User
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Count, Q
from django.db.models.functions import TruncMonth
from django.http import JsonResponse, HttpResponse
from django.utils import timezone
from django.conf import settings
from django.urls import reverse
from django.utils.http import urlsafe_base64_encode
from django.utils.encoding import force_bytes
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from .forms import RegisterForm, ProfileUpdateForm
from .models import DonorProfile, Donation, University, Campus, Faculty, Notice
from .whatsapp import (
    build_whatsapp_url,
    get_urgent_blood_request_message,
    get_cooldown_completed_message,
    get_donation_confirmed_message,
    get_platelets_urgent_request_message,
    get_platelets_cooldown_completed_message,
)

def home(request):
    return redirect('login')

def register(request):
    form = RegisterForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            user = form.save()
            login(request, user)
            messages.success(request, 'تم إرسال طلبك بنجاح. حسابك الآن قيد مراجعة الإدارة.')
            return redirect('dashboard')
        except Exception as e:
            form.add_error(None, 'حدث خطأ أثناء حفظ الحساب، يرجى المحاولة مرة أخرى أو التأكد من عدم تكرار البيانات.')
    
    import json
    campus_faculties_map = {
        str(c.id): [{'id': f.id, 'name': f.name} for f in c.faculties.all()]
        for c in Campus.objects.all()
    }
    return render(request, 'registration/register.html', {
        'form': form,
        'campus_faculties_json': json.dumps(campus_faculties_map, ensure_ascii=False),
        'current_user': request.user if request.user.is_authenticated else None
    })

@login_required
def dashboard(request):
    if request.user.is_staff:
        return redirect('admin_dashboard')
    try:
        profile = request.user.donor_profile
    except DonorProfile.DoesNotExist:
        return redirect('login')
    
    today = timezone.localdate()
    days_remaining = 0
    progress_pct = 100
    if profile.next_eligibility_date and profile.next_eligibility_date > today:
        days_remaining = (profile.next_eligibility_date - today).days
        total_interval_days = settings.DONATION_ELIGIBILITY_INTERVAL_MONTHS * 30
        passed = max(0, total_interval_days - days_remaining)
        progress_pct = min(100, max(5, int((passed / total_interval_days) * 100)))
    elif profile.is_available and profile.last_donation_date:
        # Auto-create congratulations notice when cooldown ends if not already created
        if not Notice.objects.filter(user=request.user, title__icontains='اكتملت فترة الراحة').exists():
            Notice.objects.create(
                user=request.user,
                title='اكتملت فترة الراحة البيولوجية',
                body='تهانينا! لقد اكتملت فترة الراحة البيولوجية (3 أشهر) بنجاح. دمك الآن في أتم الجاهزية للعودة والمساهمة في إنقاذ الأرواح.'
            )
    
    donations_count = profile.donations.count()
    blood_donations_count = profile.donations.filter(donation_type='BLOOD').count()
    platelets_donations_count = profile.donations.filter(donation_type='PLATELETS').count()
    volume_ml = blood_donations_count * 450
    lives_saved = (blood_donations_count * 3) + (platelets_donations_count * 2)

    # Platelets cooldown tracking
    platelets_days_remaining = 0
    platelets_progress_pct = 100
    if profile.next_platelets_eligibility_date and profile.next_platelets_eligibility_date > today:
        platelets_days_remaining = (profile.next_platelets_eligibility_date - today).days
        total_plt_days = getattr(settings, 'PLATELETS_ELIGIBILITY_INTERVAL_DAYS', 30)
        plt_passed = max(0, total_plt_days - platelets_days_remaining)
        platelets_progress_pct = min(100, max(5, int((plt_passed / total_plt_days) * 100)))

    # Medically accurate blood compatibility table (Red Blood Cells / Whole Blood)
    COMPATIBILITY = {
        'O-': {'give': ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'], 'receive': ['O-'], 'role': 'المعطي العام الشامل لكريات الدم الحمراء'},
        'O+': {'give': ['A+', 'B+', 'AB+', 'O+'], 'receive': ['O+', 'O-'], 'role': 'معطي إيجابي شائع ينقذ أكثر من 80% من الحالات الطارئة'},
        'A-': {'give': ['A+', 'A-', 'AB+', 'AB-'], 'receive': ['A-', 'O-'], 'role': 'متوافق مع فصائل A و AB السالبة والموجبة'},
        'A+': {'give': ['A+', 'AB+'], 'receive': ['A+', 'A-', 'O+', 'O-'], 'role': 'معطي لزمر A+ و AB+ الأكثر انتشاراً في المشافي'},
        'B-': {'give': ['B+', 'B-', 'AB+', 'AB-'], 'receive': ['B-', 'O-'], 'role': 'متوافق مع فصائل B و AB السالبة والموجبة'},
        'B+': {'give': ['B+', 'AB+'], 'receive': ['B+', 'B-', 'O+', 'O-'], 'role': 'معطي لزمر B+ و AB+'},
        'AB-': {'give': ['AB+', 'AB-'], 'receive': ['AB-', 'A-', 'B-', 'O-'], 'role': 'فصيلة نادرة مستقبلة للكريات السالبة'},
        'AB+': {'give': ['AB+'], 'receive': ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'], 'role': 'المستقبل العام الشامل لكريات الدم الحمراء'},
    }
    compat = COMPATIBILITY.get(profile.blood_group, {'give': [], 'receive': [], 'role': ''})

    # Medically accurate platelets & plasma compatibility matrix (Apheresis Matrix)
    PLATELETS_COMPATIBILITY = {
        'AB+': {
            'give': ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'],
            'receive': ['AB+', 'AB-'],
            'role': 'معطي عام للصفائح الدموية والبلازما',
            'notes': 'بلازما هذه الزمرة خالية تماماً من الأجسام المضادة، مما يجعل صفائحك الخيار الأول لمرضى الأورام واللوكيميا.'
        },
        'AB-': {
            'give': ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'],
            'receive': ['AB-'],
            'role': 'معطي عام للصفائح الدموية والبلازما',
            'notes': 'معطي عام للصفائح لجميع الفصائل بدون أي تفاعل مناعي، دورها إنقاذي استثنائي في العمليات الكبرى.'
        },
        'A+': {
            'give': ['A+', 'A-', 'AB+', 'AB-'],
            'receive': ['A+', 'A-', 'O+', 'O-'],
            'role': 'متبرع صفائح لزمر A و AB',
            'notes': 'تسد صفائحك حاجة أكثر من 45% من المرضى المنومين في المستشفيات الجامعية.'
        },
        'A-': {
            'give': ['A+', 'A-', 'AB+', 'AB-'],
            'receive': ['A-', 'O-'],
            'role': 'متبرع صفائح لزمر A و AB السالبة والموجبة',
            'notes': 'صفائح نادرة وحيوية لحالات النزيف الحاد وأمراض الدم.'
        },
        'B+': {
            'give': ['B+', 'B-', 'AB+', 'AB-'],
            'receive': ['B+', 'B-', 'O+', 'O-'],
            'role': 'متبرع صفائح لزمر B و AB',
            'notes': 'صفائحك حيوية لمرضى الثلاسيميا وجراحة القلب المفتوح وزراعة النخاع.'
        },
        'B-': {
            'give': ['B+', 'B-', 'AB+', 'AB-'],
            'receive': ['B-', 'O-'],
            'role': 'متبرع صفائح لزمر B و AB السالبة والموجبة',
            'notes': 'فصيلة مطلوبة بصورة عاجلة عند نقص مخزون مصالح حقن الدم.'
        },
        'O+': {
            'give': ['O+', 'O-'],
            'receive': ['O+', 'A+', 'B+', 'AB+'],
            'role': 'المعطي الأوسع للدم الكامل ومستقبل آمن للصفائح',
            'notes': 'تمنح صفائحك لأصحاب زمرة O، وتستقبل الصفائح بأمان من جميع الزمر عند الحاجة.'
        },
        'O-': {
            'give': ['O-'],
            'receive': ['O-', 'O+', 'A-', 'A+', 'B-', 'B+', 'AB-', 'AB+'],
            'role': 'المعطي العام للدم الكامل ومستقبل آمن للصفائح',
            'notes': 'حاملو هذه الزمرة هم أعظم معطي للدم الكامل عالمياً، ويمكنهم استقبال الصفائح من أي متبرع.'
        },
    }
    platelets_compat = PLATELETS_COMPATIBILITY.get(profile.blood_group, {'give': [], 'receive': [], 'role': '', 'notes': ''})

    badges = [
        {
            'id': 'bronze',
            'title': 'المتبرع البرونزي',
            'desc': 'تسجيل أول عملية تبرع مؤكدة بنجاح',
            'icon': 'fa-solid fa-shield-heart',
            'unlocked': donations_count >= 1,
            'color': '#d97706',
            'target': 1,
        },
        {
            'id': 'silver',
            'title': 'المتبرع الفضي',
            'desc': 'إتمام 3 عمليات تبرع مؤكدة بالدم أو الصفائح',
            'icon': 'fa-solid fa-medal',
            'unlocked': donations_count >= 3,
            'color': '#94a3b8',
            'target': 3,
        },
        {
            'id': 'gold',
            'title': 'المتبرع الذهبي',
            'desc': 'إتمام 5 عمليات تبرع مؤكدة ونبيلة',
            'icon': 'fa-solid fa-award',
            'unlocked': donations_count >= 5,
            'color': '#f59e0b',
            'target': 5,
        },
        {
            'id': 'ambassador',
            'title': 'سفير الحياة الجامعي',
            'desc': 'إتمام 10 تبرعات — مؤهل لشهادة تكريم رئيس الجامعة',
            'icon': 'fa-solid fa-gem',
            'unlocked': donations_count >= 10,
            'color': '#38bdf8',
            'target': 10,
        },
    ]

    profile_form = ProfileUpdateForm(user=request.user, profile=profile, initial={
        'first_name': request.user.first_name,
        'last_name': request.user.last_name,
        'email': request.user.email,
        'phone': profile.phone,
        'contact_consent': profile.contact_consent,
    })
    password_form = PasswordChangeForm(user=request.user)

    verify_url = request.build_absolute_uri(reverse('verify_donor', args=[profile.registration_number]))
    qr_code_svg = profile.build_qr_svg(verify_url)

    return render(request, 'donors/dashboard.html', {
        'profile': profile,
        'qr_code_svg': qr_code_svg,
        'milestone': profile.milestone,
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

    donors = DonorProfile.objects.select_related('user', 'university', 'campus', 'faculty')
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
            d.donations.count(),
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
    data = sz.serialize('json', all_objects, indent=2)
    response = HttpResponse(data, content_type='application/json; charset=utf-8')
    ts = timezone.now().strftime('%Y%m%d_%H%M%S')
    response['Content-Disposition'] = f'attachment; filename="uniblood_backup_{ts}.json"'
    return response

ARABIC_MONTHS = {
    1: 'يناير', 2: 'فبراير', 3: 'مارس', 4: 'أبريل',
    5: 'مايو', 6: 'يونيو', 7: 'يوليو', 8: 'أغسطس',
    9: 'سبتمبر', 10: 'أكتوبر', 11: 'نوفمبر', 12: 'ديسمبر'
}

def _get_monthly_donations():
    """Return donations per month for the last 6 months."""
    now = timezone.now()
    six_months_ago = now - timedelta(days=180)
    qs = Donation.objects.filter(donation_date__gte=six_months_ago)\
        .annotate(month=TruncMonth('donation_date'))\
        .values('month')\
        .annotate(count=Count('id'))\
        .order_by('month')
    return [
        {
            'month': ARABIC_MONTHS.get(entry['month'].month, str(entry['month'].month)),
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
    profiles = DonorProfile.objects.select_related('user', 'faculty', 'campus')
    approved = profiles.filter(verification_status='APPROVED')
    available = sum(1 for p in approved if p.is_available)
    pending = profiles.filter(verification_status='PENDING').order_by('-created_at')

    # Filters: Search, Blood Group, Availability Status (Green/Red), Clinical Track (Blood / Platelets), Campus
    q = request.GET.get('q', '').strip()
    bg = request.GET.get('blood_group', '').strip()
    status_filter = request.GET.get('status', '').strip()
    track = request.GET.get('track', 'all').strip()
    campus_filter = request.GET.get('campus', '').strip()

    donors_qs = approved.select_related('user', 'faculty', 'campus')
    today = timezone.localdate()

    # Campus filter
    if campus_filter:
        donors_qs = donors_qs.filter(campus_id=campus_filter)

    # Track filter: Whole Blood vs Platelets Apheresis
    if track == 'blood':
        donors_qs = donors_qs.filter(Q(next_eligibility_date__isnull=True) | Q(next_eligibility_date__lte=today))
    elif track == 'platelets':
        donors_qs = donors_qs.filter(Q(next_platelets_eligibility_date__isnull=True) | Q(next_platelets_eligibility_date__lte=today))

    if status_filter == 'green':
        donors_qs = donors_qs.filter(Q(next_eligibility_date__isnull=True) | Q(next_eligibility_date__lte=today))
    elif status_filter == 'red':
        donors_qs = donors_qs.filter(next_eligibility_date__gt=today)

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

    # Attach pre-calculated WhatsApp URLs to donors
    for d in donors_qs:
        name = d.user.get_full_name() or d.user.username
        fac_name = d.faculty.name if d.faculty else ''
        d.wa_urgent_url = build_whatsapp_url(d.phone, get_urgent_blood_request_message(name, d.blood_group, faculty=fac_name))
        d.wa_platelets_url = build_whatsapp_url(d.phone, get_platelets_urgent_request_message(name, d.blood_group, faculty=fac_name))
        d.wa_cooldown_done_url = build_whatsapp_url(d.phone, get_cooldown_completed_message(name, d.blood_group))
        d.wa_platelets_cooldown_done_url = build_whatsapp_url(d.phone, get_platelets_cooldown_completed_message(name, d.blood_group))

    # Blood group distribution with dual counts and clinical stock gauges
    all_blood_choices = [b[0] for b in DonorProfile._meta.get_field('blood_group').choices]
    blood_groups_with_counts = []
    for bg_choice in all_blood_choices:
        bg_donors = [p for p in approved if p.blood_group == bg_choice]
        total_bg = len(bg_donors)
        avail_blood = sum(1 for p in bg_donors if p.is_available)
        avail_platelets = sum(1 for p in bg_donors if p.is_available_platelets)

        # Clinical Stock Gauge:
        # < 3: Critical (حرج جداً) 🔴
        # 3 to 8: Moderate (متوسط) 🟡
        # >= 9: Safe (آمن وكافٍ) 🟢
        if avail_blood < 3:
            stock_status = 'critical'
            stock_label = 'حرج'
            stock_badge = 'fa-solid fa-triangle-exclamation'
            stock_color = '#ef4444'
            stock_bg = 'rgba(239, 68, 68, 0.12)'
            stock_pct = min(100, max(12, int((avail_blood / 3) * 33)))
        elif avail_blood <= 8:
            stock_status = 'moderate'
            stock_label = 'متوسط'
            stock_badge = 'fa-solid fa-circle-half-stroke'
            stock_color = '#f59e0b'
            stock_bg = 'rgba(245, 158, 11, 0.12)'
            stock_pct = min(100, int(35 + ((avail_blood - 3) / 5) * 45))
        else:
            stock_status = 'safe'
            stock_label = 'آمن'
            stock_badge = 'fa-solid fa-circle-check'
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
            'stock_badge': stock_badge,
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

    # Available donors list for WhatsApp broadcast
    available_donors_data = [
        {
            'id': p.id,
            'name': p.user.get_full_name() or p.user.username,
            'first_name': p.user.first_name or (p.user.get_full_name() or p.user.username).split()[0],
            'phone': p.phone,
            'blood_group': p.blood_group,
            'faculty': p.faculty.name if p.faculty else '',
            'campus': p.campus.name if p.campus else '',
            'campus_id': p.campus_id,
            'university': p.university.name if p.university else '',
            'reg_number': p.registration_number,
            'is_available': p.is_available,
            'is_available_platelets': p.is_available_platelets,
            'milestone': p.milestone,
            'wa_urgent_url': build_whatsapp_url(
                p.phone,
                get_urgent_blood_request_message(
                    donor_name=p.user.get_full_name() or p.user.username,
                    blood_group=p.blood_group,
                    faculty=p.faculty.name if p.faculty else ''
                )
            ),
            'wa_platelets_url': build_whatsapp_url(
                p.phone,
                get_platelets_urgent_request_message(
                    donor_name=p.user.get_full_name() or p.user.username,
                    blood_group=p.blood_group,
                    faculty=p.faculty.name if p.faculty else ''
                )
            ),
        }
        for p in approved if (p.is_available or p.is_available_platelets)
    ]

    # Donors who completed their cooldown and are back to Green 🟢
    cooldown_ended_donors = [
        d for d in approved if (d.is_available or d.is_available_platelets) and (d.last_donation_date is not None or d.last_platelets_date is not None)
    ]
    for cd in cooldown_ended_donors:
        cd_name = cd.user.get_full_name() or cd.user.username
        cd.wa_cooldown_done_url = build_whatsapp_url(cd.phone, get_cooldown_completed_message(cd_name, cd.blood_group))

    # Detailed donors dictionary for Instant Dossier Drawer
    donors_list_data = {}
    for d in donors_qs:
        name = d.user.get_full_name() or d.user.username
        donations_list = [
            {
                'date': don.donation_date.strftime('%Y/%m/%d'),
                'type': don.get_donation_type_display(),
                'type_code': don.donation_type,
                'by': don.confirmed_by.get_full_name() or don.confirmed_by.username,
            }
            for don in d.donations.all()[:8]
        ]
        donors_list_data[str(d.id)] = {
            'id': d.id,
            'name': name,
            'phone': d.phone,
            'email': d.user.email or '—',
            'blood_group': d.blood_group,
            'faculty': d.faculty.name if d.faculty else '—',
            'campus': d.campus.name if d.campus else '—',
            'campus_id': d.campus_id,
            'reg_number': d.registration_number,
            'is_available': d.is_available,
            'is_available_platelets': d.is_available_platelets,
            'days_until': d.days_until_eligible,
            'days_until_platelets': d.days_until_platelets_eligible,
            'last_donation': d.last_donation_date.strftime('%Y/%m/%d') if d.last_donation_date else None,
            'last_platelets': d.last_platelets_date.strftime('%Y/%m/%d') if d.last_platelets_date else None,
            'next_eligibility': d.next_eligibility_date.strftime('%Y/%m/%d') if d.next_eligibility_date else None,
            'next_platelets_eligibility': d.next_platelets_eligibility_date.strftime('%Y/%m/%d') if d.next_platelets_eligibility_date else None,
            'donations_count': d.donations.count(),
            'blood_donations_count': d.donations.filter(donation_type='BLOOD').count(),
            'platelets_donations_count': d.donations.filter(donation_type='PLATELETS').count(),
            'milestone': d.milestone,
            'donations': donations_list,
            'wa_urgent_url': d.wa_urgent_url,
            'wa_platelets_url': d.wa_platelets_url,
            'wa_cooldown_done_url': d.wa_cooldown_done_url,
        }

    import json
    return render(request, 'adminpanel/dashboard.html', {
        'total': profiles.count(),
        'approved_count': approved.count(),
        'available_count': available,
        'available_platelets_count': available_platelets_count,
        'pending': pending,
        'pending_count': pending.count(),
        'donors': donors_qs,
        'cooldown_ended_donors': cooldown_ended_donors,
        'selected_group': bg,
        'selected_status': status_filter,
        'selected_track': track,
        'selected_campus': campus_filter,
        'campuses': Campus.objects.all(),
        'search_q': q,
        'blood_groups': [b[0] for b in DonorProfile._meta.get_field('blood_group').choices],
        'blood_groups_with_counts': blood_groups_with_counts,
        'critical_stock_count': critical_stock_count,
        'moderate_stock_count': moderate_stock_count,
        'safe_stock_count': safe_stock_count,
        'red_count': red_count,
        'total_donations': Donation.objects.count(),
        'blood_donations_total': blood_donations_total,
        'platelets_donations_total': platelets_donations_total,
        'available_donors_json': json.dumps(available_donors_data),
        'donors_dossier_json': json.dumps(donors_list_data),
        'chart_blood_groups_json': json.dumps(_get_blood_group_stats()),
        'chart_monthly_donations_json': json.dumps(_get_monthly_donations()),
        'chart_blood_groups': _get_blood_group_stats(),
        'chart_monthly_donations': _get_monthly_donations(),
    })

@user_passes_test(staff_required)
def bulk_approve_donors(request):
    """Approve multiple pending donor requests in one click."""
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
                    body='تم اعتماد حسابك في منصة UNI BLOOD.'
                )
                count += 1
            messages.success(request, f'تم قبول واعتماد {count} متبرع دفعة واحدة بنجاح.')
        else:
            messages.warning(request, 'يرجى تحديد طلب واحد على الأقل للاعتماد.')
    return redirect('admin_dashboard')

@user_passes_test(staff_required)
def admin_stats_api(request):
    """JSON API endpoint for chart data (blood group distribution & monthly donations)."""
    groups = _get_blood_group_stats()
    monthly = _get_monthly_donations()
    return JsonResponse({
        'blood_groups': groups,
        'monthly_donations': monthly,
    })

@user_passes_test(staff_required)
def approve_donor(request, profile_id):
    if request.method == 'POST':
        p = get_object_or_404(DonorProfile, pk=profile_id)
        p.verification_status = 'APPROVED'
        p.approved_at = timezone.now()
        p.save(update_fields=['verification_status', 'approved_at'])
        Notice.objects.create(
            user=p.user,
            title='تم قبول طلبك',
            body='تم اعتماد حسابك في منصة UNI BLOOD.'
        )
        messages.success(request, f'تم قبول المتبرع {p.user.get_full_name() or p.user.username} بنجاح.')
    return redirect('admin_dashboard')

@user_passes_test(staff_required)
def reject_donor(request, profile_id):
    if request.method == 'POST':
        p = get_object_or_404(DonorProfile, pk=profile_id)
        p.verification_status = 'REJECTED'
        p.save(update_fields=['verification_status'])
        messages.success(request, f'تم رفض طلب {p.user.get_full_name() or p.user.username}.')
    return redirect('admin_dashboard')

@user_passes_test(staff_required)
def confirm_donation(request, profile_id):
    if request.method == 'POST':
        p = get_object_or_404(DonorProfile, pk=profile_id, verification_status='APPROVED')
        donation_type = request.POST.get('donation_type', 'BLOOD')
        from django.db import transaction
        with transaction.atomic():
            Donation.objects.create(
                donor=p,
                donation_date=timezone.localdate(),
                donation_type=donation_type,
                confirmed_by=request.user
            )
            p.refresh_from_db()

            if donation_type == 'PLATELETS':
                Notice.objects.create(
                    user=p.user,
                    title='تم تسجيل عملية التبرع بالصفائح الدموية',
                    body=f'شكراً لمساهمتك النبيلة بالتبرع بالصفائح الدموية اليوم {timezone.localdate()}. دخلت في فترة راحة {getattr(settings, "PLATELETS_ELIGIBILITY_INTERVAL_DAYS", 30)} يوماً، وموعد الأهلية القادم: {p.next_platelets_eligibility_date}.'
                )
                messages.success(request, f'تم تسجيل تبرع {p.user.get_full_name() or p.user.username} بالصفائح الدموية بنجاح. فترة راحة {getattr(settings, "PLATELETS_ELIGIBILITY_INTERVAL_DAYS", 30)} يوماً (حتى {p.next_platelets_eligibility_date}).')
            else:
                Notice.objects.create(
                    user=p.user,
                    title='تم تسجيل عملية التبرع بالدم',
                    body=f'شكراً لمساهمتك النبيلة اليوم {timezone.localdate()}. دخلت في فترة راحة بيولوجية لمدة 3 أشهر، وموعد الأهلية القادم: {p.next_eligibility_date}.'
                )
                messages.success(request, f'تم تسجيل تبرع {p.user.get_full_name() or p.user.username} بالدم بنجاح، ودخوله فترة راحة طبية لمدة 3 أشهر حتى {p.next_eligibility_date}.')
    return redirect('admin_dashboard')

@user_passes_test(staff_required)
def reset_eligibility(request, profile_id):
    if request.method == 'POST':
        p = get_object_or_404(DonorProfile, pk=profile_id, verification_status='APPROVED')
        reset_type = request.POST.get('reset_type', 'all')
        if reset_type == 'platelets':
            p.next_platelets_eligibility_date = None
            p.save(update_fields=['next_platelets_eligibility_date'])
            messages.success(request, f'تمت إعادة تعيين أهلية الصفائح الدموية لـ {p.user.get_full_name() or p.user.username} بنجاح.')
        else:
            p.next_eligibility_date = None
            p.next_platelets_eligibility_date = None
            p.save(update_fields=['next_eligibility_date', 'next_platelets_eligibility_date'])
            messages.success(request, f'تمت إعادة تفعيل أهلية {p.user.get_full_name() or p.user.username} للتبرع فوراً بنجاح.')
    return redirect('admin_dashboard')

@login_required
def profile(request):
    """Seamless account settings handler that integrates directly with dashboard and admin panel."""
    profile_obj = getattr(request.user, 'donor_profile', None)

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'update_profile' and profile_obj:
            profile_form = ProfileUpdateForm(request.POST, user=request.user, profile=profile_obj)
            if profile_form.is_valid():
                profile_form.save()
                messages.success(request, 'تم تحديث بيانات الاتصال بنجاح.')
                return redirect('admin_dashboard' if request.user.is_staff else 'dashboard')
            else:
                error_msgs = []
                for field, errs in profile_form.errors.items():
                    for err in errs:
                        error_msgs.append(err)
                detailed_error = " ".join(error_msgs) if error_msgs else 'يرجى مراجعة الحقول.'
                messages.error(request, f'تعذر تحديث البيانات: {detailed_error}')
                if request.user.is_staff:
                    return redirect('/admin-panel/?open_settings=1')
                return redirect('/dashboard/?open_settings=1&tab=contact')
        elif action == 'change_password':
            password_form = PasswordChangeForm(user=request.user, data=request.POST)
            if password_form.is_valid():
                user = password_form.save()
                update_session_auth_hash(request, user)
                messages.success(request, 'تم تغيير كلمة المرور بنجاح.')
                if request.user.is_staff:
                    return redirect('admin_dashboard')
                return redirect('dashboard')
            else:
                error_msgs = []
                for field, errs in password_form.errors.items():
                    for err in errs:
                        error_msgs.append(err)
                detailed_error = " ".join(error_msgs) if error_msgs else 'يرجى التأكد من صحة كلمة المرور الحالية وتطابق الحقلين.'
                messages.error(request, f'تعذر تغيير كلمة المرور: {detailed_error}')
                if request.user.is_staff:
                    return redirect('/admin-panel/?open_settings=1')
                return redirect('/dashboard/?open_settings=1&tab=security')
        return redirect('admin_dashboard' if request.user.is_staff else 'dashboard')

    if request.user.is_staff:
        return redirect('admin_dashboard')
    if not profile_obj:
        return redirect('login')
    return redirect('/dashboard/?open_settings=1')

def custom_password_reset(request):
    """
    Password reset handler: sends encrypted reset token email cleanly.
    Direct instant reset link preview is restricted strictly to local DEBUG mode for non-staff users.
    """
    error = None
    if request.method == 'POST':
        query = request.POST.get('email', '').strip()
        user = User.objects.filter(Q(email__iexact=query) | Q(username__iexact=query)).first()
        if user:
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)
            reset_path = reverse('password_reset_confirm', kwargs={'uidb64': uid, 'token': token})
            reset_url = request.build_absolute_uri(reset_path)

            try:
                subject = "استعادة كلمة المرور | منصة UNI BLOOD"
                message = f"مرحباً {user.get_full_name() or user.username}،\n\nلاستعادة كلمة المرور الخاصة بحسابك، يرجى النقر على الرابط التالي:\n{reset_url}\n\nفريق UNI BLOOD"
                send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=True)
            except Exception:
                pass

            if settings.DEBUG and not user.is_staff:
                phone = user.donor_profile.phone if hasattr(user, 'donor_profile') else ''
                wa_text = f"السلام عليكم، رابط استعادة كلمة المرور لحسابك في منصة UNI BLOOD هو:\n{reset_url}"
                wa_url = build_whatsapp_url(phone, wa_text) if phone else ''
                request.session['reset_success_data'] = {
                    'reset_url': reset_url,
                    'wa_url': wa_url,
                }
            else:
                request.session['reset_success_data'] = {'sent': True}
            return redirect('password_reset_done')
        elif not settings.DEBUG:
            # Avoid user enumeration in production
            request.session['reset_success_data'] = {'sent': True}
            return redirect('password_reset_done')
        else:
            error = 'لم يتم العثور على حساب مسجل بهذا البريد أو اسم المستخدم. يرجى التأكد وإعادة المحاولة.'

    return render(request, 'registration/password_reset_form.html', {'custom_error': error})

def custom_password_reset_done(request):
    reset_data = request.session.get('reset_success_data', {})
    return render(request, 'registration/password_reset_done.html', {
        'reset_data': reset_data
    })

@login_required
def mark_notices_read(request):
    if request.method == 'POST':
        request.user.notices.filter(is_read=False).update(is_read=True)
        return JsonResponse({'status': 'ok'})
    return JsonResponse({'status': 'error'}, status=400)

def manifest_view(request):
    manifest_data = {
        "name": "UNI BLOOD — بنك الدم الجامعي ورقلة",
        "short_name": "UNI BLOOD",
        "description": "المنظومة الرقمية الذكية للتبرع بالدم بجامعة قاصدي مرباح - ورقلة",
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "background_color": "#0d0c14",
        "theme_color": "#b91c32",
        "orientation": "portrait-primary",
        "dir": "rtl",
        "lang": "ar",
        "categories": ["medical", "health", "education"],
        "icons": [
            {
                "src": "/static/img/icon-192.png",
                "sizes": "192x192",
                "type": "image/png",
                "purpose": "any"
            },
            {
                "src": "/static/img/icon-512.png",
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "any"
            },
            {
                "src": "/static/img/icon-maskable.png",
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "maskable"
            },
            {
                "src": "/static/img/apple-touch-icon.png",
                "sizes": "180x180",
                "type": "image/png"
            }
        ],
        "shortcuts": [
            {
                "name": "لوحة المتبرع",
                "short_name": "لوحتي",
                "description": "الوصول السريع إلى حالة الأهلية للتبرع والبطاقة الرقمية",
                "url": "/dashboard/",
                "icons": [{"src": "/static/img/icon-192.png", "sizes": "192x192"}]
            },
            {
                "name": "تسجيل متبرع جديد",
                "short_name": "تسجيل",
                "description": "الانضمام إلى قائمة المتبرعين المعتمدين بالجامعة",
                "url": "/register/",
                "icons": [{"src": "/static/img/icon-192.png", "sizes": "192x192"}]
            },
            {
                "name": "مركز الإدارة الموحد",
                "short_name": "الإدارة",
                "description": "إدارة المتابعة الطبية وحملات التبرع بالجامعة",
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
    registration_number = registration_number.strip()
    donor = DonorProfile.objects.select_related('user', 'university', 'campus', 'faculty')\
        .prefetch_related('donations')\
        .filter(registration_number=registration_number).first()
    return render(request, 'donors/verify_pass.html', {
        'donor': donor,
        'reg_number': registration_number,
        'now': timezone.now(),
    })

