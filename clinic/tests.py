from django.test import TestCase
from django.urls import reverse
from clinic.models import User, DoctorProfile, Appointment
import datetime
from unittest.mock import patch

class ClinicAuthAndDashboardTests(TestCase):
    def setUp(self):
        # Create Admin
        self.admin_user = User.objects.create_user(
            username='admin_test',
            password='admin_password',
            role=User.Role.ADMIN,
            first_name='Admin',
            last_name='Test'
        )

        # Create Doctor User
        self.doctor_user = User.objects.create_user(
            username='doctor_test',
            password='doctor_password',
            role=User.Role.DOCTOR,
            first_name='Doctor',
            last_name='Test'
        )
        self.doctor_profile = self.doctor_user.doctor_profile
        self.doctor_profile.specialization = 'Cardiology'
        self.doctor_profile.save()

        # Create Doctor Users for chatbot tests
        self.drjohn = User.objects.create_user(
            username='drjohn',
            password='doctorpassword123',
            role=User.Role.DOCTOR,
            first_name='John',
            last_name=''
        )
        self.drjohn.doctor_profile.specialization = 'Cardiology'
        self.drjohn.doctor_profile.save()

        self.drarun = User.objects.create_user(
            username='drarun',
            password='doctorpassword123',
            role=User.Role.DOCTOR,
            first_name='Arun',
            last_name=''
        )
        self.drarun.doctor_profile.specialization = 'Pediatrics'
        self.drarun.doctor_profile.save()

        # Create an Appointment
        self.appointment = Appointment.objects.create(
            patient_name='Test Patient',
            patient_phone='1234567890',
            doctor=self.doctor_profile,
            date=datetime.date.today(),
            time=datetime.time(10, 0),
            status=Appointment.Status.PENDING,
            source=Appointment.Source.WEB
        )

    def test_doctor_profile_creation_signal(self):
        """Test that DoctorProfile is automatically created when User is saved with role DOCTOR."""
        # Check setup profile
        self.assertIsNotNone(self.doctor_user.doctor_profile)
        self.assertEqual(self.doctor_user.doctor_profile.specialization, 'Cardiology')

        # Create a new Doctor
        new_doc = User.objects.create_user(
            username='new_doc',
            password='password',
            role=User.Role.DOCTOR
        )
        self.assertIsNotNone(new_doc.doctor_profile)

    def test_anonymous_access_blocked(self):
        """Test that unauthenticated users cannot access dashboards and are redirected to login."""
        admin_dash_url = reverse('admin_dashboard')
        doctor_dash_url = reverse('doctor_dashboard')

        # Admin dashboard redirects to admin_login
        response = self.client.get(admin_dash_url)
        self.assertRedirects(response, f"{reverse('admin_login')}?next={admin_dash_url}")

        # Doctor dashboard redirects to doctor_login
        response = self.client.get(doctor_dash_url)
        self.assertRedirects(response, f"{reverse('doctor_login')}?next={doctor_dash_url}")

    def test_admin_portal_login(self):
        """Test admin login form success and failure, and redirect logic."""
        admin_login_url = reverse('admin_login')

        # Login with correct Admin credentials
        response = self.client.post(admin_login_url, {
            'username': 'admin_test',
            'password': 'admin_password'
        }, follow=True)
        self.assertContains(response, 'Welcome, Admin')
        self.assertTrue(response.context['user'].is_authenticated)
        self.assertEqual(response.context['user'].role, User.Role.ADMIN)

        # Logout
        self.client.logout()

        # Login with Doctor credentials on Admin Login Page (should fail)
        response = self.client.post(admin_login_url, {
            'username': 'doctor_test',
            'password': 'doctor_password'
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Invalid username or password.')

    def test_doctor_portal_login(self):
        """Test doctor login form success and failure, and redirect logic."""
        doctor_login_url = reverse('doctor_login')

        # Login with correct Doctor credentials
        response = self.client.post(doctor_login_url, {
            'username': 'doctor_test',
            'password': 'doctor_password'
        }, follow=True)
        self.assertContains(response, 'Welcome, Dr. Doctor')
        self.assertTrue(response.context['user'].is_authenticated)
        self.assertEqual(response.context['user'].role, User.Role.DOCTOR)

        # Logout
        self.client.logout()

        # Login with Admin credentials on Doctor Login Page (should fail)
        response = self.client.post(doctor_login_url, {
            'username': 'admin_test',
            'password': 'admin_password'
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Invalid username or password.')

    def test_role_based_access_control(self):
        """Test that Admin cannot access doctor pages and Doctor cannot access admin pages."""
        # 1. Login as Admin
        self.client.login(username='admin_test', password='admin_password')

        # Admin can access admin dashboard
        response = self.client.get(reverse('admin_dashboard'))
        self.assertEqual(response.status_code, 200)

        # Admin attempting to access doctor dashboard (should be redirected to admin_dashboard)
        response = self.client.get(reverse('doctor_dashboard'), follow=True)
        self.assertRedirects(response, reverse('admin_dashboard'))

        # Logout
        self.client.logout()

        # 2. Login as Doctor
        self.client.login(username='doctor_test', password='doctor_password')

        # Doctor can access doctor dashboard
        response = self.client.get(reverse('doctor_dashboard'))
        self.assertEqual(response.status_code, 200)

        # Doctor attempting to access admin dashboard (should be redirected to doctor_dashboard)
        response = self.client.get(reverse('admin_dashboard'), follow=True)
        self.assertRedirects(response, reverse('doctor_dashboard'))

    def test_appointment_actions(self):
        """Test admin actions: Confirm, Cancel, Delete appointment."""
        self.client.login(username='admin_test', password='admin_password')

        # Confirm appointment
        confirm_url = reverse('appointment_status_update', kwargs={'pk': self.appointment.pk, 'action': 'confirm'})
        response = self.client.post(confirm_url)
        self.appointment.refresh_from_db()
        self.assertEqual(self.appointment.status, Appointment.Status.CONFIRMED)

        # Cancel appointment
        cancel_url = reverse('appointment_status_update', kwargs={'pk': self.appointment.pk, 'action': 'cancel'})
        response = self.client.post(cancel_url)
        self.appointment.refresh_from_db()
        self.assertEqual(self.appointment.status, Appointment.Status.CANCELLED)

        # Delete appointment
        delete_url = reverse('appointment_delete', kwargs={'pk': self.appointment.pk})
        response = self.client.post(delete_url)
        self.assertFalse(Appointment.objects.filter(pk=self.appointment.pk).exists())

    def test_doctor_crud_actions(self):
        """Test admin CRUD operations on Doctors."""
        self.client.login(username='admin_test', password='admin_password')

        # Add doctor
        add_url = reverse('doctor_add')
        response = self.client.post(add_url, {
            'username': 'drnew',
            'password': 'newpassword123',
            'first_name': 'New',
            'last_name': 'Doctor',
            'email': 'new.doc@carelink.com',
            'specialization': 'Dermatology',
            'department': 'Dermatology',
            'phone': '111-222-3333'
        })
        self.assertEqual(response.status_code, 302) # Redirects on success
        new_doctor_profile = DoctorProfile.objects.get(user__username='drnew')
        self.assertEqual(new_doctor_profile.specialization, 'Dermatology')

        # Edit doctor
        edit_url = reverse('doctor_edit', kwargs={'pk': new_doctor_profile.pk})
        response = self.client.post(edit_url, {
            'username': 'drnew', # Username is readonly in edit form, but needed as input post
            'password': '', # Blank password to keep same
            'first_name': 'UpdatedNew',
            'last_name': 'Doctor',
            'email': 'new.doc@carelink.com',
            'specialization': 'Pediatrics', # Changed specialization
            'department': 'Pediatrics',
            'phone': '111-222-3333'
        })
        self.assertEqual(response.status_code, 302)
        new_doctor_profile.refresh_from_db()
        self.assertEqual(new_doctor_profile.specialization, 'Pediatrics')
        self.assertEqual(new_doctor_profile.user.first_name, 'UpdatedNew')

        # Delete doctor
        delete_url = reverse('doctor_delete', kwargs={'pk': new_doctor_profile.pk})
        response = self.client.post(delete_url)
        self.assertEqual(response.status_code, 302)
        self.assertFalse(DoctorProfile.objects.filter(pk=new_doctor_profile.pk).exists())
        self.assertFalse(User.objects.filter(username='drnew').exists())

    @patch('clinic.ai_agent.genai.GenerativeModel')
    def test_whatsapp_chatbot_flow(self, mock_model_class):
        """Test that the webhook routes to the Gemini agent and executes the loop."""
        from django.conf import settings
        original_key = getattr(settings, 'GEMINI_API_KEY', None)
        settings.GEMINI_API_KEY = 'test_key'

        try:
            # Set up mock response
            mock_model = mock_model_class.return_value
            mock_chat = mock_model.start_chat.return_value
            mock_response = mock_chat.send_message.return_value
            mock_response.text = "Hello! I am CareLink, how can I help you book your appointment?"
            
            # Mock chat history structure
            mock_chat.history = []

            webhook_url = reverse('whatsapp_webhook')
            phone = 'whatsapp:+19876543210'

            response = self.client.post(webhook_url, {'From': phone, 'Body': 'Hi, I need an appointment'})
            self.assertEqual(response.status_code, 200)
            self.assertIn("Hello! I am CareLink", response.content.decode())

            # Verify that Gemini config was invoked
            mock_model_class.assert_called_once()
        finally:
            settings.GEMINI_API_KEY = original_key

    def test_whatsapp_fallback_agent(self):
        """Test that the chatbot falls back to rules-based responses when no key is set."""
        from django.conf import settings
        original_key = getattr(settings, 'GEMINI_API_KEY', None)
        settings.GEMINI_API_KEY = None # Clear key

        try:
            webhook_url = reverse('whatsapp_webhook')
            phone = 'whatsapp:+19876543210'

            # Ask for doctors list
            response = self.client.post(webhook_url, {'From': phone, 'Body': 'show doctors'})
            self.assertEqual(response.status_code, 200)
            self.assertIn("Available Doctors", response.content.decode())
            self.assertIn("Dr. John", response.content.decode())

            # Test general query prompts fallback message
            response = self.client.post(webhook_url, {'From': phone, 'Body': 'Hi'})
            self.assertIn("CareLink AI Fallback mode", response.content.decode())
        finally:
            settings.GEMINI_API_KEY = original_key

