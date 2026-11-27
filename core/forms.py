from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm
from django.db import transaction
from .models import DonorProfile, University, Campus, Faculty

class RegisterForm(UserCreationForm):
    first_name = forms.CharField(label='الاسم', max_length=150)
    last_name = forms.CharField(label='اللقب', max_length=150)
    email = forms.EmailField(label='البريد الإلكتروني')
    phone = forms.CharField(label='رقم الهاتف', max_length=30)
    university = forms.ModelChoiceField(queryset=University.objects.all(), label='الجامعة')
    campus = forms.ModelChoiceField(queryset=Campus.objects.all(), label='القطب الجامعي')
    faculty = forms.ModelChoiceField(queryset=Faculty.objects.all(), label='الكلية')
    registration_number = forms.CharField(label='رقم التسجيل الجامعي', max_length=80)
    blood_group = forms.ChoiceField(
        choices=[('', 'اختر زمرة الدم')] + list(DonorProfile._meta.get_field('blood_group').choices),
        label='زمرة الدم'
    )
    contact_consent = forms.BooleanField(
        required=False,
        label='أوافق على إمكانية التواصل معي بشأن حملات التبرع'
    )

    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'password1', 'password2')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].label = 'اسم المستخدم'
        self.fields['password1'].label = 'كلمة المرور'
        self.fields['password2'].label = 'تأكيد كلمة المرور'
        univ = University.objects.first()
        if univ:
            self.fields['university'].initial = univ.id
        campus_3 = Campus.objects.filter(name__icontains='3').first() or Campus.objects.first()
        if campus_3:
            self.fields['campus'].initial = campus_3.id

    def clean_registration_number(self):
        reg_num = self.cleaned_data.get('registration_number', '').strip()
        if not reg_num:
            raise forms.ValidationError('يرجى إدخال رقم التسجيل الجامعي.')
        if DonorProfile.objects.filter(registration_number=reg_num).exists():
            raise forms.ValidationError('رقم التسجيل الجامعي هذا مسجل مسبقاً في النظام. يرجى التحقق من الرقم أو تسجيل الدخول.')
        return reg_num

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip().lower()
        if not email:
            raise forms.ValidationError('يرجى إدخال البريد الإلكتروني.')
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('البريد الإلكتروني هذا مستخدم بالفعل. يرجى استخدام بريد آخر أو تسجيل الدخول.')
        return email

    def clean_phone(self):
        phone = self.cleaned_data.get('phone', '').strip()
        if not phone:
            raise forms.ValidationError('يرجى إدخال رقم الهاتف للتواصل في حالات الطوارئ.')
        return phone

    def clean(self):
        data = super().clean()
        campus = data.get('campus')
        faculty = data.get('faculty')
        university = data.get('university')
        if campus and university and campus.university_id != university.id:
            self.add_error('campus', 'القطب المحدد لا يتبع الجامعة المختارة.')
        if faculty and campus and faculty.campus_id != campus.id:
            self.add_error('faculty', 'الكلية المحددة لا تتبع القطب المختار.')
        return data

    def _post_clean(self):
        super()._post_clean()
        for field, error_list in list(self._errors.items()):
            translated = []
            for err in error_list:
                s = str(err)
                if 'too short' in s.lower():
                    translated.append('كلمة المرور قصيرة جداً. يجب أن تتكون من 8 خانات على الأقل.')
                elif 'too common' in s.lower():
                    translated.append('كلمة المرور هذه شائعة جداً وسهلة التخمين.')
                elif 'entirely numeric' in s.lower():
                    translated.append('كلمة المرور لا يمكن أن تكون أرقاماً فقط.')
                elif 'similar' in s.lower() and 'attribute' in s.lower():
                    translated.append('كلمة المرور تشبه معلوماتك الشخصية كثيراً.')
                elif "didn't match" in s.lower() or "didn’t match" in s.lower():
                    translated.append('تأكيد كلمة المرور غير متطابق مع كلمة المرور الأولى.')
                else:
                    translated.append(err)
            self._errors[field] = translated

    def save(self, commit=True):
        with transaction.atomic():
            user = super().save(commit=False)
            user.first_name = self.cleaned_data['first_name'].strip()
            user.last_name = self.cleaned_data['last_name'].strip()
            user.email = self.cleaned_data['email'].strip().lower()
            if commit:
                user.save()
                DonorProfile.objects.create(
                    user=user,
                    phone=self.cleaned_data['phone'].strip(),
                    university=self.cleaned_data['university'],
                    campus=self.cleaned_data['campus'],
                    faculty=self.cleaned_data['faculty'],
                    registration_number=self.cleaned_data['registration_number'].strip(),
                    blood_group=self.cleaned_data['blood_group'],
                    contact_consent=self.cleaned_data.get('contact_consent', False)
                )
            return user

class ProfileUpdateForm(forms.Form):
    first_name = forms.CharField(label='الاسم', max_length=150, required=True)
    last_name = forms.CharField(label='اللقب', max_length=150, required=True)
    email = forms.EmailField(label='البريد الإلكتروني', required=True)
    phone = forms.CharField(label='رقم الهاتف', max_length=30, required=True)
    contact_consent = forms.BooleanField(label='الموافقة على التواصل في حملات التبرع وحالات الطوارئ', required=False)

    def __init__(self, *args, user=None, profile=None, **kwargs):
        self.user = user
        self.profile = profile
        super().__init__(*args, **kwargs)

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip().lower()
        if not email:
            raise forms.ValidationError('يرجى إدخال البريد الإلكتروني.')
        if self.user and User.objects.filter(email__iexact=email).exclude(pk=self.user.pk).exists():
            raise forms.ValidationError('البريد الإلكتروني هذا مستخدم بالفعل من قبل حساب آخر.')
        return email

    def clean_phone(self):
        phone = self.cleaned_data.get('phone', '').strip()
        if not phone:
            raise forms.ValidationError('يرجى إدخال رقم هاتف صالح.')
        return phone

    def save(self):
        with transaction.atomic():
            self.user.first_name = self.cleaned_data['first_name'].strip()
            self.user.last_name = self.cleaned_data['last_name'].strip()
            self.user.email = self.cleaned_data['email'].strip().lower()
            self.user.save(update_fields=['first_name', 'last_name', 'email'])
            
            self.profile.phone = self.cleaned_data['phone'].strip()
            self.profile.contact_consent = self.cleaned_data.get('contact_consent', False)
            self.profile.save(update_fields=['phone', 'contact_consent'])
            return self.profile
