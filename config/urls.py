from django.contrib import admin
from django.urls import path
from django.contrib.auth import views as auth_views
from django.shortcuts import redirect
from core import views

urlpatterns = [
    path('django-admin/', admin.site.urls),
    path('language/', views.switch_language, name='switch_language'),
    path('', lambda request: redirect('login'), name='home'),
    path('register/', views.register, name='register'),
    path('login/', auth_views.LoginView.as_view(template_name='registration/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('directory/', views.directory, name='directory'),
    path('admin-panel/', views.admin_dashboard, name='admin_dashboard'),
    path('admin-panel/bulk-approve/', views.bulk_approve_donors, name='bulk_approve_donors'),
    path('admin-panel/approve/<int:profile_id>/', views.approve_donor, name='approve_donor'),
    path('admin-panel/reject/<int:profile_id>/', views.reject_donor, name='reject_donor'),
    path('admin-panel/donation/<int:profile_id>/', views.confirm_donation, name='confirm_donation'),
    path('admin-panel/reset-eligibility/<int:profile_id>/', views.reset_eligibility, name='reset_eligibility'),
    path('admin-panel/api/stats/', views.admin_stats_api, name='admin_stats_api'),
    path('admin-panel/export/donors/', views.export_donors_csv, name='export_donors_csv'),
    path('admin-panel/export/full-backup/', views.export_full_json, name='export_full_json'),
    path('profile/', views.profile, name='profile'),
    path('verify/<str:registration_number>/', views.verify_donor, name='verify_donor'),
    path('notices/mark-read/', views.mark_notices_read, name='mark_notices_read'),

    # PWA (Progressive Web Application) Suite
    path('manifest.webmanifest', views.manifest_view, name='manifest'),
    path('manifest.json', views.manifest_view),
    path('sw.js', views.service_worker_view, name='service_worker'),
    path('offline/', views.offline_view, name='offline'),

    # Password Reset Suite
    path('password-reset/', views.custom_password_reset, name='password_reset'),
    path('password-reset/done/', views.custom_password_reset_done, name='password_reset_done'),
    path('password-reset-confirm/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(
        template_name='registration/password_reset_confirm.html',
        success_url='/password-reset-complete/'
    ), name='password_reset_confirm'),
    path('password-reset-complete/', auth_views.PasswordResetCompleteView.as_view(
        template_name='registration/password_reset_complete.html'
    ), name='password_reset_complete'),
]
