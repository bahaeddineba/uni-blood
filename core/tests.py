from datetime import date
from dateutil.relativedelta import relativedelta
from django.test import TestCase, override_settings
from django.contrib.auth.models import User
from django.utils import timezone
from .models import University,Campus,Faculty,DonorProfile,Donation
class EligibilityTests(TestCase):
    def setUp(self):
        u=University.objects.create(name='Test University'); c=Campus.objects.create(university=u,name='Main'); f=Faculty.objects.create(campus=c,name='Science')
        user=User.objects.create_user(username='donor',password='StrongPass123!')
        self.profile=DonorProfile.objects.create(user=user,phone='0550000000',university=u,campus=c,faculty=f,registration_number='T-001',blood_group='O+',verification_status='APPROVED')
        self.admin=User.objects.create_superuser(username='admin',email='admin@test.local',password='StrongPass123!')
    @override_settings(DONATION_ELIGIBILITY_INTERVAL_MONTHS=3)
    def test_confirmed_donation_sets_next_eligibility(self):
        today=timezone.localdate(); donation=Donation.objects.create(donor=self.profile,donation_date=today,confirmed_by=self.admin)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.next_eligibility_date,today+relativedelta(months=3))
        self.assertFalse(self.profile.is_available)
    def test_pending_donor_is_not_available(self):
        self.profile.verification_status='PENDING'; self.profile.save()
        self.assertFalse(self.profile.is_available)
