# CLAUDE.md — ComandFlow

Ce fichier guide Claude Code (claude.ai/code) pour travailler dans ce dépôt.

## Projet

ComandFlow est une application web de gestion des commandes, de la production groupée, du chargement, des livraisons, de la facturation (FNE ou non) et des encaissements. Le client pilote est Mie Doré, une boulangerie en Côte d'Ivoire (50 à 150 commandes par jour). Le produit doit devenir un SaaS multi-entreprises.

Documents de référence, à lire avant toute tâche qui les concerne :

- `docs/cahier-des-charges.md` : besoins fonctionnels (sections numérotées §1 à §25).
- `docs/modele-donnees.md` : modèles, champs, machines à états, transitions et services. **Fait foi** pour la modélisation.
- `docs/stack-technique.md` : bibliothèques retenues et découpage en applications.
- `docs/maquettes/` : maquettes HTML des 17 écrans (ouvrir `index.html`). Elles fixent la disposition et les libellés attendus ; le code reprend ces libellés.
- `docs/plan-sprints.md` : découpage du MVP et état d'avancement.
- `docs/proces-verbal-recette.md` (modèle à signer, §22 rattaché aux tests de `recette/`) et `docs/pilote.md` (plan du pilote, premier jet : les points « à valider » ne sont pas décidés).

## État du projet

Sprints 1 (socle), 2 (clients, catalogue, commandes), 3 (production groupée), 4 (chargement et tournées), 5 (livraisons) et 6 (facturation, paiements, pilotage) terminés : le MVP est complet. Recette automatisée des scénarios §22-13 à 26 dans Chromium terminée (`recette/`) ; restent le déploiement et le pilote (`docs/plan-sprints.md`). Apps en place : `noyau`, `entreprises`, `comptes`, `catalogue`, `clients`, `commandes`, `production`, `logistique`, `facturation`, `paiements`, `pilotage`, `notifications`. Écrans livrés : Clients (maquette 12), Commandes (maquettes 1, 9, 10), Récurrentes (maquette 11), Production (maquettes 13 et 2), Tournées (maquette 14), Contrôle du chargement (maquette 3), Ma tournée (maquette 4 : réception du chargement ; maquettes 5 et 6 : arrêts et preuve de livraison), Tableau de bord (maquette 8), Facturation (maquette 15), Paiements et créances (maquette 16), Notifications, Paramètres (maquette 17 : comptes, produits, preuves exigées, heures et créneaux ; décision 8.6). L'application est installable (PWA, `noyau/pwa.py`). Tous les écrans du menu sont livrés.

Les décisions métier prises avec l'utilisateur sont dans `docs/modele-donnees.md` §8.1 (Sprint 2), §8.2 (Sprint 3, production), §8.3 (Sprint 4, chargement et tournées), §8.4 (Sprint 5, livraisons, reliquats, retours, PWA), §8.5 (Sprint 6, facturation, paiements, notifications, tableau de bord) et §8.6 (après la recette : alertes complétées, mot de passe oublié) : les lire avant de toucher aux commandes, aux clients, aux récurrentes, à la production, à la logistique, à la facturation ou aux paiements.

Tout tourne dans Docker : le poste Windows n'a ni Python 3.12 ni Node. Les commandes passent par `docker compose exec web …` (voir « Commandes utiles »).

## Règles de travail (obligatoires)

1. **Plan d'abord.** Pour toute tâche non triviale, propose un plan numéroté (fichiers à créer, fichiers à modifier, commandes à lancer) et **attends ma validation** avant d'écrire du code.
2. **Incréments courts.** Une étape = un objectif vérifiable. Après chaque étape : tests verts, puis propose un message de commit. Ne commite pas sans mon accord.
3. **Précision des modifications.** Quand tu modifies un fichier existant, indique clairement ce qui est **remplacé** et ce qui est **ajouté**.
4. **Pas d'invention métier.** Si une règle n'est pas dans `docs/`, pose la question au lieu de supposer. Les points ouverts sont listés en section 8 de `docs/modele-donnees.md`.
5. **Pas d'action destructive** (suppression de fichiers, `flush`, `DROP`, réécriture d'historique git, migrations écrasées) sans demande explicite.
6. Mets à jour `docs/plan-sprints.md` (cases cochées) à la fin de chaque étape validée.

## Langue et conventions de nommage

- **Tout en français** : noms de modèles, champs, fonctions, variables métier, commentaires, docstrings, libellés, messages, `verbose_name`. Exemples : `Commande`, `LigneCommande`, `date_livraison`, `confirmer()`, `cree_par`.
- Sans accents dans les identifiants Python (`quantite_livree`, pas `quantité_livrée`) ; avec accents dans les libellés affichés.
- Termes techniques anglais conservés quand ils sont standards (`views.py`, `services.py`, `queryset`, `settings`).
- Numéros métier : `CMD-AAAA-000123`, `TRN-…`, `FAC-…`, `CLI-000123`.

## Stack

Python 3.12, Django 5.2 LTS, PostgreSQL 16, Redis, Celery + Celery Beat, HTMX + Alpine.js + Tailwind CSS, django-fsm-2, django-pghistory, django-rules, django-allauth, django-axes, django-storages (S3), django-import-export, WeasyPrint. Tests : pytest-django + factory_boy. Qualité : ruff + pre-commit. Environnement : Docker Compose.

Précisions : réglages par variables d'environnement avec django-environ ; Tailwind via `django-tailwind-cli` (exécutable autonome, sans Node), source `assets/css/source.css` ; htmx, Alpine et les polices IBM Plex (woff2 latin, licence OFL, `@font-face` dans `source.css`, mises en cache par la PWA) copiés dans `static/vendor/` (pas de CDN ni de Google Fonts, qui bloquait l'affichage sur réseau lent ; exclus des hooks pre-commit). pre-commit tourne **dans le conteneur `web`** (le contrôle des applications de Windows bloque ses outils sur le poste) : hook git installé depuis `outils/hook-pre-commit.sh` ; `check-yaml` est remplacé par une étape de la CI. Stockage des fichiers privés : disque en développement, S3 managé (Cloudflare R2 ou Backblaze B2) en production ; pas de MinIO, qui n'est plus distribué.

## Règles d'architecture (non négociables)

- **Multi-entreprise** : chaque modèle métier hérite de `noyau.models.ModeleEntreprise` (FK `entreprise` + manager filtré). Aucune requête métier ne doit pouvoir lire les données d'une autre entreprise. Chaque vue et chaque service filtre par l'entreprise de l'utilisateur.
- **Traçabilité** : chaque modèle métier hérite de `noyau.models.ModeleTrace` (`cree_le`, `cree_par`, `modifie_le`, `modifie_par`). Les modèles sensibles (commande, lignes, chargement, livraison, facture, paiement, saisie de production, ainsi que `Validation` et `PieceJointe`) sont suivis par `django-pghistory`.
- **Aucune suppression physique** : `on_delete=models.PROTECT` partout ; annulation par statut ; référentiels désactivés via `actif=False`.
- **Statuts** : `FSMField(protected=True)`. Un statut ne change **que** par une transition décorée `@transition`, avec ses conditions et permissions, conformément aux tables de `docs/modele-donnees.md`.
- **Couche services** : la logique métier et les effets en cascade vivent dans `<app>/services.py`, dans `transaction.atomic()`. Une vue appelle un service ; le service appelle les transitions. **Pas de signaux Django** pour la logique métier. Une vue ne modifie jamais un statut directement.
- **Montants** : `DecimalField(max_digits=14, decimal_places=0)` en FCFA. Jamais de `FloatField` pour l'argent.
- **Quantités** : `DecimalField(max_digits=10, decimal_places=3)`.
- **Prix figé** : le prix unitaire est copié sur chaque ligne de commande à la création.
- **Numérotation** : via `noyau.models.Compteur` avec `select_for_update()`.
- **Décisions** : toute validation par un responsable passe par le modèle `noyau.models.Validation`.
- **Permissions** : contrôlées côté serveur (django-rules), jamais seulement dans les templates.
- **Fichiers** (bordereaux, photos, signatures) : stockage privé, accès par URL signée.
- **Fuseau** : `USE_TZ = True`, `TIME_ZONE = "Africa/Abidjan"`, `LANGUAGE_CODE = "fr"`.

## Mécanismes du socle (à réutiliser, ne pas réinventer)

- **Entreprise et utilisateur courants** (`noyau/contexte.py`) : variables de contexte fixées par `entreprises.middleware.EntrepriseCouranteMiddleware` pour chaque requête. Hors requête (Celery, commande de gestion, test), les activer avec `activer_entreprise(...)` et `activer_utilisateur(...)`.
- **`ModeleEntreprise.objects`** filtre sur l'entreprise courante et **lève `AucuneEntrepriseCourante`** s'il n'y en a pas. Enregistrer un objet d'une autre entreprise lève `AutreEntreprise`. `toutes_entreprises` est sans filtre et réservé aux traitements système. `QuerySet.update()` et `bulk_create()` contournent `save()`, donc les auteurs et le contrôle d'entreprise : à éviter sur les modèles métier.
- **Services du noyau** (`noyau/services.py`) : `prochain_numero(prefixe, annuel=True)` ; `demander_validation()` et `decider_validation()` ; `joindre_fichier()`. Un fichier privé s'ouvre uniquement par `noyau.fichiers.url_signee(piece, utilisateur)` : lien personnel, limité à l'entreprise, qui expire après `DUREE_LIEN_FICHIER`.
- **Historique** : `@pghistory.track(model_name="Historique<Modele>")`. Les tables d'historique sont en ajout seul. Le contexte contient l'URL, l'utilisateur et l'entreprise ; l'auteur exact d'un événement est le champ `modifie_par` de l'instantané.
- **Rôles et écrans** : un rôle correspond à un groupe Django (`comptes.models.Role`). Les prédicats `a_le_role(...)`, `meme_entreprise` et `peut_gerer_utilisateurs` sont dans `comptes/rules.py`. Les écrans et la grille par rôle sont dans `comptes/navigation.py` (permission `ecrans.<code>`, URL nommée `ecran_<code>`), et la grille est documentée dans `docs/modele-donnees.md` §3.1. Quand un sprint livre un écran, il remplace l'URL « en préparation » de `comptes/urls.py` par celles de son app, **en gardant le nom `ecran_<code>`**, et la vue vérifie `ecrans.<code>`.
- **Code de vérification (2FA)** imposé à Direction et Comptabilité par `comptes.middleware.DoubleAuthentificationObligatoireMiddleware`. Le blocage après 5 échecs est géré par django-axes seul.
- **Gabarits** : `base_bureau.html` (barre de menus), `base_terrain.html` (mobile, sans menu) et `base_connexion.html` (pages d'allauth). Composants : `composants/champ.html`, `composants/messages.html` ; style des champs par `noyau.forms.FormulaireStyle` ; filtres `{% load format_fr %}` (`fcfa`, `quantite`, `jour_mois`, `date_courte`, `heure`).
- **Écrans livrés** : listés dans `ECRANS_LIVRES` (`comptes/urls.py`) ; leurs URL sont dans l'app (`config/urls.py`). Les listes rechargées par htmx renvoient un fragment `_<nom>.html` quand l'en-tête `HX-Request` est présent.
- **Administration Django** pour les référentiels sans écran (véhicules, prestataires ; produits et modèles récurrents aussi, en plus de l'écran Paramètres et de la fiche client ; décision 8.1) : site `config.admin.SiteAdmin`, ouvert à la Direction et au Gestionnaire sans `is_staff`. Hériter de `noyau.admin.AdminEntreprise` (pas de suppression, entreprise implicite) et donner les permissions `<app>.view_…/add_…/change_…` et `<app>` dans `rules.py`. Un formulaire ne doit **jamais** lire un `ModeleEntreprise` au chargement du module (pas de `Meta.fields` avec clé étrangère dans un formulaire d'administration, `toutes_entreprises.none()` comme ensemble initial) : il n'y a pas d'entreprise courante, le serveur s'arrête.
- **Validation d'un responsable** : `Validation.contenu` porte le changement demandé ; l'app applique l'effet à l'acceptation (exemple : `commandes.services.decider_validation_commande`, qui vérifie aussi qui décide).
- **Commandes** : `commandes.services` (création, modification, transitions, demandes, récurrentes). `django-fsm` : `has_transition_perm()` vérifie aussi les conditions ; `Commande.full_clean()` exclut `statut`. Historique et frise de la fiche : `commandes/historique.py`, reconstruits depuis pghistory (aucune saisie en double). Modèles récurrents (lot B10, maquette 18) : bloc de la fiche client (`commandes/views_modeles.py`, `bloc_recurrentes`, appelé par `clients.views.afficher_fiche`), services `creer_modele_recurrent` / `modifier_modele_recurrent` (état voulu des lignes ; produit retiré : `LigneModeleRecurrent.actif=False`, ignoré par la génération) / `desactiver_…` / `reactiver_…`, Direction et Gestionnaire ; historique `HistoriqueModeleRecurrent`.
- **Production** (`production.services`) : une commande confirmée entre aussitôt dans le plan de sa date (`integrer_commande`) ; toute modification ou annulation acceptée appelle `commande_modifiee` (recalcul des besoins, report de date, alerte « changé depuis la validation » ; `signaler=False` pour une simple réservation). Les conditions de transition des commandes lisent `production/disponibilite.py` (import local, pas de dépendance circulaire). Une `SaisieProduction` n'est jamais modifiée (déclencheur PostgreSQL `pgtrigger.ReadOnly`) : seule l'annulation motivée est possible. Les quantités (commandé, produit, réservé) sont recalculées par les services ; marge, manque et disponible sont des propriétés.
- **Pastilles d'alerte du menu** : `Ecran.compteur` (`comptes/navigation.py`), chemin d'une fonction `(utilisateur) → nombre` (exemple : `production.alertes.nombre_alertes`).
- **Dates de l'historique** : pghistory date un événement au début de sa transaction ; ne pas comparer `pgh_created_at` à une date calculée en Python dans la même transaction (préférer un compteur ou un champ tenu par le service).
- **Tests transactionnels** (`django_db(transaction=True)`) : ils vident la base après eux, y compris les groupes de rôles créés par migration ; un test transactionnel qui a besoin des rôles les recrée (voir `production/tests/test_integration.py`).
- **Logistique** (`logistique.services`) : tournée → chargements (un par commande) → lignes. Le préparateur compte (`compter_ligne`), valide ou signale l'écart ; le livreur affecté confirme lui-même la réception (`confirmer_reception`, jamais le préparateur) ; `demarrer_tournee` fait passer les commandes « En livraison » et crée les `Livraison`. Le statut de la tournée suit ses chargements (`actualiser_tournee`, à appeler après chaque changement). Exceptions (écart, départ, réception pour un prestataire sans compte) : `Validation` « exception » sur le `Chargement` avec `contenu["objet"]`, décidées par `decider_exception_chargement` ; une seule demande d'écart en attente par chargement ; la quantité « retenue » (préparé ou exception acceptée) est lue par `logistique/etat.py` (`quantites_retenues`, `recapitulatif`). Une commande dans une tournée n'est ni modifiée ni annulée (`Commande.tournee_en_cours`). Un chargement retiré passe « Retiré » (jamais supprimé) ; une tournée partie est figée : une urgence part dans une nouvelle tournée, que le même chauffeur peut démarrer avant d'avoir fini la première (lot B3 ; bandeau `_autres_tournees.html`, lu par `etat.autres_tournees_du_jour` ; le livreur est notifié d'une tournée du jour par `_prevenir_livreur`). Historique de la fiche commande : `logistique/historique.py`. Véhicules et prestataires : administration Django.
- **Livraisons** (`logistique.services`) : `arriver_chez_client`, puis `cloturer_livraison` (livrée, partielle avec accord client, échec avec motif) ; les preuves exigées par catégorie de client sont lues par `entreprises.parametres.preuves_obligatoires` (photo du bordereau ou réceptionnaire par défaut) ; photo et signature sont des `PieceJointe` (`Preuve.piece`). La cascade (`_apres_livraison`) crée les `Reliquat`, fait suivre la commande et termine la tournée au dernier arrêt. Un chargement n'est « en cours » que tant que sa livraison n'est pas traitée (`etat.chargements_en_cours`) : une commande relancée ou un reliquat repart dans une autre tournée. Reliquat : `planifier_reliquat` (compté dans le commandé du plan de la date, `etat.reliquats_par_produit`), affecté avec ses seules quantités, ou soldé (`demander_solde_reliquat` / `decider_solde_reliquat`). Échec : `reporter_livraison` (Gestionnaire, commande relancée) ou `commandes.services.demander_abandon`. Demandes sur une `Livraison` : `Validation` « exception » avec `contenu["objet"]` = « livraison » (saisie pour un prestataire sans compte) ou « solde_reliquat ». Retours (`declarer_retour`, `decider_retour`) et incidents (`signaler_incident`) ne changent aucun statut. Pastille du menu Tournées : `logistique/alertes.py`. Bloc « Livraison » de la fiche : `logistique/fiche.py`. Écrans terrain : `views_livraison.py`, composants Alpine dans `static/js/terrain.js` (dont `photo` : réduction de la photo à 1600 px avant l'envoi, attendue par `envoyer`).
- **Facturation** (`facturation.services`) : `livraisons_a_facturer` (livrées ou partielles sans document émis), `montants_livraison` (quantités livrées × prix figé TTC ; HT selon `Produit.taux_tva`, 0 % par défaut), `enregistrer_choix` (FNE avec son numéro, ou autre document avec nature et motif ; un seul client ; montants figés dans `FactureLivraison` ; aucun statut de livraison ne change), `joindre_document`, `annuler_facture` (Comptabilité, Direction : les livraisons redeviennent à facturer), `marquer_a_verifier`. ComandFlow archive la FNE émise sur la plateforme de la DGI, il ne la fabrique pas.
- **Paiements** (`paiements.services`) : solde et statut de paiement calculés, jamais saisis (`factures_avec_solde`, `solde`, `statut_paiement` : non payé, partiel, payé, en retard) ; `enregistrer_paiement` avec ses affectations, la part non affectée reste en avance (`affecter_paiement` plus tard) ; `annuler_paiement` (champ `annule`, §3.6) ; `balance_agee`. Relevé de compte : `paiements.views.contexte_releve`.
- **Exports** (`noyau/exports.py`) : `reponse_excel` (openpyxl, montants au format FCFA) et `reponse_pdf` (WeasyPrint, gabarits `templates/pdf/` avec leur propre style, sans Tailwind). WeasyPrint exige Pango et HarfBuzz : installés dans le `Dockerfile` et la CI.
- **Tableau de bord** (`pilotage/indicateurs.py`) : indicateurs calculés à la demande ; contenu selon `pilotage/rules.py` (le Commercial ne voit que ses commandes).
- **Notifications** (`notifications.services.notifier`) : dans l'application seulement (décision 8.5), jamais à l'auteur de l'action, dans la transaction du service appelant. Toute demande de validation notifie les responsables (`noyau.services.demander_validation` appelle `notifier_demande`). Toute décision sur une demande notifie son auteur (`decider_validation` appelle `notifier_decision`). Tâche `notifications.tasks.notifications_planifiees` (toutes les 15 minutes) : résumé du jour (avec production et livraisons de la veille), retards de paiement, récurrentes non confirmées, livraisons à facturer (service Facturation), tournée non partie au début de son premier créneau, livraison non traitée à la fin de son créneau ; une clé (par jour, par tournée ou par livraison) évite les doublons. Bornes d'un créneau : `entreprises.parametres.bornes_creneau`. Pastille Commandes : `commandes/alertes.py` (commandes à confirmer).
- **Comptes** (`comptes.services`, décision 8.6) : `creer_compte` et `reinitialiser_mot_de_passe` renvoient un mot de passe provisoire affiché une seule fois ; `desactiver_compte` / `reactiver_compte` (jamais de suppression). Droits : `comptes.gerer_comptes` et `comptes.gerer_compte` (`comptes/rules.py` : compte sensible Direction/Comptabilité géré par la Direction seule, jamais son propre compte). `Utilisateur.doit_changer_mot_de_passe` + `ChangementMotDePasseObligatoireMiddleware` ; l'adaptateur allauth lève l'obligation au changement. Historique `HistoriqueUtilisateur` sans `password` ni `last_login`. Pas d'e-mail de réinitialisation : la page de connexion renvoie vers le gestionnaire.
- **Produits** : section « Produits » de l'écran Paramètres (`entreprises/views.py`, gabarit `_produits.html`), par `catalogue.services` (`creer_produit`, `modifier_produit`, `desactiver_produit`, `reactiver_produit`) ; droits `catalogue.add_produit` / `change_produit` vérifiés dans les vues (les services servent aussi à l'administration et à l'import, sans utilisateur courant). Historique `HistoriqueProduit` ; prix successifs affichés par `catalogue/historique.py` (`historique_des_prix`, une requête pour tous les produits).
- **Paramètres d'entreprise** : écran `entreprises/views.py` (`ecran_parametres`), écritures par `entreprises.services` (`enregistrer_regles`, `enregistrer_preuves`, permission `entreprises.modifier_parametres` : Direction, Gestionnaire ; historique `HistoriqueEntreprise`) ; lecture par `entreprises/parametres.py` (créneaux, heures des récurrentes et du résumé quotidien, preuves exigées), lus dans `Entreprise.options` avec valeurs par défaut.
- **Tâches Celery** : `<app>/tasks.py`, planification dans `CELERY_BEAT_SCHEDULE` ; une tâche active l'entreprise qu'elle traite. Après modification d'une tâche, redémarrer `worker` et `beat`.
- **Import Excel/CSV** : `noyau.commandes_import.CommandeImport` (lecture, simulation, modèle de fichier, rapport) ; chaque ligne passe par les services de l'app.
- **Tests** : fabriques des `ModeleEntreprise` héritées de `noyau.tests.factories.FabriqueModeleEntreprise` ; pour créer un objet d'une autre entreprise pendant qu'un contexte est actif, l'entourer de `activer_entreprise(None)`.

## Enchaînements entre objets

La commande est le pivot. Elle peut avoir plusieurs chargements et plusieurs livraisons, ce qui permet de livrer un reliquat sans la dupliquer. Les cascades passent par les services listés en §7 de `docs/modele-donnees.md` : `production.services.integrer_commande / recalculer_besoin / valider_plan / enregistrer_saisie`, `logistique.services.affecter_commande / demarrer_tournee / cloturer_livraison`, `facturation.services.enregistrer_choix`, `paiements.services.affecter_paiement`. Un retour n'est pas un statut mais un objet `Retour`. Les preuves obligatoires sont lues dans `Entreprise.options` par une condition FSM.

## Structure

```
config/          settings/{base,dev,prod}.py, urls.py, celery.py
noyau/           classes abstraites, Compteur, Validation, PieceJointe, utilitaires
entreprises/ comptes/ clients/ catalogue/ commandes/ production/
logistique/ facturation/ paiements/ notifications/ pilotage/
templates/       gabarits HTMX ; static/ (vendor/) ; assets/css/ (source Tailwind) ; tests/ dans chaque app
docs/            documentation de conception
```

Les tests utilisent `config/settings/test.py`, qui installe l'app `noyau.tests` (modèle concret `ObjetTest` pour tester les classes abstraites). Les fixtures communes (`entreprise`, `utilisateur`) sont dans `conftest.py`, et `UtilisateurFactory(roles=[Role.X])` place l'utilisateur dans les groupes voulus.

## Tests

- Chaque transition FSM a au moins un test « autorisé » et un test « refusé » (mauvais statut, mauvais rôle, condition manquante).
- Chaque service a un test de cascade (les statuts liés évoluent ensemble) et un test d'annulation complète en cas d'erreur.
- Un test d'isolation multi-entreprise par app (un utilisateur de l'entreprise A ne voit rien de B).
- Les scénarios de recette du §22 du cahier des charges deviennent des tests d'intégration.
- Recette dans un vrai navigateur : dossier `recette/`, modules marqués `pytestmark = pytest.mark.recette`. Fixtures de `recette/conftest.py` : `personne(Role.X)` (code de vérification activé pour Direction et Comptabilité ; `dans=autre_entreprise` pour un acteur d'une autre entreprise) et `ouvrir(utilisateur, telephone=True)` (session Chromium connectée par le formulaire ; Pixel 7 avec position GPS à Abidjan, ou bureau). Tests transactionnels (serveur dans un autre fil) : les groupes de rôles sont recréés automatiquement. Les données de départ passent par les services ou les fabriques ; les écrans déjà couverts sont réutilisés par leurs fixtures (`pretes`, `en_route`). Une ligne rechargée par htmx se vérifie avec `expect(...)` (attente), jamais par une lecture immédiate.

## Commandes utiles

```bash
docker compose up -d --build                         # PostgreSQL, Redis, Django (port PORT_WEB, 8001 sur ce poste)
docker compose exec web python manage.py makemigrations && docker compose exec web python manage.py migrate
docker compose exec web pytest                       # tous les tests
docker compose exec web pytest noyau/tests/test_compteur.py::test_numerotation_annuelle   # un seul test
docker compose exec web pytest commandes/ -k transition                                    # ciblé
docker compose exec web pytest -m recette            # recette §22 dans Chromium (exclue de `pytest`)
docker compose exec web ruff check . && docker compose exec web ruff format .
docker compose exec web python manage.py tailwind build   # sous Windows, après ajout de classes Tailwind
docker compose exec web python manage.py charger_demo     # comptes et données de démonstration (mot de passe affiché)
docker compose restart worker beat                        # après modification d'une tâche Celery
docker compose exec web python manage.py importer_clients clients.xlsx --entreprise mie-dore --simulation
docker compose exec web python manage.py integrer_commandes_confirmees      # rattrapage : commandes confirmées hors plan
docker compose exec web pre-commit run --all-files   # hooks pre-commit (dans le conteneur)
docker compose exec web python manage.py generer_guide   # guide PDF (docs/guide-utilisation.pdf) : captures par la recette, puis PDF
```
