from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import ListView, CreateView, UpdateView, DeleteView, TemplateView
from django.contrib import messages
from django.contrib.auth import login as auth_login, logout as auth_logout
from django.contrib.auth.views import LoginView
from django.db.models import Q, Count
from django.http import HttpResponseRedirect, HttpResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
import datetime

from clinic.models import User, DoctorProfile, Appointment
from clinic.forms import (
    AdminLoginForm, DoctorLoginForm, DoctorForm, DoctorSelfProfileForm
)
from clinic.decorators import AdminRequiredMixin, DoctorRequiredMixin
from clinic.whatsapp import send_whatsapp_message, send_whatsapp_button_message

# =====================================================================
# AUTHENTICATION VIEWS
# =====================================================================

class AdminLoginView(LoginView):
    template_name = 'clinic/admin_login.html'
    form_class = AdminLoginForm
    redirect_authenticated_user = True

    def get_success_url(self):
        return reverse_lazy('admin_dashboard')

    def form_valid(self, form):
        user = form.get_user()
        if not user.is_admin():
            form.add_error(None, "Invalid username or password.")
            return self.form_invalid(form)
        
        auth_login(self.request, user)
        
        # Remember Me logic
        remember_me = form.cleaned_data.get('remember_me', False)
        if not remember_me:
            self.request.session.set_expiry(0) # expires on browser close
        else:
            self.request.session.set_expiry(1209600) # 2 weeks in seconds
            
        messages.success(self.request, f"Welcome back, {user.username}!")
        return redirect('admin_dashboard')


class DoctorLoginView(LoginView):
    template_name = 'clinic/doctor_login.html'
    form_class = DoctorLoginForm
    redirect_authenticated_user = True

    def get_success_url(self):
        return reverse_lazy('doctor_dashboard')

    def form_valid(self, form):
        user = form.get_user()
        if not user.is_doctor():
            form.add_error(None, "Invalid username or password.")
            return self.form_invalid(form)
        
        auth_login(self.request, user)
        messages.success(self.request, f"Welcome back, Dr. {user.first_name or user.username}!")
        return redirect('doctor_dashboard')


class CustomLogoutView(View):
    def get(self, request, *args, **kwargs):
        role = request.user.role if request.user.is_authenticated else None
        auth_logout(request)
        messages.info(request, "You have been successfully logged out.")
        if role == User.Role.DOCTOR:
            return redirect('doctor_login')
        else:
            return redirect('admin_login')

    def post(self, request, *args, **kwargs):
        return self.get(request, *args, **kwargs)


# =====================================================================
# ADMIN VIEWS
# =====================================================================

class AdminDashboardView(AdminRequiredMixin, TemplateView):
    template_name = 'clinic/admin_dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Dashboard Cards stats
        context['total_doctors'] = DoctorProfile.objects.count()
        context['total_appointments'] = Appointment.objects.count()
        context['pending_count'] = Appointment.objects.filter(status=Appointment.Status.PENDING).count()
        context['confirmed_count'] = Appointment.objects.filter(status=Appointment.Status.CONFIRMED).count()
        context['cancelled_count'] = Appointment.objects.filter(status=Appointment.Status.CANCELLED).count()
        
        # Recent appointments
        context['recent_appointments'] = Appointment.objects.order_by('-created_at')[:5]
        context['active_page'] = 'dashboard'
        return context


class AdminAppointmentListView(AdminRequiredMixin, ListView):
    model = Appointment
    template_name = 'clinic/admin_appointments.html'
    context_object_name = 'appointments'
    
    def get_queryset(self):
        queryset = Appointment.objects.all().order_by('-date', '-time')
        
        # WhatsApp Pre-filter
        is_whatsapp = self.kwargs.get('source_filter') == 'whatsapp'
        if is_whatsapp:
            queryset = queryset.filter(source=Appointment.Source.WHATSAPP)
            
        # Search patient name or phone
        q = self.request.GET.get('q', '')
        if q:
            queryset = queryset.filter(
                Q(patient_name__icontains=q) | 
                Q(patient_phone__icontains=q) |
                Q(patient_email__icontains=q)
            )
            
        # Filter by Doctor
        doctor_id = self.request.GET.get('doctor', '')
        if doctor_id:
            queryset = queryset.filter(doctor_id=doctor_id)
            
        # Filter by Status
        status = self.request.GET.get('status', '')
        if status:
            queryset = queryset.filter(status=status)
            
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['doctors'] = DoctorProfile.objects.all()
        context['status_choices'] = Appointment.Status.choices
        context['q'] = self.request.GET.get('q', '')
        context['selected_doctor'] = self.request.GET.get('doctor', '')
        context['selected_status'] = self.request.GET.get('status', '')
        
        is_whatsapp = self.kwargs.get('source_filter') == 'whatsapp'
        context['is_whatsapp'] = is_whatsapp
        context['active_page'] = 'whatsapp' if is_whatsapp else 'appointments'
        return context


class AdminDoctorListView(AdminRequiredMixin, ListView):
    model = DoctorProfile
    template_name = 'clinic/admin_doctors.html'
    context_object_name = 'doctors'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['active_page'] = 'doctors'
        return context


class DoctorCreateView(AdminRequiredMixin, CreateView):
    model = DoctorProfile
    form_class = DoctorForm
    template_name = 'clinic/doctor_form.html'
    success_url = reverse_lazy('doctor_list')

    def form_valid(self, form):
        messages.success(self.request, "Doctor added successfully!")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = "Add New Doctor"
        context['active_page'] = 'doctors'
        return context


class DoctorUpdateView(AdminRequiredMixin, UpdateView):
    model = DoctorProfile
    form_class = DoctorForm
    template_name = 'clinic/doctor_form.html'
    success_url = reverse_lazy('doctor_list')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user_instance'] = self.object.user
        return kwargs

    def form_valid(self, form):
        messages.success(self.request, "Doctor details updated successfully!")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = f"Edit Doctor: {self.object}"
        context['active_page'] = 'doctors'
        return context


class DoctorDeleteView(AdminRequiredMixin, DeleteView):
    model = DoctorProfile
    template_name = 'clinic/doctor_confirm_delete.html'
    success_url = reverse_lazy('doctor_list')

    def form_valid(self, form):
        doctor = self.get_object()
        user = doctor.user
        success_url = self.get_success_url()
        doctor.delete()
        user.delete() # Also delete the user record
        messages.success(self.request, f"Dr. {user.get_full_name() or user.username} deleted successfully.")
        return HttpResponseRedirect(success_url)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['active_page'] = 'doctors'
        return context


# =====================================================================
# APPOINTMENT ACTIONS (ADMIN ONLY)
# =====================================================================

class AppointmentStatusUpdateView(AdminRequiredMixin, View):
    def post(self, request, pk, action):
        from clinic.whatsapp import send_whatsapp_message
        appointment = get_object_or_404(Appointment, pk=pk)
        if action == 'confirm':
            appointment.status = Appointment.Status.CONFIRMED
            messages.success(request, f"Appointment for {appointment.patient_name} has been CONFIRMED.")
            # Notify patient
            send_whatsapp_message(
                to_number=appointment.patient_phone,
                body=(
                    f"Hello {appointment.patient_name}, your appointment with {appointment.doctor} "
                    f"on {appointment.date} at {appointment.time.strftime('%I:%M %p')} has been CONFIRMED. Thank you!"
                )
            )
        elif action == 'cancel':
            appointment.status = Appointment.Status.CANCELLED
            messages.warning(request, f"Appointment for {appointment.patient_name} has been CANCELLED.")
            # Notify patient
            send_whatsapp_message(
                to_number=appointment.patient_phone,
                body=f"Hello {appointment.patient_name}, your appointment with {appointment.doctor} on {appointment.date} has been CANCELLED."
            )
        appointment.save()
        
        # Redirect back to referring page or dashboard appointments
        referer = request.META.get('HTTP_REFERER')
        if referer:
            return HttpResponseRedirect(referer)
        return redirect('admin_appointments')


class AppointmentDeleteView(AdminRequiredMixin, View):
    def post(self, request, pk):
        appointment = get_object_or_404(Appointment, pk=pk)
        name = appointment.patient_name
        appointment.delete()
        messages.error(request, f"Appointment for {name} has been DELETED.")
        
        referer = request.META.get('HTTP_REFERER')
        if referer:
            return HttpResponseRedirect(referer)
        return redirect('admin_appointments')


# =====================================================================
# DOCTOR PORTAL VIEWS
# =====================================================================

class DoctorDashboardView(DoctorRequiredMixin, TemplateView):
    template_name = 'clinic/doctor_dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        doctor_profile = self.request.user.doctor_profile
        
        # Doctor's appointments
        my_appointments = Appointment.objects.filter(doctor=doctor_profile)
        
        context['total_appointments'] = my_appointments.count()
        context['pending_count'] = my_appointments.filter(status=Appointment.Status.PENDING).count()
        context['confirmed_count'] = my_appointments.filter(status=Appointment.Status.CONFIRMED).count()
        context['cancelled_count'] = my_appointments.filter(status=Appointment.Status.CANCELLED).count()
        
        # Recent appointments
        context['recent_appointments'] = my_appointments.order_by('-date', '-time')[:5]
        context['active_page'] = 'dashboard'
        return context


class DoctorAppointmentListView(DoctorRequiredMixin, ListView):
    model = Appointment
    template_name = 'clinic/doctor_appointments.html'
    context_object_name = 'appointments'

    def get_queryset(self):
        doctor_profile = self.request.user.doctor_profile
        return Appointment.objects.filter(doctor=doctor_profile).order_by('-date', '-time')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['active_page'] = 'appointments'
        return context


class DoctorProfileView(DoctorRequiredMixin, UpdateView):
    model = DoctorProfile
    form_class = DoctorSelfProfileForm
    template_name = 'clinic/doctor_profile.html'
    success_url = reverse_lazy('doctor_dashboard')

    def get_object(self, queryset=None):
        return self.request.user.doctor_profile

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user_instance'] = self.request.user
        return kwargs

    def form_valid(self, form):
        messages.success(self.request, "Your profile has been updated successfully.")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['active_page'] = 'profile'
        return context


from clinic.models import ChatState

@method_decorator(csrf_exempt, name='dispatch')
class WhatsAppWebhookView(View):
    def get(self, request, *args, **kwargs):
        verify_token = "clinic_verify_token"
        mode = request.GET.get('hub.mode')
        token = request.GET.get('hub.verify_token')
        challenge = request.GET.get('hub.challenge')
        if mode == 'subscribe' and token == verify_token:
            return HttpResponse(challenge, status=200)
        return HttpResponse("Verify webhook", status=200)

    def post(self, request, *args, **kwargs):
        # Twilio sends form-urlencoded data
        phone_number = request.POST.get('From', '').strip()
        message_body = request.POST.get('Body', '').strip()

        if not phone_number or not message_body:
            return HttpResponse("No parameters received.", status=400)

        # Retrieve or create chat state
        chat_state, created = ChatState.objects.get_or_create(phone_number=phone_number)
        
        # Call the Gemini AI Agent
        from clinic.ai_agent import run_ai_agent
        reply_text = run_ai_agent(chat_state, message_body)

        print(f"DEBUG WHATSAPP - From: {phone_number} | Msg: {message_body} | Reply: {reply_text}")

        # Return TwiML response
        from django.utils.html import escape
        escaped_reply = escape(reply_text)
        twiml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Message>{escaped_reply}</Message>
</Response>"""
        return HttpResponse(twiml, content_type='application/xml')
