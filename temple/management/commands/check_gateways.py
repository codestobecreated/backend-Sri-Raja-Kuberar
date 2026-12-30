from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from temple import gateways


class Command(BaseCommand):
    help = 'Checks the Razorpay and Shiprocket keys in .env. Only reads: no payment, order or courier is made, and no key is shown.'

    def handle(self, *args, **opts):
        self.problems = 0
        self.razorpay()
        self.shiprocket()
        if self.problems:
            raise CommandError(f'{self.problems} thing(s) to correct in .env. Restart the backend afterwards.')
        self.stdout.write('Everything that is set works. Restart the backend if you have just changed .env.')

    def good(self, text):
        self.stdout.write(f'  OK       {text}')

    def note(self, text):
        self.stdout.write(f'  NOTE     {text}')

    def bad(self, text):
        self.problems += 1
        self.stdout.write(f'  PROBLEM  {text}')

    def razorpay(self):
        self.stdout.write('Razorpay (online payment)')
        key, secret = settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET
        if not key and not secret:
            return self.note('Off: RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET are empty.')
        if not key or not secret:
            return self.bad('Only one of RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET is set.')
        if not key.startswith(('rzp_test_', 'rzp_live_')):
            return self.bad('RAZORPAY_KEY_ID should begin with rzp_test_ or rzp_live_.')
        try:
            gateways.check_razorpay()
        except gateways.GatewayError as e:
            return self.bad(f'Razorpay says: {e}')
        self.good('The LIVE keys work: devotees pay real money.' if key.startswith('rzp_live_') else 'The TEST keys work: no real money is taken.')
        if settings.RAZORPAY_WEBHOOK_SECRET:
            self.good('RAZORPAY_WEBHOOK_SECRET is set. It must be the same text as in the Razorpay dashboard.')
        else:
            self.note('RAZORPAY_WEBHOOK_SECRET is empty: needed on the live site, for devotees who close the page right after paying.')

    def shiprocket(self):
        self.stdout.write('Shiprocket (courier)')
        email, password = settings.SHIPROCKET_EMAIL, settings.SHIPROCKET_PASSWORD
        if not email and not password:
            return self.note('Off: SHIPROCKET_EMAIL and SHIPROCKET_PASSWORD are empty.')
        if not email or not password:
            return self.bad('Only one of SHIPROCKET_EMAIL and SHIPROCKET_PASSWORD is set.')
        try:
            places = gateways.pickup_locations()
            self.good('The login works.')
            if settings.SHIPROCKET_PICKUP in places:
                self.good(f'Parcels are collected from "{settings.SHIPROCKET_PICKUP}".')
            else:
                self.bad(f'SHIPROCKET_PICKUP is "{settings.SHIPROCKET_PICKUP}", but Shiprocket has: {", ".join(places) or "no pickup address yet"}.')
            balance = gateways.wallet_balance()
            (self.good if balance > 0 else self.note)(f'Wallet: Rs {balance:.2f}. {"" if balance > 0 else "Recharge it before booking a courier."}'.strip())
        except gateways.GatewayError as e:
            return self.bad(f'Shiprocket says: {e}')
        if settings.SHIPROCKET_WEBHOOK_TOKEN:
            self.good('SHIPROCKET_WEBHOOK_TOKEN is set. It must be the same text as in Shiprocket.')
        else:
            self.note('SHIPROCKET_WEBHOOK_TOKEN is empty: staff mark parcels as shipped and delivered by hand.')
