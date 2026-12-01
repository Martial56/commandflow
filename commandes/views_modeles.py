"""Commandes récurrentes d'un client, gérées depuis sa fiche (lot B10, maquette 18).

Le bloc est visible de tous ceux qui ouvrent la fiche ; la Direction et le Gestionnaire
seuls ajoutent, modifient, désactivent ou réactivent (décision 8.1, Q3 a). Toute écriture
passe par `commandes.services` ; une erreur réaffiche la fiche, formulaire ouvert.
"""

import datetime

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from catalogue.models import Produit
from clients.models import Client
from entreprises.parametres import creneaux
from noyau.contexte import entreprise_obligatoire

from . import services
from .forms import FormulaireModeleRecurrent, LigneSaisie, lire_lignes, valider_lignes
from .models import JourSemaine, LigneModeleRecurrent, ModeleRecurrent

LIGNES_VIDES = 1  # « Ajouter un produit… » ; « + Une ligne de plus » en ajoute d'autres


def _jours(jours):
    """[0, 1, 2, 3, 4, 5] → « Lun → sam » ; [0, 2, 4] → « Lun, mer, ven »."""
    jours = sorted(jours)
    libelles = [JourSemaine(jour).label for jour in jours]
    if len(jours) >= 3 and jours == list(range(jours[0], jours[-1] + 1)):
        return f"{libelles[0].capitalize()} → {libelles[-1]}"
    return ", ".join(libelles).capitalize()


def _modeles(client):
    lignes = LigneModeleRecurrent.objects.select_related("produit").order_by("-actif", "pk")
    return list(
        ModeleRecurrent.objects.filter(client=client)
        .select_related("adresse")
        .prefetch_related(Prefetch("lignes", queryset=lignes))
        .order_by("-actif", "pk")
    )


def _lignes_du_modele(modele):
    """Lignes de saisie : les produits actifs du modèle, puis une ligne vide."""
    actives = [ligne for ligne in modele.lignes.all() if ligne.actif]
    saisies = [
        LigneSaisie(str(i), ligne.produit, f"{ligne.quantite.normalize():f}")
        for i, ligne in enumerate(actives)
    ]
    return saisies + [LigneSaisie(str(len(actives) + i)) for i in range(LIGNES_VIDES)]


def bloc_recurrentes(request, client, *, en_erreur=None):
    """Contexte du bloc « Commandes récurrentes » et de la carte « Récurrence ».

    `en_erreur` : (modèle ou None pour l'ajout, formulaire, lignes saisies) à réafficher.
    """
    entreprise = entreprise_obligatoire()
    peut_ajouter = request.user.has_perm("commandes.add_modelerecurrent")
    peut_modifier = request.user.has_perm("commandes.change_modelerecurrent")
    modeles = _modeles(client)
    erreur_modele, erreur_formulaire, erreur_lignes = en_erreur or (False, None, None)
    for modele in modeles:
        modele.libelle_jours = ", ".join(
            JourSemaine(jour).label for jour in sorted(modele.jours_semaine)
        ).capitalize()
        modele.lignes_actives = [ligne for ligne in modele.lignes.all() if ligne.actif]
        modele.lignes_retirees = [ligne for ligne in modele.lignes.all() if not ligne.actif]
        if not peut_modifier:
            continue
        if isinstance(erreur_modele, ModeleRecurrent) and erreur_modele.pk == modele.pk:
            modele.formulaire, modele.saisies, modele.ouvert = (
                erreur_formulaire,
                erreur_lignes,
                True,
            )
        else:
            modele.formulaire = FormulaireModeleRecurrent(
                entreprise=entreprise,
                client=client,
                prefix=f"modele-{modele.pk}",
                initial={
                    "jours_semaine": modele.jours_semaine,
                    "creneau": modele.creneau,
                    "adresse": modele.adresse,
                    "date_debut": modele.date_debut,
                    "date_fin": modele.date_fin,
                },
            )
            modele.saisies = _lignes_du_modele(modele)
            modele.ouvert = False
    nouveau = nouvelles_lignes = None
    if peut_ajouter and client.actif:
        if erreur_modele is None:
            nouveau, nouvelles_lignes = erreur_formulaire, erreur_lignes
        else:
            premier = creneaux(entreprise)
            nouveau = FormulaireModeleRecurrent(
                entreprise=entreprise,
                client=client,
                prefix="nouveau-modele",
                initial={
                    "adresse": client.adresse_par_defaut,
                    "creneau": premier[0] if premier else "",
                    "date_debut": timezone.localdate() + datetime.timedelta(days=1),
                },
            )
            nouvelles_lignes = [LigneSaisie(str(i)) for i in range(LIGNES_VIDES)]
    actifs = [modele for modele in modeles if modele.actif]
    jours_actifs = sorted({jour for modele in actifs for jour in modele.jours_semaine})
    return {
        "modeles_recurrents": modeles,
        "recurrence": {
            "jours": _jours(jours_actifs) if jours_actifs else "Aucune",
            "creneaux": " · ".join(sorted({modele.creneau for modele in actifs})),
            "nombre": len(actifs),
        },
        "peut_modifier_recurrentes": peut_modifier,
        "nouveau_modele": nouveau,
        "nouvelles_lignes": nouvelles_lignes,
        "nouveau_modele_ouvert": erreur_modele is None,
        "produits_actifs": Produit.objects.filter(actif=True).order_by("nom"),
    }


def _retour(client):
    return redirect(f"{reverse('client_detail', args=[client.pk])}#s-recurrentes")


def _exiger(request, permission, objet=None):
    if not request.user.has_perm(permission, objet):
        raise PermissionDenied


def _enregistrer(request, client, modele):
    """Lit le formulaire posté et appelle le service ; renvoie la réponse."""
    from clients.views import afficher_fiche

    prefixe = f"modele-{modele.pk}" if modele else "nouveau-modele"
    formulaire = FormulaireModeleRecurrent(
        request.POST, entreprise=entreprise_obligatoire(), client=client, prefix=prefixe
    )
    # Produits du modèle acceptés même s'ils ont quitté le catalogue depuis (leur ligne
    # reste modifiable ou retirable) ; une ligne cochée « Retirer » est ignorée.
    existants = {ligne.produit_id: None for ligne in modele.lignes.all()} if modele else {}
    postees = {
        cle: valeur
        for cle, valeur in request.POST.items()
        if not request.POST.get(f"retirer_{cle.split('_', 1)[-1]}")
    }
    saisies = lire_lignes(postees, prix_figes=existants)
    lignes = valider_lignes(saisies)
    if formulaire.is_valid() and not any(ligne.erreur for ligne in saisies):
        donnees = formulaire.cleaned_data
        try:
            if modele is None:
                services.creer_modele_recurrent(client=client, lignes=lignes, **donnees)
                messages.success(request, "Commande récurrente ajoutée.")
            else:
                services.modifier_modele_recurrent(modele, lignes=lignes, **donnees)
                messages.success(
                    request,
                    "Commande récurrente enregistrée. Le changement vaut pour les "
                    "prochaines générations.",
                )
            return _retour(client)
        except ValidationError as erreur:
            for champ, textes in erreur.message_dict.items():
                cible = champ if champ in formulaire.fields else None
                for texte in textes:
                    formulaire.add_error(cible, texte)
    saisies = [ligne for ligne in saisies if ligne.produit or ligne.quantite_texte] or [
        LigneSaisie("0")
    ]
    return afficher_fiche(request, client, en_erreur=(modele, formulaire, saisies), status=400)


@login_required
@require_POST
def ajouter(request, pk):
    _exiger(request, "commandes.add_modelerecurrent")
    client = get_object_or_404(Client, pk=pk, actif=True)
    return _enregistrer(request, client, None)


@login_required
@require_POST
def modifier(request, pk):
    modele = get_object_or_404(ModeleRecurrent.objects.select_related("client"), pk=pk)
    _exiger(request, "commandes.change_modelerecurrent", modele)
    return _enregistrer(request, modele.client, modele)


@login_required
@require_POST
def changer_activite(request, pk, actif):
    modele = get_object_or_404(ModeleRecurrent.objects.select_related("client"), pk=pk)
    _exiger(request, "commandes.change_modelerecurrent", modele)
    try:
        if actif:
            services.reactiver_modele_recurrent(modele)
            messages.success(request, "Commande récurrente réactivée.")
        else:
            services.desactiver_modele_recurrent(modele)
            messages.success(
                request,
                "Commande récurrente désactivée : plus aucune commande ne sera générée.",
            )
    except services.ActionImpossible as erreur:
        messages.error(request, str(erreur))
    return _retour(modele.client)
