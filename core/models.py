from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from django.conf import settings
from dateutil.relativedelta import relativedelta
from datetime import timedelta

BLOOD_GROUPS=[('A+','A+'),('A-','A-'),('B+','B+'),('B-','B-'),('AB+','AB+'),('AB-','AB-'),('O+','O+'),('O-','O-')]

DONATION_TYPES = [
    ('BLOOD', 'تبرع بالدم'),
    ('PLATELETS', 'تبرع بالصفائح الدموية'),
]

class University(models.Model):
    name=models.CharField(max_length=180, unique=True)
    def __str__(self): return self.name
class Campus(models.Model):
    university=models.ForeignKey(University,on_delete=models.CASCADE,related_name='campuses')
    name=models.CharField(max_length=180)
    class Meta: unique_together=('university','name')
    def __str__(self): return f'{self.name} — {self.university.name}'
class Faculty(models.Model):
    campus=models.ForeignKey(Campus,on_delete=models.CASCADE,related_name='faculties')
    name=models.CharField(max_length=180)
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

    @property
    def availability_label(self):
        if self.verification_status != self.STATUS_APPROVED:
            return 'قيد مراجعة الإدارة' if self.verification_status == self.STATUS_PENDING else 'غير نشط'
        if self.is_available:
            return 'متاح للتبرع بالدم الآن'
        return f'غير متاح للدم (فترة راحة {self.days_until_eligible} يوم)'

    @property
    def platelets_availability_label(self):
        if self.verification_status != self.STATUS_APPROVED:
            return 'قيد مراجعة الإدارة' if self.verification_status == self.STATUS_PENDING else 'غير نشط'
        if self.is_available_platelets:
            return 'متاح للتبرع بالصفائح الدموية الآن'
        return f'غير متاح للصفائح (فترة راحة {self.days_until_platelets_eligible} يوم)'

    @property
    def platelets_role_badge(self):
        """Clinical role designation for Platelet Apheresis."""
        if self.blood_group in ['AB+', 'AB-']:
            return 'معطي عام للصفائح والبلازما'
        elif self.blood_group in ['A+', 'A-']:
            return 'متبرع صفائح لزمر A و AB'
        elif self.blood_group in ['B+', 'B-']:
            return 'متبرع صفائح لزمر B و AB'
        elif self.blood_group in ['O+', 'O-']:
            return 'معطي رئيسي للدم وصفائح O'
        return 'متبرع معتمد بالصفائح'

    @property
    def whole_blood_role_badge(self):
        """Clinical role designation for Whole Blood (RBC)."""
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
    def milestone(self):
        """Gamification & Honor milestone based on confirmed donations."""
        count = self.donations.count()
        if count >= 10:
            return {
                'tier': 'ambassador',
                'code': 'ambassador',
                'count': count,
                'name': 'سفير الحياة الجامعي',
                'title': 'سفير الحياة الجامعي',
                'tier_title': 'أرفع وسام إنساني جامعي — مؤهل لشهادة التكريم السنوية من عميد الجامعة',
                'icon': 'fa-solid fa-gem',
                'badge_icon': 'fa-solid fa-gem',
                'color': '#38bdf8',
                'bg': 'rgba(56, 189, 248, 0.12)',
                'bg_color': 'rgba(56, 189, 248, 0.12)',
                'border': 'rgba(56, 189, 248, 0.3)',
                'border_color': 'rgba(56, 189, 248, 0.3)',
                'next_needed': 0,
                'progress_pct': 100,
                'desc': 'أرفع وسام إنساني جامعي — مؤهل لشهادة التكريم السنوية',
            }
        elif count >= 5:
            return {
                'tier': 'gold',
                'code': 'gold',
                'count': count,
                'name': 'المتبرع الذهبي',
                'title': 'المتبرع الذهبي',
                'tier_title': 'عطاء استثنائي ومستمر عند 5 تبرعات مؤكدة',
                'icon': 'fa-solid fa-award',
                'badge_icon': 'fa-solid fa-award',
                'color': '#f59e0b',
                'bg': 'rgba(245, 158, 11, 0.12)',
                'bg_color': 'rgba(245, 158, 11, 0.12)',
                'border': 'rgba(245, 158, 11, 0.3)',
                'border_color': 'rgba(245, 158, 11, 0.3)',
                'next_needed': 10 - count,
                'progress_pct': min(100, int((count / 10) * 100)),
                'desc': 'عطاء استثنائي ومستمر — 5 تبرعات مؤكدة',
            }
        elif count >= 3:
            return {
                'tier': 'silver',
                'code': 'silver',
                'count': count,
                'name': 'المتبرع الفضي',
                'title': 'المتبرع الفضي',
                'tier_title': 'عضو وفيّ ومبادر في بنك الدم عند 3 تبرعات مؤكدة',
                'icon': 'fa-solid fa-medal',
                'badge_icon': 'fa-solid fa-medal',
                'color': '#94a3b8',
                'bg': 'rgba(148, 163, 184, 0.12)',
                'bg_color': 'rgba(148, 163, 184, 0.12)',
                'border': 'rgba(148, 163, 184, 0.3)',
                'border_color': 'rgba(148, 163, 184, 0.3)',
                'next_needed': 5 - count,
                'progress_pct': min(100, int((count / 5) * 100)),
                'desc': 'عضو وفيّ ومبادر في بنك الدم — 3 تبرعات مؤكدة',
            }
        elif count >= 1:
            return {
                'tier': 'bronze',
                'code': 'bronze',
                'count': count,
                'name': 'المتبرع البرونزي',
                'title': 'المتبرع البرونزي',
                'tier_title': 'انطلاقة مسيرة العطاء وإنقاذ الأرواح — أول تبرع مؤكد',
                'icon': 'fa-solid fa-shield-heart',
                'badge_icon': 'fa-solid fa-shield-heart',
                'color': '#d97706',
                'bg': 'rgba(217, 119, 6, 0.12)',
                'bg_color': 'rgba(217, 119, 6, 0.12)',
                'border': 'rgba(217, 119, 6, 0.3)',
                'border_color': 'rgba(217, 119, 6, 0.3)',
                'next_needed': 3 - count,
                'progress_pct': min(100, int((count / 3) * 100)),
                'desc': 'انطلاقة مسيرة الإحسان وإنقاذ الأرواح',
            }
        else:
            return {
                'tier': 'starter',
                'code': 'starter',
                'count': count,
                'name': 'متبرع مسجل',
                'title': 'متبرع مسجل',
                'tier_title': 'جاهز لأول عملية تبرع بالدم أو الصفائح',
                'icon': 'fa-solid fa-heart-pulse',
                'badge_icon': 'fa-solid fa-heart-pulse',
                'color': '#10b981',
                'bg': 'rgba(16, 185, 129, 0.12)',
                'bg_color': 'rgba(16, 185, 129, 0.12)',
                'border': 'rgba(16, 185, 129, 0.3)',
                'border_color': 'rgba(16, 185, 129, 0.3)',
                'next_needed': 1,
                'progress_pct': 0,
                'desc': 'جاهز لأول عملية تبرع بالدم أو الصفائح',
            }

    def build_qr_svg(self, verify_url=None):
        """Generate crisp inline QR SVG pointing to the verification URL."""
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
        with transaction.atomic():
            super().save(*args,**kwargs)
            if self.donation_type == 'PLATELETS':
                # Platelet donation: shorter cooldown (default 30 days)
                self.donor.last_platelets_date = self.donation_date
                days = getattr(settings, 'PLATELETS_ELIGIBILITY_INTERVAL_DAYS', 30)
                self.donor.next_platelets_eligibility_date = self.donation_date + timedelta(days=days)
                self.donor.save(update_fields=['last_platelets_date', 'next_platelets_eligibility_date'])
            else:
                # Blood donation: standard cooldown (default 3 months)
                self.donor.last_donation_date = self.donation_date
                months = getattr(settings, 'DONATION_ELIGIBILITY_INTERVAL_MONTHS', 3)
                self.donor.next_eligibility_date = self.donation_date + relativedelta(months=months)
                # Platelet donation is eligible after 30 days from whole blood
                platelets_days = getattr(settings, 'PLATELETS_ELIGIBILITY_INTERVAL_DAYS', 30)
                self.donor.next_platelets_eligibility_date = self.donation_date + timedelta(days=platelets_days)
                self.donor.save(update_fields=['last_donation_date', 'next_eligibility_date', 'next_platelets_eligibility_date'])

            # Automated milestone recognition notice
            try:
                count = self.donor.donations.count()
                if count == 1:
                    Notice.objects.create(
                        user=self.donor.user,
                        title='🎉 مبروك! نلت وسام المتبرع البرونزي 🥉',
                        body='تقديراً لتسجيل أول عملية تبرع مؤكدة بنجاح في رصيدك الإنساني.'
                    )
                elif count == 3:
                    Notice.objects.create(
                        user=self.donor.user,
                        title='🥈 ترقية مستحقة! نلت وسام المتبرع الفضي',
                        body='إنجاز رائع! أكملت 3 تبرعات مؤكدة وساهمت في إنقاذ الأرواح بالجامعة.'
                    )
                elif count == 5:
                    Notice.objects.create(
                        user=self.donor.user,
                        title='🥇 إنجاز نبيل! نلت وسام المتبرع الذهبي',
                        body='عطاء استثنائي! أكملت 5 تبرعات مؤكدة، شكرًا لنبلك ووفائك المستمر.'
                    )
                elif count == 10:
                    Notice.objects.create(
                        user=self.donor.user,
                        title='💎 فخر الجامعة! أصبحت رسمياً سفير الحياة الجامعي',
                        body='أعلى وسام إنساني في المنظومة (10 تبرعات مؤكدة)! مؤهل لشهادة التكريم السنوية من رئيس الجامعة.'
                    )
            except Exception:
                pass


class Notice(models.Model):
    user=models.ForeignKey(User,on_delete=models.CASCADE,related_name='notices')
    title=models.CharField(max_length=160)
    body=models.TextField()
    created_at=models.DateTimeField(auto_now_add=True)
    is_read=models.BooleanField(default=False)
    class Meta: ordering=['-created_at']
