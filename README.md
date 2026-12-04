# ComandFlow

Gestion des commandes, de la production, des livraisons, de la facturation et des encaissements.
Projet pilote : Mie Doré.

## Documentation

| Fichier | Contenu |
| --- | --- |
| `CLAUDE.md` | Règles de travail et d'architecture (lu automatiquement par Claude Code) |
| `docs/cahier-des-charges.md` | Besoins fonctionnels |
| `docs/modele-donnees.md` | Modèle de données, machines à états, services |
| `docs/stack-technique.md` | Outils retenus et découpage en applications |
| `docs/plan-sprints.md` | Plan du MVP, avancement et prompts Claude Code |
| `docs/maquettes/` | Maquettes HTML des 17 écrans (ouvrir `index.html` dans un navigateur) |
| `docs/guide-utilisation.pdf` | Guide d'utilisation par métier, avec captures ; hors de git, à produire par `generer_guide` (source : `docs/guide/`) |

## Commandes Claude Code du projet

- `/sprint 1` : propose le plan détaillé d'un sprint, sans coder.
- `/revue` : vérifie les changements en cours par rapport à `CLAUDE.md`.

## Démarrage

Prérequis : Docker Desktop. Python et Node ne sont pas nécessaires sur le poste : Django tourne dans le conteneur `web` (Python 3.12).

```bash
cp .env.example .env            # puis remplacer DJANGO_SECRET_KEY
docker compose up -d --build    # PostgreSQL 16, Redis, Django sur http://localhost:8000 (port réglable via PORT_WEB)
docker compose exec web pytest  # tests
docker compose exec web python manage.py <commande>
docker compose exec web python manage.py charger_demo   # comptes de démonstration (développement)
```

### Import des clients et des produits (Excel ou CSV)

```bash
# 1. Obtenir un fichier modèle à remplir (en-têtes + une ligne d'exemple)
docker compose exec web python manage.py importer_produits modele-produits.xlsx --modele
docker compose exec web python manage.py importer_clients modele-clients.xlsx --modele
# 2. Vérifier le fichier rempli sans rien enregistrer, puis importer
docker compose exec web python manage.py importer_produits produits.xlsx --entreprise mie-dore --utilisateur aminata.k --simulation
docker compose exec web python manage.py importer_produits produits.xlsx --entreprise mie-dore --utilisateur aminata.k
```

- **Produits** : colonnes obligatoires `code`, `nom`, `unite` (pièce, kg, carton), `prix` (FCFA entier). Un code existant est mis à jour.
- **Clients** : colonnes obligatoires `nom`, `categorie`, `telephone`. Sans `code`, le client est créé avec son adresse et son contact ; un client de même nom et même téléphone est ignoré. Avec `code`, la fiche est mise à jour (les cellules vides n'effacent rien).
- Une ligne en erreur est rejetée avec son motif, sans bloquer les autres ; relancer le même fichier ne crée pas de doublon. Les fichiers sont lus dans le dossier du projet (monté dans le conteneur).

Le CSS (Tailwind, sans Node) est compilé au démarrage du conteneur `web`, puis à chaque modification sous Linux et macOS. **Sous Windows**, Docker ne transmet pas les modifications de fichiers au conteneur : après avoir ajouté des classes Tailwind dans un gabarit, relancer la compilation :

```bash
docker compose exec web python manage.py tailwind build
```

## Guide d'utilisation (PDF)

`docs/guide-utilisation.pdf` est produit à partir de `docs/guide/guide.html` (texte) et `guide.css` (mise en page). Les captures sont prises en jouant la recette dans Chromium, sur une base de test isolée (la base de développement n'est pas touchée) :

```bash
docker compose exec web python manage.py generer_guide                  # captures (une dizaine de minutes) puis PDF
docker compose exec web python manage.py generer_guide --sans-captures  # PDF seul, après une retouche du texte
```

Une capture se place dans un scénario de `recette/` par `capture(page, "nom")` (fixture de `recette/conftest.py`, sans effet hors génération du guide), puis s'insère dans le texte par `<img src="captures/nom.png">`. La génération s'arrête si la recette échoue ou si une capture citée manque.

## Faire tester à distance (tunnel)

Pour un testeur éloigné, sans hébergement : un tunnel Cloudflare donne une adresse publique HTTPS temporaire (`https://….trycloudflare.com`) vers l'application qui tourne sur ce poste. Sans compte Cloudflare ni port ouvert sur la box ; le HTTPS permet au téléphone d'installer l'application et d'utiliser la photo et le GPS.

```bash
# 1. Sauvegarder la base (le testeur travaille sur la base de développement)
docker compose exec -T db pg_dump -U comandflow -d comandflow -Fc > sauvegardes/avant-tunnel-$(date +%Y%m%d-%H%M).dump
# 2. Compiler le CSS, puis lancer avec le tunnel (sans mode débogage)
docker compose exec web python manage.py tailwind build
docker compose -f docker-compose.yml -f docker-compose.tunnel.yml up -d
# 3. Lire l'adresse à communiquer
docker compose -f docker-compose.yml -f docker-compose.tunnel.yml logs tunnel | grep trycloudflare.com
# 4. Fin du test : couper le tunnel et revenir au serveur de développement
docker compose -f docker-compose.yml -f docker-compose.tunnel.yml stop tunnel
docker compose up -d
```

- L'application n'est joignable que tant que le poste et Docker sont allumés ; l'adresse change à chaque lancement.
- Données de démonstration uniquement : le HTTPS se termine chez Cloudflare. Les comptes de `charger_demo` ont un mot de passe connu : couper le tunnel dès la fin du test.
- Restaurer la base si besoin : `docker compose exec -T db pg_restore -U comandflow -d comandflow --clean < sauvegardes/<fichier>.dump`.

## Hooks pre-commit

Les hooks (ruff, fins de ligne…) tournent dans le conteneur `web` : sous Windows, le contrôle
des applications bloque les outils que pre-commit installe sur le poste. À faire une fois :

```bash
cp outils/hook-pre-commit.sh .git/hooks/pre-commit
```

Docker doit être démarré pour committer. Pour lancer les hooks à la main :
`docker compose exec web pre-commit run --all-files`.
