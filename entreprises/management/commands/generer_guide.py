"""Guide d'utilisation en PDF : python manage.py generer_guide [--sans-captures]

1. Captures : la recette (`pytest -m recette`) est jouée dans Chromium sur une base de
   test isolée, avec GUIDE_CAPTURES ; chaque scénario enregistre ses écrans dans
   docs/guide/captures/ (fixture `capture` de recette/conftest.py). La base de
   développement n'est pas touchée.
2. PDF : docs/guide/guide.html (texte) et guide.css (mise en page) sont rendus par
   WeasyPrint dans docs/guide-utilisation.pdf.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import formats, timezone

DOSSIER = Path(settings.BASE_DIR) / "docs" / "guide"
CAPTURES = DOSSIER / "captures"
SORTIE = Path(settings.BASE_DIR) / "docs" / "guide-utilisation.pdf"


class Command(BaseCommand):
    help = "Génère le guide d'utilisation (captures dans Chromium, puis PDF)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--sans-captures",
            action="store_true",
            help="Reprend les captures déjà présentes et ne refait que le PDF.",
        )

    def handle(self, *args, sans_captures=False, **options):
        if not sans_captures:
            self._captures()
        html = (DOSSIER / "guide.html").read_text(encoding="utf-8")
        manquantes = sorted(
            nom
            for nom in set(re.findall(r'src="captures/([^"]+)"', html))
            if not (CAPTURES / nom).exists()
        )
        if manquantes:
            raise CommandError(f"Captures manquantes : {', '.join(manquantes)}")
        date = formats.date_format(timezone.localdate(), "j F Y")
        html = html.replace("{{ date }}", date)

        from weasyprint import HTML

        HTML(string=html, base_url=str(DOSSIER)).write_pdf(SORTIE)
        self.stdout.write(
            self.style.SUCCESS(f"Guide écrit : {SORTIE.relative_to(settings.BASE_DIR)}")
        )

    def _captures(self):
        self.stdout.write("Captures : recette jouée dans Chromium (quelques minutes)…")
        environnement = {**os.environ, "GUIDE_CAPTURES": str(CAPTURES)}
        resultat = subprocess.run(
            # Réglages de test (base isolée), pas ceux de manage.py (développement).
            [sys.executable, "-m", "pytest", "--ds=config.settings.test", "-m", "recette", "-q"],
            cwd=settings.BASE_DIR,
            env=environnement,
            check=False,
        )
        if resultat.returncode != 0:
            raise CommandError("La recette a échoué : captures incomplètes, guide non généré.")
