from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm
from django.db import transaction
from .models import DonorProfile, University, Campus, Faculty
from .i18n import bi, localize_institution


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

    def __init__(self, *args, lang='ar', **kwargs):
        self.lang = lang
        super().__init__(*args, **kwargs)
        self.fields['username'].label = bi('اسم المستخدم', 'Username', lang)
        self.fields['first_name'].label = bi('الاسم', 'First Name', lang)
        self.fields['last_name'].label = bi('اللقب', 'Last Name', lang)
        self.fields['email'].label = bi('البريد الإلكتروني', 'Email Address', lang)
        self.fields['phone'].label = bi('رقم الهاتف', 'Phone Number', lang)
        self.fields['university'].label = bi('الجامعة', 'University', lang)
        self.fields['campus'].label = bi('القطب الجامعي', 'University Campus', lang)
        self.fields['faculty'].label = bi('الكلية / المعهد', 'Faculty / Institute', lang)
        self.fields['registration_number'].label = bi('رقم التسجيل الجامعي', 'University Registration ID', lang)
        self.fields['blood_group'].label = bi('زمرة الدم', 'Blood Group', lang)
        self.fields['blood_group'].choices = [
            ('', bi('اختر زمرة الدم', 'Select blood group', lang))
        ] + list(DonorProfile._meta.get_field('blood_group').choices)
        self.fields['contact_consent'].label = bi(
            'أوافق على التواصل معي عبر الهاتف أو الواتساب عند الحاجة الطارئة لزمرة دمي بالجامعة.',
            'I agree to be contacted by phone or WhatsApp during urgent university blood needs for my blood group.',
            lang
        )
        self.fields['password1'].label = bi('كلمة المرور', 'Password', lang)
        self.fields['password2'].label = bi('تأكيد كلمة المرور', 'Confirm Password', lang)

        # Localize required error messages per field cleanly
        for fname, field in self.fields.items():
            if field.required:
                field.error_messages['required'] = bi(
                    f'يرجى إدخال {field.label}.',
                    f'{field.label} is required.',
                    lang
                )
            if fname == 'email':
                field.error_messages['invalid'] = bi(
                    'يرجى إدخال بريد إلكتروني صحيح.',
                    'Please enter a valid email address.',
                    lang
                )

        if lang == 'en':
            self.fields['university'].label_from_instance = lambda obj: localize_institution(obj.name, 'en')
            self.fields['campus'].label_from_instance = lambda obj: localize_institution(obj.name, 'en')
            self.fields['faculty'].label_from_instance = lambda obj: localize_institution(obj.name, 'en')

        univ = University.objects.first()
        if univ:
            self.fields['university'].initial = univ.id
        campus_3 = Campus.objects.filter(name__icontains='3').first() or Campus.objects.first()
        if campus_3:
            self.fields['campus'].initial = campus_3.id

    def clean_username(self):
        username = self.cleaned_data.get('username', '').strip()
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError(bi(
                'اسم المستخدم هذا مسجل مسبقاً. يرجى اختيار اسم آخر أو تسجيل الدخول.',
                'This username is already taken. Please choose another or sign in.',
                self.lang
            ))
        return username

    def clean_registration_number(self):
        reg_num = self.cleaned_data.get('registration_number', '').strip()
        if not reg_num:
            raise forms.ValidationError(bi(
                'يرجى إدخال رقم التسجيل الجامعي.',
                'Please enter your university registration ID.',
                self.lang
            ))
        if DonorProfile.objects.filter(registration_number=reg_num).exists():
            raise forms.ValidationError(bi(
                'رقم التسجيل الجامعي هذا مسجل مسبقاً في النظام. يرجى التحقق من الرقم أو تسجيل الدخول.',
                'This university registration ID is already registered. Please sign in or check your ID.',
                self.lang
            ))
        return reg_num

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip().lower()
        if not email:
            raise forms.ValidationError(bi(
                'يرجى إدخال البريد الإلكتروني.',
                'Please enter your email address.',
                self.lang
            ))
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(bi(
                'البريد الإلكتروني هذا مستخدم بالفعل. يرجى استخدام بريد آخر أو تسجيل الدخول.',
                'This email address is already in use. Please use another email or sign in.',
                self.lang
            ))
        return email

    def clean_phone(self):
        phone = self.cleaned_data.get('phone', '').strip()
        if not phone:
            raise forms.ValidationError(bi(
                'يرجى إدخال رقم الهاتف للتواصل في حالات الطوارئ.',
                'Please enter a valid phone number for urgent outreach.',
                self.lang
            ))
        return phone

    def clean(self):
        data = super().clean()
        campus = data.get('campus')
        faculty = data.get('faculty')
        university = data.get('university')
        if campus and university and campus.university_id != university.id:
            self.add_error('campus', bi(
                'القطب المحدد لا يتبع الجامعة المختارة.',
                'The selected campus does not belong to the chosen university.',
                self.lang
            ))
        if faculty and campus and faculty.campus_id != campus.id:
            self.add_error('faculty', bi(
                'الكلية المحددة لا تتبع القطب المختار.',
                'The selected faculty does not belong to the chosen campus.',
                self.lang
            ))
        return data

    def _post_clean(self):
        super()._post_clean()
        for field, error_list in list(self._errors.items()):
            translated = []
            for err in error_list:
                s = str(err)
                low = s.lower()
                if 'too short' in low:
                    translated.append(bi(
                        'كلمة المرور قصيرة جداً. يجب أن تتكون من 8 خانات على الأقل.',
                        'Password is too short. It must contain at least 8 characters.',
                        self.lang
                    ))
                elif 'too common' in low:
                    translated.append(bi(
                        'كلمة المرور هذه شائعة جداً وسهلة التخمين.',
                        'This password is too common and easy to guess.',
                        self.lang
                    ))
                elif 'entirely numeric' in low:
                    translated.append(bi(
                        'كلمة المرور لا يمكن أن تكون أرقاماً فقط.',
                        'Password cannot be entirely numeric.',
                        self.lang
                    ))
                elif 'similar' in low and 'attribute' in low:
                    translated.append(bi(
                        'كلمة المرور تشبه معلوماتك الشخصية كثيراً.',
                        'Password is too similar to your personal information.',
                        self.lang
                    ))
                elif "didn't match" in low or "didn’t match" in low:
                    translated.append(bi(
                        'تأكيد كلمة المرور غير متطابق مع كلمة المرور الأولى.',
                        'The two password fields did not match.',
                        self.lang
                    ))
                elif 'already exists' in low:
                    translated.append(bi(
                        'اسم المستخدم هذا مستخدم بالفعل.',
                        'A user with that username already exists.',
                        self.lang
                    ))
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

    def __init__(self, *args, user=None, profile=None, lang='ar', **kwargs):
        self.user = user
        self.profile = profile
        self.lang = lang
        super().__init__(*args, **kwargs)
        self.fields['first_name'].label = bi('الاسم', 'First Name', lang)
        self.fields['last_name'].label = bi('اللقب', 'Last Name', lang)
        self.fields['email'].label = bi('البريد الإلكتروني', 'Email Address', lang)
        self.fields['phone'].label = bi('رقم الهاتف', 'Phone Number', lang)
        self.fields['contact_consent'].label = bi(
            'أوافق على تلقي نداءات الاستغاثة الطبية عبر واتساب عند الحاجة لزمرتي',
            'I consent to receive urgent WhatsApp outreach when my blood group is needed',
            lang
        )

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip().lower()
        if not email:
            raise forms.ValidationError(bi(
                'يرجى إدخال البريد الإلكتروني.',
                'Please enter your email address.',
                self.lang
            ))
        if self.user and User.objects.filter(email__iexact=email).exclude(pk=self.user.pk).exists():
            raise forms.ValidationError(bi(
                'البريد الإلكتروني هذا مستخدم بالفعل من قبل حساب آخر.',
                'This email address is already used by another account.',
                self.lang
            ))
        return email

    def clean_phone(self):
        phone = self.cleaned_data.get('phone', '').strip()
        if not phone:
            raise forms.ValidationError(bi(
                'يرجى إدخال رقم هاتف صالح.',
                'Please enter a valid phone number.',
                self.lang
            ))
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
