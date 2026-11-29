from datetime import date
from dateutil.relativedelta import relativedelta
from django.test import TestCase, override_settings
from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.utils import timezone
from django.utils.http import urlsafe_base64_encode
from django.utils.encoding import force_bytes
from django.urls import reverse
from .models import University, Campus, Faculty, DonorProfile, Donation, Notice


class EligibilityTests(TestCase):
    def setUp(self):
        u = University.objects.create(name='Test University')
        c = Campus.objects.create(university=u, name='Main')
        f = Faculty.objects.create(campus=c, name='Science')
        user = User.objects.create_user(username='donor', password='StrongPass123!')
        self.profile = DonorProfile.objects.create(
            user=user, phone='0550000000', university=u, campus=c, faculty=f,
            registration_number='T-001', blood_group='O+', verification_status='APPROVED'
        )
        self.admin = User.objects.create_superuser(username='admin', email='admin@test.local', password='StrongPass123!')

    @override_settings(DONATION_ELIGIBILITY_INTERVAL_MONTHS=3)
    def test_confirmed_donation_sets_next_eligibility(self):
        today = timezone.localdate()
        Donation.objects.create(donor=self.profile, donation_date=today, confirmed_by=self.admin)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.next_eligibility_date, today + relativedelta(months=3))
        self.assertFalse(self.profile.is_available)

    def test_pending_donor_is_not_available(self):
        self.profile.verification_status = 'PENDING'
        self.profile.save()
        self.assertFalse(self.profile.is_available)


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }
)
class PlatformEndToEndTests(TestCase):
    def setUp(self):
        self.univ, _ = University.objects.get_or_create(name='جامعة قاصدي مرباح - ورقلة')
        self.campus, _ = Campus.objects.get_or_create(university=self.univ, name='القطب الجامعي 03')
        self.faculty, _ = Faculty.objects.get_or_create(campus=self.campus, name='كلية التكنولوجيات الحديثة للمعلومات والاتصال (NTIC)')
        self.other_campus, _ = Campus.objects.get_or_create(university=self.univ, name='القطب الجامعي 01')
        self.other_faculty, _ = Faculty.objects.get_or_create(campus=self.other_campus, name='كلية الرياضيات وعلوم المادة')

        self.donor_user = User.objects.create_user(
            username='baha', first_name='Baha', last_name='Ousama',
            email='baha@example.com', password='StrongPass123!'
        )
        self.donor_profile = DonorProfile.objects.create(
            user=self.donor_user, phone='0655555555',
            university=self.univ, campus=self.campus, faculty=self.faculty,
            registration_number='39311307', blood_group='B+', verification_status='APPROVED'
        )
        self.pending_user = User.objects.create_user(
            username='pending_user', first_name='Ali', last_name='Karim',
            email='ali@example.com', password='StrongPass123!'
        )
        self.pending_profile = DonorProfile.objects.create(
            user=self.pending_user, phone='0661112233',
            university=self.univ, campus=self.campus, faculty=self.faculty,
            registration_number='39311999', blood_group='O-', verification_status='PENDING'
        )
        self.admin_user = User.objects.create_superuser(
            username='staff_admin', email='staff@example.com', password='AdminPass123!'
        )

    def test_default_arabic_and_language_switch_to_english(self):
        res_ar = self.client.get(reverse('login'))
        self.assertEqual(res_ar.status_code, 200)
        self.assertContains(res_ar, '<html lang="ar" dir="rtl">')

        res_sw = self.client.post(reverse('switch_language'), {'lang': 'en', 'next': reverse('login')})
        self.assertEqual(res_sw.status_code, 302)

        res_en = self.client.get(reverse('login'))
        self.assertEqual(res_en.status_code, 200)
        self.assertContains(res_en, '<html lang="en" dir="ltr">')
        self.assertContains(res_en, 'Sign In')

        self.client.post(reverse('switch_language'), {'lang': 'ar', 'next': reverse('login')})
        res_back = self.client.get(reverse('login'))
        self.assertContains(res_back, '<html lang="ar" dir="rtl">')

    def test_login_valid_and_invalid(self):
        bad = self.client.post(reverse('login'), {'username': 'baha', 'password': 'wrong'})
        self.assertEqual(bad.status_code, 200)
        self.assertContains(bad, 'غير صحيحة')

        ok = self.client.post(reverse('login'), {'username': 'baha', 'password': 'StrongPass123!'})
        self.assertRedirects(ok, reverse('dashboard'))

    def test_register_creates_pending_donor_and_validates_hierarchy(self):
        mismatch = self.client.post(reverse('register'), {
            'username': 'new_student',
            'first_name': 'Sara',
            'last_name': 'Nouri',
            'email': 'sara@example.com',
            'phone': '0770123456',
            'university': self.univ.id,
            'campus': self.campus.id,
            'faculty': self.other_faculty.id,  # belongs to other_campus
            'registration_number': '39320001',
            'blood_group': 'A+',
            'password1': 'StrongPass123!',
            'password2': 'StrongPass123!',
        })
        self.assertEqual(mismatch.status_code, 200)
        self.assertFalse(User.objects.filter(username='new_student').exists())

        valid = self.client.post(reverse('register'), {
            'username': 'new_student',
            'first_name': 'Sara',
            'last_name': 'Nouri',
            'email': 'sara@example.com',
            'phone': '0770123456',
            'university': self.univ.id,
            'campus': self.campus.id,
            'faculty': self.faculty.id,
            'registration_number': '39320001',
            'blood_group': 'A+',
            'password1': 'StrongPass123!',
            'password2': 'StrongPass123!',
            'contact_consent': 'true',
        })
        self.assertRedirects(valid, reverse('dashboard'))
        created = DonorProfile.objects.get(registration_number='39320001')
        self.assertEqual(created.verification_status, 'PENDING')

    def test_password_reset_does_not_enumerate_and_confirm_works(self):
        res_unknown = self.client.post(reverse('password_reset'), {'email': 'nobody@nowhere.local'})
        self.assertRedirects(res_unknown, reverse('password_reset_done'))

        res_known = self.client.post(reverse('password_reset'), {'email': 'baha@example.com'})
        self.assertRedirects(res_known, reverse('password_reset_done'))

        uid = urlsafe_base64_encode(force_bytes(self.donor_user.pk))
        token = default_token_generator.make_token(self.donor_user)
        confirm_url = reverse('password_reset_confirm', kwargs={'uidb64': uid, 'token': token})
        get_confirm = self.client.get(confirm_url, follow=True)
        self.assertEqual(get_confirm.status_code, 200)
        self.assertContains(get_confirm, 'new_password1')

        post_confirm = self.client.post(get_confirm.redirect_chain[-1][0], {
            'new_password1': 'NewStrongPass999!',
            'new_password2': 'NewStrongPass999!',
        })
        self.assertRedirects(post_confirm, reverse('password_reset_complete'))
        self.donor_user.refresh_from_db()
        self.assertTrue(self.donor_user.check_password('NewStrongPass999!'))

    def test_donor_workspace_qr_notices_and_profile_update(self):
        Notice.objects.create(user=self.donor_user, title='تم قبول طلبك', body='تم اعتماد حسابك.')
        self.client.force_login(self.donor_user)
        dash = self.client.get(reverse('dashboard'))
        self.assertEqual(dash.status_code, 200)
        self.assertContains(dash, '39311307')
        self.assertContains(dash, '<svg')

        mark_read = self.client.post(reverse('mark_notices_read'))
        self.assertEqual(mark_read.status_code, 200)
        self.assertEqual(self.donor_user.notices.filter(is_read=False).count(), 0)

        upd = self.client.post(reverse('profile'), {
            'action': 'update_profile',
            'first_name': 'Baha',
            'last_name': 'Ousama',
            'email': 'baha@example.com',
            'phone': '0655555556',
            'contact_consent': 'true',
        })
        self.assertRedirects(upd, f"{reverse('dashboard')}?tab=profile")
        self.donor_profile.refresh_from_db()
        self.assertEqual(self.donor_profile.phone, '0655555556')

    def test_admin_permissions_approvals_donation_and_exports(self):
        self.client.force_login(self.donor_user)
        denied = self.client.get(reverse('admin_dashboard'))
        self.assertEqual(denied.status_code, 302)

        self.client.force_login(self.admin_user)
        adm = self.client.get(reverse('admin_dashboard'))
        self.assertEqual(adm.status_code, 200)
        self.assertContains(adm, '39311999')

        bulk = self.client.post(reverse('bulk_approve_donors'), {'selected_profiles': [self.pending_profile.id]})
        self.assertEqual(bulk.status_code, 302)
        self.pending_profile.refresh_from_db()
        self.assertEqual(self.pending_profile.verification_status, 'APPROVED')

        don = self.client.post(reverse('confirm_donation', args=[self.donor_profile.id]), {'donation_type': 'BLOOD'})
        self.assertEqual(don.status_code, 302)
        self.donor_profile.refresh_from_db()
        self.assertFalse(self.donor_profile.is_available)

        rst = self.client.post(reverse('reset_eligibility', args=[self.donor_profile.id]))
        self.assertEqual(rst.status_code, 302)
        self.donor_profile.refresh_from_db()
        self.assertTrue(self.donor_profile.is_available)

        csv_res = self.client.get(reverse('export_donors_csv'))
        self.assertEqual(csv_res.status_code, 200)
        self.assertIn('text/csv', csv_res['Content-Type'])

        json_res = self.client.get(reverse('export_full_json'))
        self.assertEqual(json_res.status_code, 200)
        self.assertIn('application/json', json_res['Content-Type'])

    def test_verify_pass_hides_private_contact_and_handles_statuses(self):
        res_ok = self.client.get(reverse('verify_donor', args=['39311307']))
        self.assertEqual(res_ok.status_code, 200)
        self.assertContains(res_ok, 'B+')
        self.assertNotContains(res_ok, '0655555555')
        self.assertNotContains(res_ok, 'baha@example.com')

        res_pending = self.client.get(reverse('verify_donor', args=['39311999']))
        self.assertEqual(res_pending.status_code, 200)
        self.assertContains(res_pending, '39311999')

        self.pending_profile.verification_status = 'REJECTED'
        self.pending_profile.save()
        res_rej = self.client.get(reverse('verify_donor', args=['39311999']))
        self.assertContains(res_rej, 'غير صالحة')

        res_missing = self.client.get(reverse('verify_donor', args=['UNKNOWN-999']))
        self.assertEqual(res_missing.status_code, 200)
        self.assertContains(res_missing, 'UNKNOWN-999')
