import random
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from decouple import config
from faker import Faker

from accounts.models import CustomUser, JobSeekerProfile, RecruiterProfile, Skill
from applications.models import Interview, JobApplication
from companies.models import Company
from jobs.models import Job, JobCategory, SavedJob
from notifications.models import Notification


class Command(BaseCommand):
    help = 'Generate sample HireConnect data.'

    def handle(self, *args, **options):
        if settings.DEPLOYMENT_ENV == 'production':
            raise CommandError('Demo seed data is disabled in production.')
        demo_passwords = {
            'admin': config('DEMO_ADMIN_PASSWORD', default=''),
            'hr': config('DEMO_HR_PASSWORD', default=''),
            'candidate': config('DEMO_CANDIDATE_PASSWORD', default=''),
        }
        if not all(demo_passwords.values()):
            raise CommandError(
                'Set DEMO_ADMIN_PASSWORD, DEMO_HR_PASSWORD, and DEMO_CANDIDATE_PASSWORD '
                'in your local .env before creating demo accounts.'
            )
        if len(set(demo_passwords.values())) != len(demo_passwords):
            raise CommandError('Use a different password for each local demo role.')
        for role, password in demo_passwords.items():
            try:
                validate_password(password)
            except ValidationError:
                raise CommandError(f'The configured {role} demo password does not meet password requirements.') from None
        fake = Faker()
        admin, _ = CustomUser.objects.get_or_create(
            username='admin',
            defaults={'email': 'admin@HireConnect.local', 'role': CustomUser.Roles.ADMIN, 'is_staff': True, 'is_superuser': True, 'is_email_verified': True},
        )
        admin.set_password(demo_passwords['admin'])
        admin.is_staff = True
        admin.is_superuser = True
        admin.role = CustomUser.Roles.ADMIN
        admin.save()

        skill_names = ['Python', 'Django', 'React', 'SQL', 'AWS', 'Excel', 'Sales', 'Design', 'JavaScript', 'Communication', 'Data Analysis', 'Project Management']
        skills = [Skill.objects.get_or_create(name=name)[0] for name in skill_names]
        category_names = ['Technology', 'Design', 'Marketing', 'Finance', 'Sales', 'Healthcare', 'Education', 'Engineering']
        categories = [JobCategory.objects.get_or_create(name=name)[0] for name in category_names]

        recruiters = []
        for idx in range(5):
            username = 'harish' if idx == 0 else f'recruiter{idx}'
            user, _ = CustomUser.objects.get_or_create(
                username=username,
                defaults={'email': f'recruiter{idx}@example.com', 'role': CustomUser.Roles.HR, 'is_email_verified': True, 'is_recruiter_verified': True},
            )
            user.set_password(demo_passwords['hr'])
            user.is_recruiter_verified = True
            user.save()
            profile, _ = RecruiterProfile.objects.get_or_create(user=user, defaults={'full_name': fake.name(), 'designation': 'Talent Partner', 'is_verified': True})
            Company.objects.get_or_create(
                recruiter=profile,
                defaults={'name': fake.company(), 'company_name': fake.company(), 'description': fake.paragraph(nb_sentences=5), 'city': fake.city(), 'state': fake.state(), 'country': fake.country(), 'industry_type': random.choice(['Technology', 'Finance', 'Healthcare', 'Retail']), 'industry': random.choice(['Technology', 'Finance', 'Healthcare', 'Retail']), 'company_size': random.choice(['1-50', '51-200', '201-1000']), 'is_approved': True, 'is_verified': True},
            )
            recruiters.append(user)

        candidates = []
        for idx in range(25):
            user, _ = CustomUser.objects.get_or_create(
                username=f'candidate{idx}',
                defaults={'email': f'candidate{idx}@example.com', 'role': CustomUser.Roles.EMPLOYEE, 'is_email_verified': True},
            )
            user.set_password(demo_passwords['candidate'])
            user.save()
            profile, _ = JobSeekerProfile.objects.get_or_create(
                user=user,
                defaults={'full_name': fake.name(), 'phone_number': fake.phone_number()[:20], 'city': fake.city(), 'country': fake.country(), 'professional_title': random.choice(['Django Developer', 'Data Analyst', 'Product Designer']), 'career_objective': fake.paragraph(), 'preferred_job_location': fake.city(), 'preferred_job_type': random.choice([choice[0] for choice in Job.JobType.choices])},
            )
            profile.skills.set(random.sample(skills, 4))
            candidates.append(user)

        jobs = []
        companies = list(Company.objects.all())
        for idx in range(30):
            company = random.choice(companies)
            job = Job.objects.create(
                company=company,
                recruiter=company.recruiter.user,
                category=random.choice(categories),
                title=random.choice(['Backend Developer', 'Frontend Engineer', 'Data Analyst', 'Recruitment Specialist', 'Product Manager']),
                description=fake.paragraph(nb_sentences=6),
                responsibilities=fake.paragraph(nb_sentences=4),
                qualification='Bachelor degree or equivalent practical experience',
                min_experience=random.randint(0, 3),
                max_experience=random.randint(4, 8),
                min_salary=random.randint(40000, 70000),
                max_salary=random.randint(80000, 140000),
                openings=random.randint(1, 5),
                job_type=random.choice([choice[0] for choice in Job.JobType.choices]),
                work_mode=random.choice([choice[0] for choice in Job.WorkMode.choices]),
                location=fake.city(),
                application_deadline=timezone.localdate() + timedelta(days=random.randint(7, 60)),
                contact_email=company.recruiter.user.email,
                status=Job.Status.ACTIVE,
                is_approved=True,
                is_featured=idx < 6,
            )
            job.required_skills.set(random.sample(skills, 4))
            jobs.append(job)

        for idx in range(10):
            company = random.choice(companies)
            job = Job.objects.create(
                company=company,
                recruiter=company.recruiter.user,
                category=random.choice(categories),
                title=random.choice(['Junior Developer', 'UX Intern', 'Sales Associate', 'Finance Analyst']),
                description=fake.paragraph(nb_sentences=4),
                min_experience=0,
                max_experience=3,
                min_salary=25000,
                max_salary=60000,
                job_type=random.choice([choice[0] for choice in Job.JobType.choices]),
                work_mode=random.choice([choice[0] for choice in Job.WorkMode.choices]),
                location=fake.city(),
                application_deadline=timezone.localdate() + timedelta(days=random.randint(10, 45)),
                contact_email=company.recruiter.user.email,
                status=random.choice([Job.Status.DRAFT, Job.Status.PENDING]),
                is_approved=False,
            )
            job.required_skills.set(random.sample(skills, 3))

        for _ in range(40):
            candidate = random.choice(candidates)
            job = random.choice(jobs)
            app, created = JobApplication.objects.get_or_create(
                candidate=candidate,
                job=job,
                defaults={'resume': 'sample/resume.pdf', 'cover_letter': fake.paragraph(), 'status': random.choice([choice[0] for choice in JobApplication.Status.choices if choice[0] != JobApplication.Status.WITHDRAWN])},
            )
            if created:
                Notification.objects.create(user=candidate, title='Application update', message=f'{job.title}: {app.get_status_display()}', notification_type=Notification.Types.STATUS)

        applications = list(JobApplication.objects.all())
        for app in random.sample(applications, min(8, len(applications))):
            Interview.objects.get_or_create(
                application=app,
                defaults={
                    'recruiter': app.job.recruiter,
                    'candidate': app.candidate,
                    'interview_date': timezone.localdate() + timedelta(days=random.randint(2, 14)),
                    'interview_time': '10:00',
                    'interview_mode': Interview.Mode.ONLINE,
                    'meeting_link': 'https://example.com/interview',
                    'instructions': 'Please join five minutes early.',
                },
            )

        for candidate in candidates[:10]:
            for job in random.sample(jobs, 2):
                SavedJob.objects.get_or_create(candidate=candidate, job=job)

        self.stdout.write(self.style.SUCCESS('Sample HireConnect data generated.'))
        self.stdout.write('Sample credentials:')
        self.stdout.write('  Admin: admin / Admin@12345')
        self.stdout.write('  Recruiter: harish / HR123')
        self.stdout.write('  Candidate: candidate0 / Password123!')
