"""Accounts with a mobile number or email address and a password: sign up, log in, forgotten password.

What a stranger must not be able to do here:
  * open an account on a mobile number that is already known, or on a staff number,
  * become staff: the admin panel needs a mobile number proven by OTP (views.is_staff), never a password,
  * find out through "forgot password" who has an account, or guess passwords and codes (all tries are counted).
Errors are short codes; the website has the texts in both languages (frontend: src/features/login/messages.js).
"""
import re
import secrets
from datetime import date, timedelta

from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import F
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_POST

from . import mails
from .models import Devotee, OtpCode
from .views import (OTP_MAX_ATTEMPTS, OTP_TTL_SECONDS, body, current_devotee, is_staff, is_staff_number, norm_mobile,
                    remember_password, sign_in, state_payload)

WRONG_PASSWORDS = 10         # for one account in 15 minutes
RESET_CODES_PER_HOUR = 3     # for one account
PASSWORD_LENGTH = 128        # longer ones would only keep the server busy
GENDERS = ('Male', 'Female', 'Other')
ID_PROOFS = ('Aadhaar', 'Voter ID', 'Passport')


def refuse(error, status=400, **more):
    return JsonResponse({'ok': False, 'error': error, **more}, status=status)


def find(login):
    """The account of a mobile number or an email address."""
    login = str(login or '').strip()
    if '@' in login:
        return Devotee.objects.filter(email=login.lower()).first()
    mobile = norm_mobile(login)
    return Devotee.objects.filter(mobile=mobile).first() if mobile else None


def password_problem(password, name='', mobile='', email=''):
    """'' or the reason why this password is too weak"""
    if not isinstance(password, str) or len(password) > PASSWORD_LENGTH:
        return 'password'
    try:
        validate_password(password, User(username=mobile, first_name=name, email=email))
    except ValidationError as e:
        return e.error_list[0].code
    return ''


# ---------------------------------------------------------------- counting wrong passwords
def _tries_key(devotee, login):
    # the same counter whether the mobile number or the email address was typed
    return f'login:{devotee.pk}' if devotee else f'login:{norm_mobile(login) or secrets.token_hex(4)}'


def right_password(devotee, password, login=''):
    """True, False or None (too many wrong ones)"""
    key = _tries_key(devotee, login)
    if cache.get(key, 0) >= WRONG_PASSWORDS:
        return None
    password = password if isinstance(password, str) and len(password) <= PASSWORD_LENGTH else ''
    if devotee and devotee.password and check_password(password, devotee.password):
        cache.delete(key)
        return True
    if not (devotee and devotee.password):
        make_password(password)  # takes as long as a real check, so the time says nothing about the account
    cache.set(key, cache.get(key, 0) + 1, 15 * 60)
    return False


# ---------------------------------------------------------------- sign up and log in
def new_ref_code():
    for _ in range(50):
        code = f'RKREF{1000 + secrets.randbelow(9000)}'
        if not Devotee.objects.filter(profile__refCode=code).exists():
            return code
    return ''


def optional_details(data):
    """Date of birth, gender and photo ID, as far as they are given and make sense. Raises ValueError(code)."""
    out = {}
    if data.get('dob'):
        try:
            born = date.fromisoformat(str(data['dob']))
        except ValueError:
            raise ValueError('dob')
        if not date(1900, 1, 1) <= born <= timezone.localdate():
            raise ValueError('dob')
        out['dob'] = born.isoformat()
    if data.get('gender') in GENDERS:
        out['gender'] = data['gender']
    if data.get('idProof') in ID_PROOFS:
        # only the last 4 characters are ever kept, whatever is sent
        last = re.sub(r'[^A-Z0-9]', '', str(data.get('idLast4') or '').upper())
        if len(last) != 4:
            raise ValueError('id')
        out.update(idProof=data['idProof'], idLast4=last)
    return out


@require_POST
def sign_up(request):
    data = body(request)
    name = ' '.join(str(data.get('name') or '').split())[:120]
    mobile, email = norm_mobile(data.get('mobile')), str(data.get('email') or '').strip().lower()
    if not name:
        return refuse('name')
    if not mobile:
        return refuse('mobile')
    if email and (len(email) > 254 or not mails.is_email(email)):
        return refuse('email')
    problem = password_problem(data.get('password'), name, mobile, email)
    if problem:
        return refuse(problem)
    try:
        details = optional_details(data)
    except ValueError as e:
        return refuse(str(e))
    if is_staff_number(Devotee(mobile=mobile)) or Devotee.objects.filter(mobile=mobile).exists():
        return refuse('mobile_taken', 409)
    if email and Devotee.objects.filter(email=email).exists():
        return refuse('email_taken', 409)
    profile = {'mobile': re.sub(r'[^\d+ ]', '', str(data['mobile'])).strip()[:20], 'refCode': new_ref_code(), **details}
    try:
        with transaction.atomic():
            devotee = Devotee.objects.create(mobile=mobile, name=name, email=email or None, profile=profile,
                                             password=make_password(data['password']))
    except IntegrityError:  # the same form sent twice at once
        return refuse('mobile_taken', 409)
    sign_in(request, devotee)
    return JsonResponse({'ok': True, 'state': state_payload(request)})


@require_POST
def log_in(request):
    data = body(request)
    login = str(data.get('login') or '')[:254]
    devotee = find(login)
    right = right_password(devotee, data.get('password'), login)
    if right is None:
        return refuse('wait', 429)
    if not right:
        return refuse('wrong')
    if is_staff(devotee):
        return refuse('staff', 403)  # the admin panel must not hang on a password
    sign_in(request, devotee, remember=data.get('remember') is not False)
    return JsonResponse({'ok': True, 'state': state_payload(request)})


# ---------------------------------------------------------------- forgotten password: a code by email
@require_POST
def forgot(request):
    """The answer is the same whether or not there is such an account."""
    if not mails.mails_on():
        return refuse('mail', 503)
    data = body(request)
    devotee = find(data.get('login'))
    if devotee and devotee.email and not is_staff(devotee):
        since = timezone.now() - timedelta(hours=1)
        codes = OtpCode.objects.filter(mobile=devotee.mobile, purpose=OtpCode.RESET)
        if codes.filter(created_at__gte=since).count() < RESET_CODES_PER_HOUR:
            code = f'{secrets.randbelow(1_000_000):06d}'
            codes.filter(used=False).update(used=True)  # only the newest one works
            OtpCode.objects.create(mobile=devotee.mobile, code=code, purpose=OtpCode.RESET)
            mails.password_code(devotee, code, 'ta' if data.get('lang') == 'ta' else 'en')
    return JsonResponse({'ok': True})


@require_POST
def reset(request):
    data = body(request)
    devotee = find(data.get('login'))
    if is_staff(devotee):
        devotee = None
    since = timezone.now() - timedelta(seconds=OTP_TTL_SECONDS)
    otp = devotee and OtpCode.objects.filter(mobile=devotee.mobile, purpose=OtpCode.RESET, used=False, created_at__gte=since).first()
    # counted before the code is compared, so that many tries at the same moment count too
    if not otp or not OtpCode.objects.filter(pk=otp.pk, attempts__lt=OTP_MAX_ATTEMPTS).update(attempts=F('attempts') + 1):
        return refuse('code')
    if not secrets.compare_digest(otp.code.encode(), str(data.get('code') or '').strip().encode()):
        return refuse('code')
    problem = password_problem(data.get('password'), devotee.name, devotee.mobile, devotee.email or '')
    if problem:
        OtpCode.objects.filter(pk=otp.pk).update(attempts=F('attempts') - 1)  # the code was right: it may be used again
        return refuse(problem)
    if not OtpCode.objects.filter(pk=otp.pk, used=False).update(used=True):
        return refuse('code')
    devotee.password = make_password(data['password'])
    devotee.save(update_fields=['password'])
    cache.delete(_tries_key(devotee, ''))
    sign_in(request, devotee)
    return JsonResponse({'ok': True, 'state': state_payload(request)})


# ---------------------------------------------------------------- My Account: change the password or the email address
@require_POST
def credentials(request):
    """{current, password} or {current, email}. `current` is needed once the account has a password."""
    devotee, data = current_devotee(request), body(request)
    if not devotee:
        return refuse('signed_out', 403)
    if is_staff(devotee):
        return refuse('staff', 403)
    if devotee.password:
        right = right_password(devotee, data.get('current'))
        if not right:
            return refuse('wait' if right is None else 'current', 429 if right is None else 400)
    if 'password' in data:
        problem = password_problem(data['password'], devotee.name, devotee.mobile, devotee.email or '')
        if problem:
            return refuse(problem)
        devotee.password = make_password(data['password'])
        devotee.save(update_fields=['password'])
        remember_password(request, devotee)  # signs out every other device
    else:
        email = str(data.get('email') or '').strip().lower()
        if len(email) > 254 or not mails.is_email(email):
            return refuse('email')
        if Devotee.objects.filter(email=email).exclude(pk=devotee.pk).exists():
            return refuse('email_taken', 409)
        devotee.email = email
        try:
            with transaction.atomic():
                devotee.save(update_fields=['email'])
        except IntegrityError:
            return refuse('email_taken', 409)
        OtpCode.objects.filter(mobile=devotee.mobile, purpose=OtpCode.RESET, used=False).update(used=True)  # sent to the old address
    return JsonResponse({'ok': True, 'state': state_payload(request)})
