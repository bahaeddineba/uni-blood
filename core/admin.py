from django.contrib import admin
from django.utils.html import format_html
from django.utils import timezone
from django.db.models import Count
from .models import University, Campus, Faculty, DonorProfile, Donation, Notice

# Admin Site Branding
admin.site.site_header = "منصة قطرة — مركز التحكم والإدارة"
admin.site.site_title = "إدارة قطرة"
admin.site.index_title = "لوحة التحكم بالنظام والبيانات"


class CampusInline(admin.TabularInline):
    model = Campus
    extra = 1


@admin.register(University)
class UniversityAdmin(admin.ModelAdmin):
    list_display = ('name', 'is_active', 'campuses_count')
    list_filter = ('is_active',)
    search_fields = ('name',)
    inlines = [CampusInline]

    def campuses_count(self, obj):
        return obj.campuses.count()
    campuses_count.short_description = "عدد الأقطاب"


class FacultyInline(admin.TabularInline):
    model = Faculty
    extra = 1


@admin.register(Campus)
class CampusAdmin(admin.ModelAdmin):
    list_display = ('name', 'university', 'is_active', 'faculties_count')
    list_filter = ('is_active', 'university')
    search_fields = ('name', 'university__name')
    inlines = [FacultyInline]

    def faculties_count(self, obj):
        return obj.faculties.count()
    faculties_count.short_description = "عدد الكليات"


@admin.register(Faculty)
class FacultyAdmin(admin.ModelAdmin):
    list_display = ('name', 'campus', 'is_active', 'university_name')
    list_filter = ('is_active', 'campus__university', 'campus')
    search_fields = ('name', 'campus__name')

    def university_name(self, obj):
        return obj.campus.university.name
    university_name.short_description = "الجامعة"


class DonationInline(admin.TabularInline):
    model = Donation
    extra = 0
    readonly_fields = ('confirmed_at',)
    fields = ('donation_date', 'donation_type', 'notes', 'confirmed_by', 'confirmed_at')


@admin.register(DonorProfile)
class DonorAdmin(admin.ModelAdmin):
    list_display = (
        'donor_name',
        'blood_badge',
        'phone',
        'faculty',
        'status_badge',
        'availability_display',
        'next_eligibility_date',
        'donations_count'
    )
    list_filter = ('blood_group', 'verification_status', 'faculty__campus__university', 'faculty')
    search_fields = (
        'user__first_name',
        'user__last_name',
        'user__username',
        'user__email',
        'registration_number',
        'phone'
    )
    readonly_fields = ('created_at', 'approved_at', 'last_donation_date', 'next_eligibility_date')
    inlines = [DonationInline]
    actions = ['approve_selected', 'suspend_selected']

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_donation_count=Count('donations', distinct=True))

    def donor_name(self, obj):
        name = obj.user.get_full_name() or obj.user.username
        return f"{name} ({obj.registration_number})"
    donor_name.short_description = "المتبرع"

    def blood_badge(self, obj):
        is_rare = '-' in obj.blood_group
        bg = '#fff0f2' if not is_rare else '#ffe4e8'
        color = '#a71930' if not is_rare else '#851326'
        border = '#a71930' if is_rare else '#f5b5bf'
        return format_html(
            '<span style="background:{};color:{};border:1px solid {};padding:3px 10px;'
            'border-radius:8px;font-weight:800;font-family:sans-serif;font-size:12px">{}</span>',
            bg, color, border, obj.blood_group
        )
    blood_badge.short_description = "زمرة الدم"

    def status_badge(self, obj):
        styles = {
            DonorProfile.STATUS_APPROVED: ('#e9f7f0', '#16845a', 'مقبول'),
            DonorProfile.STATUS_PENDING: ('#fff5e5', '#b45309', 'قيد المراجعة'),
            DonorProfile.STATUS_REJECTED: ('#fff0f1', '#c02d43', 'مرفوض'),
            DonorProfile.STATUS_SUSPENDED: ('#f3f4f6', '#4b5563', 'موقوف'),
        }
        bg, color, text = styles.get(obj.verification_status, ('#f3f4f6', '#4b5563', obj.verification_status))
        return format_html(
            '<span style="background:{};color:{};padding:4px 10px;border-radius:12px;font-size:11px;font-weight:600">{}</span>',
            bg, color, text
        )
    status_badge.short_description = "حالة التحقق"

    def availability_display(self, obj):
        if obj.is_available:
            return format_html(
                '<span style="color:#16845a;font-weight:600"><span style="display:inline-block;width:8px;height:8px;'
                'border-radius:50%;background:#16845a;margin-left:5px"></span>متاح</span>'
            )
        return format_html('<span style="color:#9ca3af;font-size:11px">{}</span>', obj.availability_label)
    availability_display.short_description = "الأهلية"

    def donations_count(self, obj):
        count = obj._donation_count
        return format_html('<b>{}</b>', count)
    donations_count.short_description = "عدد التبرعات"

    @admin.action(description="اعتماد المتبرعين المحددين")
    def approve_selected(self, request, queryset):
        count = queryset.update(verification_status=DonorProfile.STATUS_APPROVED, approved_at=timezone.now())
        self.message_user(request, f"تم اعتماد {count} متبرع بنجاح.")

    @admin.action(description="إيقاف الحسابات المحددة")
    def suspend_selected(self, request, queryset):
        count = queryset.update(verification_status=DonorProfile.STATUS_SUSPENDED)
        self.message_user(request, f"تم إيقاف {count} حساب.")


@admin.register(Donation)
class DonationAdmin(admin.ModelAdmin):
    list_display = ('donor', 'donor_blood', 'donation_date', 'donation_type', 'confirmed_by', 'confirmed_at')
    list_filter = ('donation_date', 'donation_type', 'donor__blood_group')
    search_fields = (
        'donor__user__first_name',
        'donor__user__last_name',
        'donor__registration_number',
        'confirmed_by__username'
    )
    date_hierarchy = 'donation_date'
    readonly_fields = ('confirmed_at',)

    def donor_blood(self, obj):
        return obj.donor.blood_group
    donor_blood.short_description = "زمرة الدم"


@admin.register(Notice)
class NoticeAdmin(admin.ModelAdmin):
    list_display = ('title', 'user', 'created_at', 'is_read')
    list_filter = ('is_read', 'created_at')
    search_fields = ('title', 'body', 'user__username', 'user__first_name')
