"""Accounts with a password. Every devotee so far signed in with an OTP, so their mobile numbers are verified."""
from django.db import migrations, models


def verified(apps, schema_editor):
    apps.get_model('temple', 'Devotee').objects.update(mobile_verified=True)


class Migration(migrations.Migration):
    dependencies = [('temple', '0026_faq_tracking')]
    operations = [
        migrations.AddField('devotee', 'email', models.EmailField(blank=True, help_text='Lower case. For logging in and for a forgotten password', max_length=254, null=True, unique=True)),
        migrations.AddField('devotee', 'password', models.CharField(blank=True, editable=False, max_length=128)),
        migrations.AddField('devotee', 'mobile_verified', models.BooleanField(default=False, help_text='Set when the devotee signs in with an OTP. Staff rights need it')),
        migrations.AddField('otpcode', 'purpose', models.CharField(choices=[('login', 'Login'), ('reset', 'New password')], default='login', max_length=10)),
        migrations.RunPython(verified, migrations.RunPython.noop),
    ]
