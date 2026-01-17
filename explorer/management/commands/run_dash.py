from django.core.management.base import BaseCommand

from explorer.dash_app import create_dash_app


class Command(BaseCommand):
    help = "Run the Dash UI for SQL Explorer."

    def add_arguments(self, parser):
        parser.add_argument("--host", default="127.0.0.1")
        parser.add_argument("--port", default=8050, type=int)
        parser.add_argument("--debug", action="store_true")
        parser.add_argument("--reload", action="store_true")

    def handle(self, *args, **options):
        app = create_dash_app()
        app.run(
            host=options["host"],
            port=options["port"],
            debug=options["debug"],
            use_reloader=options["reload"],
        )
