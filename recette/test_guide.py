"""Écrans du guide d'utilisation que les autres scénarios ne visitent pas : connexion,
code de vérification, tableau de bord, liste des commandes, fiche et création d'un client,
notifications, paiements et créances. Vérifie aussi que chacun s'ouvre sans erreur.

Les données de départ reprennent celles de la recette (`pretes`, `en_route`) : deux
commandes livrées en route, auxquelles s'ajoutent des commandes à confirmer."""

# Fixtures reprises de la recette du chargement et des livraisons.
# ruff: noqa: F811

import pytest
from django.urls import reverse
from playwright.sync_api import expect

from clients.tests.factories import AdresseFactory
from commandes import services as commandes
from commandes.models import Canal, Commande
from comptes.models import Role
from noyau.contexte import activer_entreprise, activer_utilisateur
from recette.conftest import ECRAN_BUREAU, MOT_DE_PASSE
from recette.test_chargement import acteurs, demain, pretes  # noqa: F401
from recette.test_livraison import en_route  # noqa: F401

pytestmark = pytest.mark.recette


@pytest.fixture
def journee(entreprise, acteurs, pretes, en_route):
    """Une tournée en route et trois commandes du lendemain à confirmer."""
    with activer_entreprise(entreprise), activer_utilisateur(acteurs["fatou"]):
        produits = {ligne.produit for ligne in pretes[0].lignes.all()}
        for nom, commune in (
            ("Hôtel Ivoire Lagune", "Cocody"),
            ("Café Le Plateau", "Plateau"),
            ("Traiteur Saveurs d'Akwaba", "Yopougon"),
        ):
            adresse = AdresseFactory(
                client__entreprise=entreprise, client__nom=nom, commune=commune, par_defaut=True
            )
            commande = commandes.creer_commande(
                client=adresse.client,
                lignes=[(produit, 50) for produit in produits],
                canal=Canal.WHATSAPP,
                date_livraison=demain(),
                creneau="06h–08h",
            )
            commandes.soumettre_commande(commande)
    return en_route


def test_connexion_et_code_de_verification(browser, playwright, live_server, personne, capture):
    bureau = browser.new_context(**ECRAN_BUREAU, base_url=live_server.url, locale="fr-FR")
    page = bureau.new_page()
    page.goto(reverse("account_login"))
    expect(page.get_by_role("button", name="Se connecter")).to_be_visible()
    capture(page, "connexion")

    telephone = browser.new_context(
        **playwright.devices["Pixel 7"], base_url=live_server.url, locale="fr-FR"
    )
    mobile = telephone.new_page()
    mobile.goto(reverse("account_login"))
    expect(mobile.get_by_role("button", name="Se connecter")).to_be_visible()
    capture(mobile, "connexion-telephone")

    # Direction : après le mot de passe, le code de l'application d'authentification.
    direction = personne(Role.DIRECTION, first_name="Ibrahim", last_name="T.")
    page.get_by_label("Téléphone ou e-mail").fill(str(direction.telephone))
    page.get_by_label("Mot de passe").fill(MOT_DE_PASSE)
    page.get_by_role("button", name="Se connecter").click()
    page.wait_for_url(f"**{reverse('mfa_authenticate')}")
    capture(page, "code-de-verification")
    bureau.close()
    telephone.close()


def test_ecrans_du_bureau(ouvrir, personne, entreprise, acteurs, journee, capture):
    aminata = ouvrir(acteurs["aminata"])
    aminata.goto(f"{reverse('ecran_tableau_de_bord')}?date={demain().isoformat()}")
    expect(aminata.get_by_role("heading", level=1)).to_be_visible()
    capture(aminata, "tableau-de-bord", pleine_page=True)

    aminata.goto(reverse("ecran_commandes"))
    expect(aminata.get_by_text("Hôtel Ivoire Lagune").first).to_be_visible()
    capture(aminata, "commandes-liste", pleine_page=True)

    client = Commande.toutes_entreprises.filter(entreprise=entreprise).first().client
    aminata.goto(reverse("client_detail", args=[client.pk]))
    expect(aminata.get_by_role("heading", name=client.nom)).to_be_visible()
    capture(aminata, "client-fiche", pleine_page=True)

    aminata.goto(reverse("client_nouveau"))
    expect(aminata.get_by_role("button").last).to_be_visible()
    capture(aminata, "client-nouveau", pleine_page=True)

    aminata.goto(reverse("notifications"))
    expect(aminata.get_by_role("heading", name="Notifications")).to_be_visible()
    capture(aminata, "notifications", pleine_page=True)

    serge = ouvrir(personne(Role.COMPTABILITE, first_name="Serge", last_name="A."))
    serge.goto(reverse("ecran_paiements"))
    expect(serge.get_by_role("heading", level=1)).to_be_visible()
    capture(serge, "paiements", pleine_page=True)
