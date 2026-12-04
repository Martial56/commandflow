# ComandFlow — Plan des sprints du MVP

Chaque sprint se termine par une démonstration du parcours concerné et un tag git (`sprint-1`, `sprint-2`…).
Coche les cases au fur et à mesure.

## Étape 0 — Conception (terminée)

- [x] Analyse du cahier des charges et choix de la stack
- [x] Modèle de données et machines à états (`docs/modele-donnees.md`)
- [x] Maquettes complètes : 17 écrans (`docs/maquettes/index.html`)
- [ ] Arbitrages Mie Doré (section 8 de `docs/modele-donnees.md`)

## Sprint 1 — Socle

- [x] Projet Django, `config/settings/{base,dev,prod}.py`, variables d'environnement (django-environ)
- [x] Docker Compose : PostgreSQL 16 + Redis
- [x] Outillage : ruff, pre-commit, pytest-django, factory_boy, GitHub Actions
- [x] App `noyau` : `ModeleEntreprise`, `ModeleTrace`, `Compteur`, `Validation`, `PieceJointe`
- [x] App `entreprises` : `Entreprise` + middleware/utilitaire « entreprise courante »
- [x] App `comptes` : `Utilisateur` personnalisé, groupes/rôles, django-rules, allauth, axes
- [x] django-pghistory configuré
- [x] Gabarit de base HTMX + Tailwind + navigation par rôle
- [x] Commande de données de démo (`python manage.py charger_demo`)

## Sprint 2 — Clients, catalogue, commandes

- [x] Apps `clients` et `catalogue` + import Excel/CSV
- [x] App `commandes` : modèles, FSM, services, écrans (maquette 1)
- [x] Modèles récurrents + tâche Celery de génération quotidienne

## Sprint 3 — Production groupée

- [x] Plan de production, besoins, saisies cumulatives, écarts, alertes (maquette 2)

## Sprint 4 — Chargement et tournées

- [x] Tournées, chargements, double validation préparateur / chauffeur (maquettes 3, 4 et 14)
- [x] Départ de tournée et cascade vers les commandes

## Sprint 5 — Application chauffeur

- [x] Livraisons, preuves, échecs, reliquats, retours (maquettes 5 et 6), PWA installable

## Sprint 6 — Facturation, paiements, pilotage

- [x] Choix FNE / non-FNE + archivage, paiements, affectations, créances
- [x] Tableau de bord essentiel, exports Excel/PDF

## Recette

Scénarios §22 joués dans Chromium (`pytest -m recette`, dossier `recette/`), puis pilote d'une semaine en parallèle de l'existant.

- [x] Outillage : Playwright dans l'image de développement, marqueur `recette`, connexion réelle par profil (code de vérification compris), job « Recette » de la CI
- [x] Commandes, récurrentes et production (§22-13 à 16)
- [x] Chargement au format téléphone (§22-17, 18, 25)
- [x] Livraison : arrivée avec position, photo, signature, partielle, échec, retour (§22-19 à 21)
- [x] Facturation et paiements (§22-22 à 24)
- [x] Isolation des entreprises dans le navigateur (§22-26)
- [ ] Déploiement : préparation puis production (Docker Compose, Caddy, Gunicorn, sauvegardes `pg_dump` et restic) ; choix du VPS, du domaine et du stockage R2 ou B2 à faire
- [ ] Préparation du pilote (`docs/pilote.md`) et pilote d'une semaine en parallèle de l'existant

## Après la recette — lot B

Sujets validés le 23 novembre 2026, dans cet ordre : B9, B3, B10.

- [x] B9 : indicatif +225 ajouté aux numéros à 10 chiffres (connexion, comptes, clients, import)
- [x] B9 : historique des prix de chaque produit dans Paramètres
- [x] B3 : urgence après le départ, dans une nouvelle tournée (« Ma tournée » enchaîne les tournées du jour) ; livreur notifié, cloche sur les écrans terrain
- [x] B10 : modèles récurrents gérés depuis la fiche client (maquette 18)
- [x] Guide d'utilisation en PDF avec captures (`docs/guide-utilisation.pdf`, `generer_guide`)

---

## Prompts pour Claude Code

À utiliser en **mode plan** (Shift+Tab) dans Claude Code. Remplace le numéro de sprint selon l'avancement.

### Démarrer un sprint

```
Lis CLAUDE.md, docs/plan-sprints.md et docs/modele-donnees.md.
Propose le plan détaillé du sprint 1 : découpage en étapes courtes, fichiers à créer,
fichiers à modifier, commandes, tests prévus pour chaque étape.
Ne code rien avant ma validation.
```

### Exécuter une étape validée

```
Plan validé. Exécute uniquement l'étape 1.
À la fin : lance les tests, montre le résultat, propose un message de commit.
Ne passe pas à l'étape suivante sans mon accord.
```

### Revue avant commit

```
Fais une revue de cette étape par rapport à CLAUDE.md :
multi-entreprise, traçabilité, PROTECT, FSM protégés, services transactionnels,
nommage en français, tests autorisé/refusé. Liste les écarts sans les corriger.
```

### Implémenter une machine à états

```
Implémente la machine à états de <Commande|Chargement|Livraison> exactement selon
la section correspondante de docs/modele-donnees.md : transitions, rôles, conditions.
Écris d'abord les tests (un autorisé et un refusé par transition), puis le code.
```
