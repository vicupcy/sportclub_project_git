from django.core.management.base import BaseCommand

from memberships.services import expire_memberships


class Command(BaseCommand):
    help = 'Переводит просроченные абонементы в статус «Истёк» (запускать по cron раз в сутки).'

    def handle(self, *args, **options):
        n = expire_memberships()
        self.stdout.write(self.style.SUCCESS(f'Обновлено абонементов: {n}'))
