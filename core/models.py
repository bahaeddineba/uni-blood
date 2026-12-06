from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from django.conf import settings
from dateutil.relativedelta import relativedelta
from datetime import timedelta
from .eligibility import blood_to_platelets_interval_days, platelet_interval_days, whole_blood_interval_months

BLOOD_GROUPS=[('A+','A+'),('A-','A-'),('B+','B+'),('B-','B-'),('AB+','AB+'),('AB-','AB-'),('O+','O+'),('O-','O-')]

DONATION_TYPES = [
    ('BLOOD', 'تبرع بالدم'),
    ('PLATELETS', 'تبرع بالصفائح الدموية'),
]

class University(models.Model):
    name=models.CharField(max_length=180, unique=True)
    is_active=models.BooleanField(default=True, db_index=True)
    def __str__(self): return self.name
class Campus(models.Model):
    university=models.ForeignKey(University,on_delete=models.CASCADE,related_name='campuses')
    name=models.CharField(max_length=180)
    is_active=models.BooleanField(default=True, db_index=True)
    class Meta: unique_together=('university','name')
    def __str__(self): return f'{self.name} — {self.university.name}'
class Faculty(models.Model):
    campus=models.ForeignKey(Campus,on_delete=models.CASCADE,related_name='faculties')
    name=models.CharField(max_length=180)
    is_active=models.BooleanField(default=True, db_index=True)
    class Meta: unique_together=('campus','name')
    def __str__(self): return self.name

class DonorProfile(models.Model):
    STATUS_PENDING='PENDING'; STATUS_APPROVED='APPROVED'; STATUS_REJECTED='REJECTED'; STATUS_SUSPENDED='SUSPENDED'
    VERIFICATION=[(STATUS_PENDING,'قيد المراجعة'),(STATUS_APPROVED,'مقبول'),(STATUS_REJECTED,'مرفوض'),(STATUS_SUSPENDED,'موقوف')]
    user=models.OneToOneField(User,on_delete=models.CASCADE,related_name='donor_profile')
    phone=models.CharField(max_length=30)
    university=models.ForeignKey(University,on_delete=models.PROTECT)
    campus=models.ForeignKey(Campus,on_delete=models.PROTECT)
    faculty=models.ForeignKey(Faculty,on_delete=models.PROTECT)
    registration_number=models.CharField(max_length=80,unique=True)
    blood_group=models.CharField(max_length=3,choices=BLOOD_GROUPS)
    verification_status=models.CharField(max_length=12,choices=VERIFICATION,default=STATUS_PENDING)
    created_at=models.DateTimeField(auto_now_add=True)
    approved_at=models.DateTimeField(null=True,blank=True)

    # Blood donation tracking
    last_donation_date=models.DateField(null=True,blank=True)
    next_eligibility_date=models.DateField(null=True,blank=True)

    # Platelet donation tracking
    last_platelets_date=models.DateField(null=True,blank=True)
    next_platelets_eligibility_date=models.DateField(null=True,blank=True)

    contact_consent=models.BooleanField(default=False)

    @property
    def is_approved(self):
        return self.verification_status == self.STATUS_APPROVED

    @property
    def is_available(self):
        """Available for whole blood donation."""
        return self.verification_status==self.STATUS_APPROVED and (not self.next_eligibility_date or timezone.localdate()>=self.next_eligibility_date)

    @property
    def is_available_platelets(self):
        """Available for platelet donation (shorter cooldown, independent of blood)."""
        if self.verification_status != self.STATUS_APPROVED:
            return False
        if self.next_platelets_eligibility_date and timezone.localdate() < self.next_platelets_eligibility_date:
            return False
        return True

    @property
    def days_until_eligible(self):
        if not self.next_eligibility_date:
            return 0
        diff = (self.next_eligibility_date - timezone.localdate()).days
        return max(0, diff)

    @property
    def days_until_platelets_eligible(self):
        if not self.next_platelets_eligibility_date:
            return 0
        diff = (self.next_platelets_eligibility_date - timezone.localdate()).days
        return max(0, diff)

    @property
    def status_color(self):
        if self.verification_status != self.STATUS_APPROVED:
            return 'amber'
        return 'green' if self.is_available else 'red'

    @property
    def platelets_status_color(self):
        if self.verification_status != self.STATUS_APPROVED:
            return 'amber'
        return 'green' if self.is_available_platelets else 'red'

    def get_verification_status_label(self, lang='ar'):
        from .i18n import VERIFICATION_LABELS
        labels = VERIFICATION_LABELS.get(self.verification_status, {})
        return labels.get(lang, self.get_verification_status_display())

    def get_availability_label(self, lang='ar'):
        if lang == 'en':
            if self.verification_status != self.STATUS_APPROVED:
                return 'Pending Review' if self.verification_status == self.STATUS_PENDING else 'Inactive'
            if self.is_available:
                return 'Eligible to Donate Blood'
            return f'Resting ({self.days_until_eligible} days left)'
        if self.verification_status != self.STATUS_APPROVED:
            return 'قيد مراجعة الإدارة' if self.verification_status == self.STATUS_PENDING else 'غير نشط'
        if self.is_available:
            return 'متاح للتبرع بالدم الآن'
        return f'غير متاح للدم (فترة راحة {self.days_until_eligible} يوم)'

    def get_platelets_availability_label(self, lang='ar'):
        if lang == 'en':
            if self.verification_status != self.STATUS_APPROVED:
                return 'Pending Review' if self.verification_status == self.STATUS_PENDING else 'Inactive'
            if self.is_available_platelets:
                return 'Eligible for Platelets'
            return f'Resting ({self.days_until_platelets_eligible} days left)'
        if self.verification_status != self.STATUS_APPROVED:
            return 'قيد مراجعة الإدارة' if self.verification_status == self.STATUS_PENDING else 'غير نشط'
        if self.is_available_platelets:
            return 'متاح للتبرع بالصفائح الدموية الآن'
        return f'غير متاح للصفائح (فترة راحة {self.days_until_platelets_eligible} يوم)'

    @property
    def availability_label(self):
        return self.get_availability_label('ar')

    @property
    def platelets_availability_label(self):
        return self.get_platelets_availability_label('ar')

    def get_platelets_role_badge(self, lang='ar'):
        if lang == 'en':
            if self.blood_group in ['AB+', 'AB-']:
                return 'Universal Platelet & Plasma Donor'
            elif self.blood_group in ['A+', 'A-']:
                return 'Platelet Donor for A & AB'
            elif self.blood_group in ['B+', 'B-']:
                return 'Platelet Donor for B & AB'
            elif self.blood_group in ['O+', 'O-']:
                return 'Primary Whole Blood & O Platelet Donor'
            return 'Approved Platelet Donor'
        if self.blood_group in ['AB+', 'AB-']:
            return 'معطي عام للصفائح والبلازما'
        elif self.blood_group in ['A+', 'A-']:
            return 'متبرع صفائح لزمر A و AB'
        elif self.blood_group in ['B+', 'B-']:
            return 'متبرع صفائح لزمر B و AB'
        elif self.blood_group in ['O+', 'O-']:
            return 'معطي رئيسي للدم وصفائح O'
        return 'متبرع معتمد بالصفائح'

    def get_whole_blood_role_badge(self, lang='ar'):
        if lang == 'en':
            if self.blood_group == 'O-':
                return 'Universal Red Blood Cell Donor'
            elif self.blood_group == 'O+':
                return 'Broad Positive Blood Donor'
            elif self.blood_group == 'AB+':
                return 'Universal Blood Recipient'
            elif self.blood_group == 'AB-':
                return 'Rare Rh-Negative Group'
            return 'Compatible Whole Blood Donor'
        if self.blood_group == 'O-':
            return 'المعطي العام الشامل لكريات الدم'
        elif self.blood_group == 'O+':
            return 'المعطي الإيجابي الأوسع للدم'
        elif self.blood_group == 'AB+':
            return 'المستقبل العام الشامل للدم'
        elif self.blood_group == 'AB-':
            return 'فصيلة نادرة ومستقبل سالب'
        return 'متبرع بالدم لزمر متوافقة'

    @property
    def platelets_role_badge(self):
        """Clinical role designation for Platelet Apheresis."""
        return self.get_platelets_role_badge('ar')

    @property
    def whole_blood_role_badge(self):
        """Clinical role designation for Whole Blood (RBC)."""
        return self.get_whole_blood_role_badge('ar')

    def get_milestone(self, lang='ar'):
        """Gamification & Honor milestone based on confirmed donations."""
        from .i18n import MILESTONE_TRANSLATIONS
        count = getattr(self, '_donation_count', None)
        if count is None:
            count = self.donations.count()
        if count >= 10:
            code, color, bg, border, icon, next_needed, pct = (
                'ambassador', '#38bdf8', 'rgba(56, 189, 248, 0.12)', 'rgba(56, 189, 248, 0.3)', 'fa-solid fa-gem', 0, 100
            )
        elif count >= 5:
            code, color, bg, border, icon, next_needed, pct = (
                'gold', '#f59e0b', 'rgba(245, 158, 11, 0.12)', 'rgba(245, 158, 11, 0.3)', 'fa-solid fa-award', 10 - count, min(100, int((count / 10) * 100))
            )
        elif count >= 3:
            code, color, bg, border, icon, next_needed, pct = (
                'silver', '#94a3b8', 'rgba(148, 163, 184, 0.12)', 'rgba(148, 163, 184, 0.3)', 'fa-solid fa-medal', 5 - count, min(100, int((count / 5) * 100))
            )
        elif count >= 1:
            code, color, bg, border, icon, next_needed, pct = (
                'bronze', '#d97706', 'rgba(217, 119, 6, 0.12)', 'rgba(217, 119, 6, 0.3)', 'fa-solid fa-shield-heart', 3 - count, min(100, int((count / 3) * 100))
            )
        else:
            code, color, bg, border, icon, next_needed, pct = (
                'starter', '#10b981', 'rgba(16, 185, 129, 0.12)', 'rgba(16, 185, 129, 0.3)', 'fa-solid fa-heart-pulse', 1, 0
            )
        tr = MILESTONE_TRANSLATIONS[code]['en' if lang == 'en' else 'ar']
        return {
            'tier': code,
            'code': code,
            'count': count,
            'name': tr['name'],
            'title': tr['name'],
            'tier_title': tr['tier_title'],
            'icon': icon,
            'badge_icon': icon,
            'color': color,
            'bg': bg,
            'bg_color': bg,
            'border': border,
            'border_color': border,
            'next_needed': next_needed,
            'progress_pct': pct,
            'desc': tr['desc'],
        }

    @property
    def milestone(self):
        return self.get_milestone('ar')

    def build_qr_svg(self, verify_url=None):
        """Generate crisp inline QR SVG pointing to the verification URL."""
        if not self.is_approved:
            return ''
        try:
            import os
            import io
            import qrcode
            import qrcode.image.svg
            factory = qrcode.image.svg.SvgPathImage
            target_url = verify_url
            if not target_url:
                base_url = os.getenv('PUBLIC_BASE_URL', '').strip().rstrip('/')
                if not base_url:
                    render_host = os.getenv('RENDER_EXTERNAL_HOSTNAME', '').strip()
                    if render_host:
                        base_url = f'https://{render_host}'
                path = f'/verify/{self.registration_number}/'
                target_url = f'{base_url}{path}' if base_url else path
            img = qrcode.make(target_url, image_factory=factory, box_size=8, border=1)
            stream = io.BytesIO()
            img.save(stream)
            svg = stream.getvalue().decode('utf-8')
            if '<?xml' in svg:
                svg = svg.split('?>', 1)[1].strip()
            return svg
        except Exception:
            return None

    @property
    def qr_code_svg(self):
        return self.build_qr_svg()

    def __str__(self): return f'{self.user.get_full_name()} ({self.blood_group})'


class Donation(models.Model):
    donor=models.ForeignKey(DonorProfile,on_delete=models.PROTECT,related_name='donations')
    donation_date=models.DateField(default=timezone.localdate)
    donation_type=models.CharField(max_length=20,choices=DONATION_TYPES,default='BLOOD')
    notes=models.TextField(blank=True)
    confirmed_by=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name='confirmed_donations')
    confirmed_at=models.DateTimeField(auto_now_add=True)

    def __str__(self): return f'{self.donor} — {self.get_donation_type_display()} — {self.donation_date}'

    @property
    def type_label(self):
        return dict(DONATION_TYPES).get(self.donation_type, self.donation_type)

    @property
    def type_icon(self):
        return 'fa-solid fa-droplet' if self.donation_type == 'BLOOD' else 'fa-solid fa-vial'

    @property
    def type_color(self):
        return '#e11d48' if self.donation_type == 'BLOOD' else '#8b5cf6'

    def save(self,*args,**kwargs):
        from django.db import transaction
        is_new = self._state.adding
        with transaction.atomic():
            super().save(*args,**kwargs)
            if self.donation_type == 'PLATELETS':
                # This interval is configurable and does not replace clinical clearance.
                self.donor.last_platelets_date = self.donation_date
                days = platelet_interval_days()
                self.donor.next_platelets_eligibility_date = self.donation_date + timedelta(days=days)
                self.donor.save(update_fields=['last_platelets_date', 'next_platelets_eligibility_date'])
            else:
                self.donor.last_donation_date = self.donation_date
                months = whole_blood_interval_months()
                self.donor.next_eligibility_date = self.donation_date + relativedelta(months=months)
                # Cross-track eligibility has its own institution-configured interval.
                platelets_days = blood_to_platelets_interval_days()
                self.donor.next_platelets_eligibility_date = self.donation_date + timedelta(days=platelets_days)
                self.donor.save(update_fields=['last_donation_date', 'next_eligibility_date', 'next_platelets_eligibility_date'])

            # Award milestones once, when a new donation is recorded.
            if is_new:
                count = self.donor.donations.count()
                if count == 1:
                    Notice.objects.create(
                        user=self.donor.user,
                        title='تم بلوغ وسام المتبرع البرونزي',
                        body='تقديراً لتسجيل أول عملية تبرع مؤكدة بنجاح في رصيدك الإنساني.'
                    )
                elif count == 3:
                    Notice.objects.create(
                        user=self.donor.user,
                        title='ترقية مستحقة: وسام المتبرع الفضي',
                        body='إنجاز رائع! أكملت 3 تبرعات مؤكدة وساهمت في إنقاذ الأرواح بالجامعة.'
                    )
                elif count == 5:
                    Notice.objects.create(
                        user=self.donor.user,
                        title='إنجاز نبيل: وسام المتبرع الذهبي',
                        body='عطاء استثنائي! أكملت 5 تبرعات مؤكدة، شكرًا لنبلك ووفائك المستمر.'
                    )
                elif count == 10:
                    Notice.objects.create(
                        user=self.donor.user,
                        title='فخر الجامعة: وسام سفير الحياة الجامعي',
                        body='أعلى وسام إنساني في المنظومة (10 تبرعات مؤكدة)! مؤهل لشهادة التكريم السنوية من رئيس الجامعة.'
                    )


class Notice(models.Model):
    user=models.ForeignKey(User,on_delete=models.CASCADE,related_name='notices')
    title=models.CharField(max_length=160)
    body=models.TextField()
    created_at=models.DateTimeField(auto_now_add=True)
    is_read=models.BooleanField(default=False)
    class Meta: ordering=['-created_at']
