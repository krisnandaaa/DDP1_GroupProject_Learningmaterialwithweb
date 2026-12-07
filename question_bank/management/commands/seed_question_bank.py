from django.core.management.base import BaseCommand
from question_bank.seed_service import seed_pacil_question_bank


class Command(BaseCommand):
    help = 'Seed Fasilkom UI Question Bank courses, Drive exam collections, and extracted questions.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--force',
            action='store_true',
            help='Check all collections and insert any missing items.',
        )

    def handle(self, *args, **options):
        stats = seed_pacil_question_bank(force=options['force'])
        self.stdout.write(
            self.style.SUCCESS(
                f"Seed complete: +{stats['courses']} courses, "
                f"+{stats['collections']} collections, "
                f"+{stats['questions']} questions."
            )
        )
