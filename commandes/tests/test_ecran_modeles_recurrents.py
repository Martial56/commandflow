"""Commandes récurrentes dans la fiche client (lot B10, maquette 18) : carte « Récurrence »,
bloc, ajout, modification (produit retiré), désactivation ; Commercial en lecture seule."""

import datetime
import html
import re

import pytest
from django.urls import reverse

from catalogue.tests.factories import ProduitFactory
from clients.tests.factories import AdresseFactory
from commandes import services
from commandes.models import LigneModeleRecurrent, ModeleRecurrent
from comptes.models import Role
from comptes.tests.factories import UtilisateurFactory
from entreprises.tests.factories import EntrepriseFactory
from noyau.contexte import activer_entreprise, activer_utilisateur

pytestmark = pytest.mark.django_db
R = Role


@pytest.fixture(autouse=True)
def sans_2fa_obligatoire(settings):
    settings.MIDDLEWARE = [
        m for m in settings.MIDDLEWARE if "DoubleAuthentificationObligatoire" not in m
    ]


@pytest.fixture
def entreprise():
    return EntrepriseFactory()


@pytest.fixture
def produits(entreprise):
    return {
        "baguette": ProduitFactory(entreprise=entreprise, nom="Baguette"),
        "croissant": ProduitFactory(entreprise=entreprise, nom="Croissant"),
    }


@pytest.fixture
def adresse(entreprise):
    return AdresseFactory(
        client__entreprise=entreprise, client__nom="Le Baobab", libelle="Cuisine", par_defaut=True
    )


@pytest.fixture
def gestionnaire(client, entreprise):
    personne = UtilisateurFactory(entreprise=entreprise, roles=[R.GESTIONNAIRE])
    client.force_login(personne)
    return personne


def fiche(adresse):
    return reverse("client_detail", args=[adresse.client.pk])


def texte(reponse):
    contenu = html.unescape(reponse.content.decode())
    return " ".join(re.sub(r"<[^>]+>", " ", contenu).split())


def modele_existant(entreprise, adresse, produits, auteur):
    with activer_entreprise(entreprise), activer_utilisateur(auteur):
        return services.creer_modele_recurrent(
            client=adresse.client,
            adresse=adresse,
            jours_semaine=[0, 1, 2, 3, 4, 5],
            creneau="06h–08h",
            date_debut=datetime.date(2026, 10, 1),
            lignes=[(produits["baguette"], 120), (produits["croissant"], 60)],
        )


def poste(prefixe, adresse, jours=(0, 2, 4), lignes=(), **valeurs):
    donnees = {
        f"{prefixe}-jours_semaine": [str(j) for j in jours],
        f"{prefixe}-creneau": "06h–08h",
        f"{prefixe}-adresse": str(adresse.pk),
        f"{prefixe}-date_debut": "2026-12-01",
        f"{prefixe}-date_fin": "",
    }
    for index, (produit, quantite) in enumerate(lignes):
        donnees[f"produit_{index}"] = str(produit.pk)
        donnees[f"quantite_{index}"] = str(quantite)
    donnees.update(valeurs)
    return donnees


def test_fiche_sans_commande_recurrente(client, gestionnaire, adresse):
    page = texte(client.get(fiche(adresse)))
    assert "Récurrence Aucune" in page
    assert "Commandes récurrentes" in page and "Aucune commande récurrente." in page
    assert "+ Ajouter une commande récurrente" in page


def test_fiche_avec_son_modele(client, entreprise, gestionnaire, adresse, produits):
    modele_existant(entreprise, adresse, produits, gestionnaire)
    page = texte(client.get(fiche(adresse)))
    assert "Récurrence Lun → sam 06h–08h · 1 commande récurrente active" in page
    assert "Lun, mar, mer, jeu, ven, sam · 06h–08h" in page
    assert "Cuisine" in page and "depuis le 01/10/2026, sans fin" in page
    assert "Baguette 120" in page and "Croissant 60" in page
    assert "Modifier la commande récurrente" in page and "Désactiver" in page


def test_commercial_en_lecture_seule(client, entreprise, adresse, produits, gestionnaire):
    modele = modele_existant(entreprise, adresse, produits, gestionnaire)
    client.force_login(UtilisateurFactory(entreprise=entreprise, roles=[R.COMMERCIAL]))
    page = texte(client.get(fiche(adresse)))
    assert "Lun, mar, mer, jeu, ven, sam · 06h–08h" in page and "Baguette 120" in page
    for absent in ("+ Ajouter une commande récurrente", "Modifier la commande", "Désactiver"):
        assert absent not in page
    assert client.post(reverse("client_recurrente_desactiver", args=[modele.pk])).status_code == 403
    reponse = client.post(
        reverse("client_recurrente_ajouter", args=[adresse.client.pk]),
        poste("nouveau-modele", adresse, lignes=[(produits["baguette"], 10)]),
    )
    assert reponse.status_code == 403
    assert ModeleRecurrent.toutes_entreprises.count() == 1


def test_ajout_depuis_la_fiche(client, gestionnaire, adresse, produits):
    reponse = client.post(
        reverse("client_recurrente_ajouter", args=[adresse.client.pk]),
        poste("nouveau-modele", adresse, lignes=[(produits["baguette"], 40)]),
    )
    assert reponse.status_code == 302 and reponse.url.endswith("#s-recurrentes")
    modele = ModeleRecurrent.toutes_entreprises.get()
    assert (modele.jours_semaine, modele.creneau, modele.date_debut) == (
        [0, 2, 4],
        "06h–08h",
        datetime.date(2026, 12, 1),
    )
    assert modele.cree_par == gestionnaire
    page = texte(client.get(reponse.url))
    assert "Commande récurrente ajoutée." in page and "Lun, mer, ven · 06h–08h" in page


def test_ajout_refuse_garde_le_formulaire_ouvert(client, gestionnaire, adresse, produits):
    reponse = client.post(
        reverse("client_recurrente_ajouter", args=[adresse.client.pk]),
        poste(
            "nouveau-modele",
            adresse,
            jours=(),
            lignes=[(produits["baguette"], "2,5")],
        ),
    )
    assert reponse.status_code == 400
    page = texte(reponse)
    assert "Cocher au moins un jour de livraison." in page
    assert "Quantité entière et positive attendue." in page
    assert re.search(r"<details[^>]*open", reponse.content.decode())
    assert not ModeleRecurrent.toutes_entreprises.exists()


def test_ajout_sans_produit_refuse(client, gestionnaire, adresse):
    reponse = client.post(
        reverse("client_recurrente_ajouter", args=[adresse.client.pk]),
        poste("nouveau-modele", adresse),
    )
    assert reponse.status_code == 400
    assert "Ajouter au moins un produit." in texte(reponse)


def test_modification_retire_et_ajoute(client, entreprise, gestionnaire, adresse, produits):
    modele = modele_existant(entreprise, adresse, produits, gestionnaire)
    nouveau = ProduitFactory(entreprise=entreprise, nom="Pain au chocolat")
    donnees = poste(
        f"modele-{modele.pk}",
        adresse,
        jours=(5,),
        lignes=[(produits["baguette"], 100), (produits["croissant"], 60)],
        retirer_1="1",  # croissant retiré
        produit_1000=str(nouveau.pk),  # ligne ajoutée par « + Une ligne de plus »
        quantite_1000="30",
    )
    reponse = client.post(reverse("client_recurrente_modifier", args=[modele.pk]), donnees)
    assert reponse.status_code == 302
    lignes = {
        ligne.produit.nom: (ligne.quantite, ligne.actif)
        for ligne in LigneModeleRecurrent.toutes_entreprises.filter(modele=modele)
    }
    assert lignes == {
        "Baguette": (100, True),
        "Croissant": (60, False),
        "Pain au chocolat": (30, True),
    }
    page = texte(client.get(reponse.url))
    assert "prochaines générations" in page
    assert "Sam · 06h–08h" in page and "Croissant · retiré" in page


def test_desactivation_et_reactivation(client, entreprise, gestionnaire, adresse, produits):
    modele = modele_existant(entreprise, adresse, produits, gestionnaire)
    client.post(reverse("client_recurrente_desactiver", args=[modele.pk]))
    page = texte(client.get(fiche(adresse)))
    assert "Récurrence Aucune" in page and "Désactivée" in page and "Réactiver" in page
    client.post(reverse("client_recurrente_reactiver", args=[modele.pk]))
    modele.refresh_from_db()
    assert modele.actif


def test_modele_d_une_autre_entreprise_introuvable(client, gestionnaire, produits):
    autre = EntrepriseFactory()
    adresse = AdresseFactory(client__entreprise=autre, par_defaut=True)
    auteur = UtilisateurFactory(entreprise=autre, roles=[R.GESTIONNAIRE])
    leurs = {
        "baguette": ProduitFactory(entreprise=autre),
        "croissant": ProduitFactory(entreprise=autre),
    }
    modele = modele_existant(autre, adresse, leurs, auteur)
    assert client.post(reverse("client_recurrente_desactiver", args=[modele.pk])).status_code == 404
    assert client.get(fiche(adresse)).status_code == 404
