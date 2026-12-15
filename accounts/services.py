import secrets
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, make_password
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from .models import EmailOTP


def send_registration_otp(user, mailer=None):
    """Issue the existing ten-minute registration challenge and deliver it."""
    EmailOTP.objects.filter(
        user=user,
        purpose=EmailOTP.Purpose.REGISTRATION,
        is_used=False,
    ).update(is_used=True)
    code = f'{secrets.randbelow(900000) + 100000}'
    EmailOTP.objects.create(
        user=user,
        code='',
        code_hash=make_password(code),
        purpose=EmailOTP.Purpose.REGISTRATION,
        expires_at=timezone.now() + timedelta(minutes=10),
    )
    (mailer or send_mail)(
        'HireConnect email verification OTP',
        f'Your HireConnect verification OTP is {code}. It expires in 10 minutes.',
        None,
        [user.email],
        fail_silently=False,
    )


@transaction.atomic
def verify_registration_otp(user, code):
    """Consume a valid registration OTP and activate the email-verified account."""
    otp = EmailOTP.objects.select_for_update().filter(
        user=user,
        purpose=EmailOTP.Purpose.REGISTRATION,
        is_used=False,
        expires_at__gt=timezone.now(),
    ).first()
    if not otp or otp.failed_attempts >= 5:
        return False
    if not otp.code_hash or not check_password(str(code), otp.code_hash):
        otp.failed_attempts += 1
        if otp.failed_attempts >= 5:
            otp.is_used = True
        otp.save(update_fields=['failed_attempts', 'is_used'])
        return False

    otp.is_used = True
    otp.save(update_fields=['is_used'])
    user.is_email_verified = True
    user.is_active = True
    user.save(update_fields=['is_email_verified', 'is_active', 'updated_at'])
    return True
