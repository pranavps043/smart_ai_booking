from django.contrib.auth.mixins import UserPassesTestMixin
from django.shortcuts import redirect
from django.contrib import messages
from django.urls import reverse

class AdminRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_authenticated and self.request.user.is_admin()

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            # Authenticated but not admin (so must be Doctor)
            return redirect('doctor_dashboard')
        messages.error(self.request, "Please log in to access the Admin Dashboard.")
        return redirect(f"{reverse('admin_login')}?next={self.request.path}")


class DoctorRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_authenticated and self.request.user.is_doctor()

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            # Authenticated but not doctor (so must be Admin)
            return redirect('admin_dashboard')
        messages.error(self.request, "Please log in to access the Doctor Dashboard.")
        return redirect(f"{reverse('doctor_login')}?next={self.request.path}")
