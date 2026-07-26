from django.db import models
from django.contrib.auth.models import AbstractUser
from django.db.models.signals import post_save
from django.dispatch import receiver

class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = 'ADMIN', 'Admin'
        DOCTOR = 'DOCTOR', 'Doctor'

    role = models.CharField(
        max_length=10,
        choices=Role.choices,
        default=Role.ADMIN
    )

    def is_admin(self):
        return self.role == self.Role.ADMIN

    def is_doctor(self):
        return self.role == self.Role.DOCTOR


class DoctorProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='doctor_profile')
    specialization = models.CharField(max_length=100, blank=True)
    phone = models.CharField(max_length=50, blank=True)
    department = models.CharField(max_length=100, blank=True)

    def __str__(self):
        full_name = self.user.get_full_name()
        return f"Dr. {full_name or self.user.username}"


class Appointment(models.Model):
    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        CONFIRMED = 'CONFIRMED', 'Confirmed'
        CANCELLED = 'CANCELLED', 'Cancelled'

    class Source(models.TextChoices):
        WEB = 'WEB', 'Web'
        WHATSAPP = 'WHATSAPP', 'WhatsApp'

    patient_name = models.CharField(max_length=100)
    patient_phone = models.CharField(max_length=50)
    patient_email = models.EmailField(blank=True, null=True)
    doctor = models.ForeignKey(DoctorProfile, on_delete=models.CASCADE, related_name='appointments')
    date = models.DateField()
    time = models.TimeField()
    status = models.CharField(
        max_length=15,
        choices=Status.choices,
        default=Status.PENDING
    )
    source = models.CharField(
        max_length=15,
        choices=Source.choices,
        default=Source.WEB
    )
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.patient_name} - {self.doctor} ({self.date})"


@receiver(post_save, sender=User)
def create_or_save_doctor_profile(sender, instance, created, **kwargs):
    if instance.role == User.Role.DOCTOR:
        DoctorProfile.objects.get_or_create(user=instance)
        instance.doctor_profile.save()


class ChatState(models.Model):
    phone_number = models.CharField(max_length=50, unique=True)
    state = models.CharField(max_length=50, default='START')
    temp_name = models.CharField(max_length=100, blank=True, null=True)
    temp_doc_id = models.IntegerField(blank=True, null=True)
    temp_date = models.DateField(blank=True, null=True)
    history = models.TextField(default='[]')

    def __str__(self):
        return f"{self.phone_number} - {self.state}"

