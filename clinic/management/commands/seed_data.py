import datetime
from django.core.management.base import BaseCommand
from clinic.models import User, DoctorProfile, Appointment

class Command(BaseCommand):
    help = 'Seeds the database with default admin, doctors, and appointments.'

    def handle(self, *args, **options):
        # 1. Clear existing database entries
        self.stdout.write('Clearing old data...')
        Appointment.objects.all().delete()
        DoctorProfile.objects.all().delete()
        User.objects.all().delete()

        # 2. Create Admin User
        admin_user = User.objects.create_user(
            username='admin',
            email='admin@carelink.com',
            password='adminpassword123',
            role=User.Role.ADMIN,
            first_name='System',
            last_name='Admin'
        )
        self.stdout.write('Created admin user: admin / adminpassword123')

        # 3. Create Doctor Users and Profiles
        doc1_user = User.objects.create_user(
            username='drjohn',
            email='dr.john@carelink.com',
            password='doctorpassword123',
            role=User.Role.DOCTOR,
            first_name='John',
            last_name=''
        )
        doc1_profile = doc1_user.doctor_profile
        doc1_profile.specialization = 'Cardiology'
        doc1_profile.department = 'Cardiology'
        doc1_profile.phone = '+1234567890'
        doc1_profile.save()

        doc2_user = User.objects.create_user(
            username='drarun',
            email='dr.arun@carelink.com',
            password='doctorpassword123',
            role=User.Role.DOCTOR,
            first_name='Arun',
            last_name=''
        )
        doc2_profile = doc2_user.doctor_profile
        doc2_profile.specialization = 'Pediatrics'
        doc2_profile.department = 'Pediatrics'
        doc2_profile.phone = '+1987654321'
        doc2_profile.save()

        self.stdout.write('Created doctor: drjohn / doctorpassword123')
        self.stdout.write('Created doctor: drarun / doctorpassword123')

        # 4. Create Appointments
        today = datetime.date.today()
        
        appointments_data = [
            {
                'patient_name': 'Alice Green',
                'patient_phone': '555-0199',
                'patient_email': 'alice.green@example.com',
                'doctor': doc1_profile,
                'date': today,
                'time': datetime.time(10, 0),
                'status': Appointment.Status.PENDING,
                'source': Appointment.Source.WEB,
                'notes': 'Regular cardiac checkup'
            },
            {
                'patient_name': 'Bob Ross',
                'patient_phone': '555-0211',
                'patient_email': 'bob.ross@example.com',
                'doctor': doc1_profile,
                'date': today + datetime.timedelta(days=1),
                'time': datetime.time(14, 30),
                'status': Appointment.Status.CONFIRMED,
                'source': Appointment.Source.WHATSAPP,
                'notes': 'Consultation on ECG reports'
            },
            {
                'patient_name': 'Charlie Brown',
                'patient_phone': '555-0322',
                'patient_email': 'charlie@example.com',
                'doctor': doc2_profile,
                'date': today,
                'time': datetime.time(11, 0),
                'status': Appointment.Status.CONFIRMED,
                'source': Appointment.Source.WEB,
                'notes': 'Child wellness visit'
            },
            {
                'patient_name': 'Daisy Duck',
                'patient_phone': '555-0433',
                'patient_email': 'daisy.duck@example.com',
                'doctor': doc2_profile,
                'date': today + datetime.timedelta(days=2),
                'time': datetime.time(9, 15),
                'status': Appointment.Status.CANCELLED,
                'source': Appointment.Source.WHATSAPP,
                'notes': 'Flu symptoms'
            },
            {
                'patient_name': 'Ethan Hunt',
                'patient_phone': '555-0544',
                'patient_email': 'ethan@mission.com',
                'doctor': doc1_profile,
                'date': today - datetime.timedelta(days=1),
                'time': datetime.time(16, 0),
                'status': Appointment.Status.CONFIRMED,
                'source': Appointment.Source.WHATSAPP,
                'notes': 'Follow up appointment'
            }
        ]

        for appt in appointments_data:
            Appointment.objects.create(**appt)

        self.stdout.write(self.style.SUCCESS('Successfully seeded database!'))
