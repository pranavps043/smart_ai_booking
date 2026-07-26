from django.urls import path
from django.views.generic import RedirectView
from clinic import views

urlpatterns = [
    # Redirect base URL to admin login
    path('', RedirectView.as_view(pattern_name='admin_login', permanent=False), name='root_redirect'),

    # Authentication
    path('admin-login/', views.AdminLoginView.as_view(), name='admin_login'),
    path('doctor-login/', views.DoctorLoginView.as_view(), name='doctor_login'),
    path('logout/', views.CustomLogoutView.as_view(), name='logout'),

    # Admin Portal
    path('admin-dashboard/', views.AdminDashboardView.as_view(), name='admin_dashboard'),
    path('admin-dashboard/appointments/', views.AdminAppointmentListView.as_view(), name='admin_appointments'),
    path('admin-dashboard/appointments/<str:source_filter>/', views.AdminAppointmentListView.as_view(), name='admin_appointments_filtered'),
    path('admin-dashboard/appointments/<int:pk>/update-status/<str:action>/', views.AppointmentStatusUpdateView.as_view(), name='appointment_status_update'),
    path('admin-dashboard/appointments/<int:pk>/delete/', views.AppointmentDeleteView.as_view(), name='appointment_delete'),
    
    path('admin-dashboard/doctors/', views.AdminDoctorListView.as_view(), name='doctor_list'),
    path('admin-dashboard/doctors/add/', views.DoctorCreateView.as_view(), name='doctor_add'),
    path('admin-dashboard/doctors/<int:pk>/edit/', views.DoctorUpdateView.as_view(), name='doctor_edit'),
    path('admin-dashboard/doctors/<int:pk>/delete/', views.DoctorDeleteView.as_view(), name='doctor_delete'),

    # Doctor Portal
    path('doctor-dashboard/', views.DoctorDashboardView.as_view(), name='doctor_dashboard'),
    path('doctor-dashboard/appointments/', views.DoctorAppointmentListView.as_view(), name='doctor_appointments'),
    path('doctor-dashboard/profile/', views.DoctorProfileView.as_view(), name='doctor_profile'),

    # WhatsApp API Webhook
    path('api/whatsapp-webhook/', views.WhatsAppWebhookView.as_view(), name='whatsapp_webhook'),
]
