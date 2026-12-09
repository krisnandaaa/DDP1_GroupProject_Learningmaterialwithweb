from django.core.management.base import BaseCommand
from accounts.bootstrap import ensure_admin_from_env


class Command(BaseCommand):
    help = 'Create or promote an admin user from DJANGO_ADMIN_* / DJANGO_SUPERUSER_* environment variables.'

    def handle(self, *args, **options):
        if ensure_admin_from_env():
            self.stdout.write(self.style.SUCCESS('Administrator account ensured from environment variables.'))
        else:
            self.stdout.write('Skipped: DJANGO_ADMIN_USERNAME/EMAIL/PASSWORD environment variables not set.')
