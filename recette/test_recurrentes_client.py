"""Recette du lot B10 (maquette 18) : la gestionnaire crée une commande récurrente depuis la
fiche du client ; la génération du soir produit la commande à confirmer dans l'écran
Récurrentes ; elle retire un produit, puis désactive le modèle. Le Commercial voit le bloc
sans pouvoir le modifier."""

# Fixtures reprises de la recette des commandes (pytest les injecte par leur nom).
# ruff: noqa: F811

import pytest
from django.urls import reverse
from django.utils import timezone
from playwright.sync_api import expect

from commandes.models import (
    Commande,
    LigneCommande,
    LigneModeleRecurrent,
    ModeleRecurrent,
    Statut,
)
from commandes.tasks import generer_recurrentes
from comptes.models import Role
from recette.test_commandes_production import client_avec_adresse, demain, produits  # noqa: F401

pytestmark = pytest.mark.recette


def test_commande_recurrente_geree_depuis_la_fiche_client(
    ouvrir, personne, entreprise, produits, capture
):
    adresse = client_avec_adresse(entreprise, "Restaurant Le Baobab", "CLI-000042")
    bureau = ouvrir(personne(Role.GESTIONNAIRE, first_name="Aminata", last_name="K."))
    bureau.goto(reverse("client_detail", args=[adresse.client.pk]))
    carte = bureau.locator("[data-recurrence]")
    expect(carte).to_contain_text("Aucune")

    # 1. Ajout : tous les jours, deux produits (le second par « + Une ligne de plus »).
    bloc = bureau.locator("#s-recurrentes")
    bloc.get_by_text("+ Ajouter une commande récurrente").click()
    formulaire = bloc.locator("form", has_text="Nouvelle commande récurrente")
    for jour in ("Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"):
        formulaire.get_by_label(jour, exact=True).check()
    formulaire.locator("#id_nouveau-modele-date_debut").fill(timezone.localdate().isoformat())
    formulaire.get_by_label("Produit", exact=True).first.select_option(label="Pain baguette")
    formulaire.get_by_label("Quantité", exact=True).first.fill("120")
    formulaire.get_by_text("+ Une ligne de plus").click()
    formulaire.get_by_label("Produit", exact=True).last.select_option(label="Croissant")
    formulaire.get_by_label("Quantité", exact=True).last.fill("60")
    capture(bureau, "client-recurrente-nouvelle", pleine_page=True)
    formulaire.get_by_role("button", name="Ajouter la commande récurrente").click()
    expect(bureau.get_by_text("Commande récurrente ajoutée.")).to_be_visible()
    expect(carte).to_contain_text("Lun → dim")
    expect(carte).to_contain_text("1 commande récurrente active")
    capture(bureau, "client-fiche-recurrentes", pleine_page=True)
    modele = ModeleRecurrent.toutes_entreprises.get(client=adresse.client)
    assert modele.jours_semaine == list(range(7))

    # 2. La génération du soir produit la commande à confirmer pour demain.
    generer_recurrentes(maintenant=f"{timezone.localdate()}T18:00:00")
    commande = Commande.toutes_entreprises.get(modele_recurrent=modele)
    assert (commande.statut, commande.date_livraison) == (Statut.A_CONFIRMER, demain())
    bureau.goto(f"{reverse('ecran_recurrentes')}?date={demain().isoformat()}")
    expect(bureau.get_by_text("Restaurant Le Baobab")).to_be_visible()
    expect(bureau.get_by_text("0 / 1 confirmées")).to_be_visible()

    # 3. Le croissant est retiré : sa ligne reste, barrée ; la commande générée ne change pas.
    bureau.goto(reverse("client_detail", args=[adresse.client.pk]))
    bloc = bureau.locator("#s-recurrentes")
    bloc.get_by_text("Modifier", exact=True).click()
    formulaire = bloc.locator("form", has_text="Modifier la commande récurrente")
    formulaire.locator(
        "[data-ligne]", has=bureau.locator("option[selected]", has_text="Croissant")
    ).get_by_label("Retirer").check()
    capture(bureau, "client-recurrente-modifier", pleine_page=True)
    formulaire.get_by_role("button", name="Enregistrer").click()
    expect(bureau.get_by_text("Commande récurrente enregistrée.")).to_be_visible()
    expect(bloc).to_contain_text("Croissant · retiré")
    croissant = LigneModeleRecurrent.toutes_entreprises.get(modele=modele, produit__nom="Croissant")
    assert not croissant.actif
    assert LigneCommande.toutes_entreprises.filter(commande=commande).count() == 2

    # 4. Le Commercial voit le bloc, sans bouton.
    commercial = ouvrir(personne(Role.COMMERCIAL))
    commercial.goto(reverse("client_detail", args=[adresse.client.pk]))
    expect(commercial.locator("#s-recurrentes")).to_contain_text("Pain baguette")
    expect(commercial.get_by_text("+ Ajouter une commande récurrente")).to_have_count(0)
    expect(commercial.locator("#s-recurrentes").get_by_role("button")).to_have_count(0)

    # 5. Désactivation : plus de récurrence sur la carte.
    bureau.once("dialog", lambda dialogue: dialogue.accept())
    bloc.get_by_role("button", name="Désactiver").click()
    expect(bureau.get_by_text("plus aucune commande ne sera générée")).to_be_visible()
    expect(bureau.locator("[data-recurrence]")).to_contain_text("Aucune")
    expect(bureau.locator("#s-recurrentes")).to_contain_text("Désactivée")
    modele.refresh_from_db()
    assert not modele.actif
