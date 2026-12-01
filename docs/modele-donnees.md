# ComandFlow — Modèle de données et diagrammes d'états

Version 0.1 · 14 octobre 2026 · Validé par Martial

## 1. Conventions de modélisation

Ces règles s'appliquent à tous les modèles. Elles traduisent directement les sections 4 et 18 du cahier des charges et doivent être en place dès le premier sprint.

| Règle | Mise en œuvre Django | Exigence couverte |
| --- | --- | --- |
| Multi-entreprise dès le départ | Classe abstraite `ModeleEntreprise` : FK `entreprise` + manager `objects` filtré sur l'entreprise de l'utilisateur connecté | §18 séparation des données, SaaS phase 3 |
| Traçabilité de base | Classe abstraite `ModeleTrace` : `cree_le`, `cree_par`, `modifie_le`, `modifie_par` | §4 « chaque action datée et associée à l'utilisateur » |
| Historique complet | `django-pghistory` sur les modèles sensibles (commande, lignes, chargement, livraison, facture, paiement) | §4 aucune modification silencieuse |
| Statuts protégés | `FSMField(protected=True)` : le statut ne change que par une transition déclarée | Sections 4 à 6 ci-dessous |
| Aucune suppression physique | `on_delete=PROTECT` partout ; annulation par statut ; référentiels avec champ `actif` | §8 « pas de suppression silencieuse » |
| Numéros métier lisibles | Clé interne `BigAutoField` + numéro métier par entreprise (`CMD-2026-000123`) généré par un modèle `Compteur` verrouillé avec `select_for_update()` | §8 numéro unique |
| Montants exacts | `DecimalField(max_digits=14, decimal_places=0)` en FCFA ; jamais de `FloatField` | §15 soldes exacts |
| Quantités | `DecimalField(max_digits=10, decimal_places=3)` + unité portée par le produit | Produits à l'unité ou au poids |
| Prix figé | `prix_unitaire` copié du catalogue sur chaque ligne de commande à la création | §7.2 |
| Fuseau horaire | `USE_TZ = True`, `TIME_ZONE = "Africa/Abidjan"` | Horodatage fiable |
| Décisions tracées | Modèle unique `Validation` (qui, quand, quoi, motif, preuve) relié aux objets par clé générique | §8 et §10 validations par un responsable |

## 2. Vue d'ensemble des relations

La commande est le pivot. Production, chargement, livraison, facture et paiement s'y rattachent, chacun avec son propre statut (principe §4).

```mermaid
erDiagram
    ENTREPRISE ||--o{ UTILISATEUR : emploie
    ENTREPRISE ||--o{ CLIENT : possede
    ENTREPRISE ||--o{ PRODUIT : catalogue
    CLIENT ||--o{ ADRESSE : livre_a
    CLIENT ||--o{ MODELE_RECURRENT : programme
    MODELE_RECURRENT ||--o{ COMMANDE : genere
    CLIENT ||--o{ COMMANDE : passe
    COMMANDE ||--|{ LIGNE_COMMANDE : contient
    PRODUIT ||--o{ LIGNE_COMMANDE : reference
    PLAN_PRODUCTION ||--|{ BESOIN_PRODUIT : regroupe
    BESOIN_PRODUIT ||--o{ SAISIE_PRODUCTION : cumule
    TOURNEE ||--|{ CHARGEMENT : contient
    COMMANDE ||--o{ CHARGEMENT : chargee_dans
    CHARGEMENT ||--|{ LIGNE_CHARGEMENT : controle
    TOURNEE ||--o{ LIVRAISON : comprend
    COMMANDE ||--o{ LIVRAISON : livree_par
    LIVRAISON ||--|{ LIGNE_LIVRAISON : detaille
    LIVRAISON ||--o{ PREUVE : justifie
    LIVRAISON ||--o{ RETOUR : genere
    FACTURE }o--o{ LIVRAISON : couvre
    CLIENT ||--o{ FACTURE : recoit
    PAIEMENT ||--|{ AFFECTATION_PAIEMENT : reparti_en
    FACTURE ||--o{ AFFECTATION_PAIEMENT : reglee_par
```

Une commande peut avoir plusieurs chargements et plusieurs livraisons : c'est ce qui permet de gérer un reliquat livré dans une seconde tournée sans dupliquer la commande.

## 3. Modèles détaillés par application

Chaque modèle hérite de `ModeleEntreprise` et de `ModeleTrace` (section 1). Ces champs communs ne sont pas répétés ci-dessous.

### 3.1 `entreprises` et `comptes`

| Modèle | Champs principaux | Contraintes |
| --- | --- | --- |
| `Entreprise` | `nom`, `slug`, `ncc` (numéro de compte contribuable), `telephone`, `adresse`, `devise` (XOF), `options` (JSON : preuves activées, GPS, double validation) | `slug` unique |
| `Utilisateur` | hérite de `AbstractUser` + `entreprise`, `telephone`, `role_principal` | Un compte par personne, désactivation au lieu de suppression |
| `Compteur` | `entreprise`, `prefixe` (CMD, TRN, FAC…), `annee`, `dernier_numero` | Unique sur (`entreprise`, `prefixe`, `annee`) |

Les rôles sont des groupes Django (Direction, Gestionnaire, Commercial, Production, Préparation, Chauffeur, Facturation, Comptabilité, Prestataire) ; les règles objet passent par `django-rules`.

**Écrans par rôle** (validé le 18 octobre 2026). Un utilisateur qui a plusieurs rôles voit l'union de leurs écrans ; il arrive sur l'écran de son rôle principal. Le contrôle est fait côté serveur (`comptes/navigation.py`) : un écran non autorisé renvoie 403.

| Rôle | Écrans de bureau | Écran de terrain | Écran d'arrivée |
| --- | --- | --- | --- |
| Direction, Gestionnaire | Tableau de bord, Commandes, Récurrentes, Clients, Production, Tournées, Facturation, Paiements, Paramètres | — | Tableau de bord |
| Commercial | Tableau de bord (limité à ses commandes), Commandes, Récurrentes, Clients | — | Tableau de bord |
| Production | Production (plan groupé uniquement) | — | Production |
| Préparation | — | Contrôle du chargement | Contrôle du chargement |
| Chauffeur, Prestataire | — | Ma tournée (ses affectations uniquement) | Ma tournée |
| Facturation | Commandes, Clients, Facturation | — | Facturation |
| Comptabilité | Tableau de bord, Clients, Facturation, Paiements | — | Paiements |

La gestion des utilisateurs est une permission individuelle (`comptes.gerer_utilisateurs`), attribuée à l'utilisateur choisi quel que soit son rôle ; elle donne accès à Paramètres.

### 3.2 `clients` et `catalogue`

| Modèle | Champs principaux | Contraintes |
| --- | --- | --- |
| `Client` | `code` (CLI-000123), `nom`, `categorie` (restaurant, supermarché, particulier, revendeur, entreprise, événement), `telephone`, `ncc`, `conditions_paiement` (comptant, fin de mois, X jours), `delai_paiement_jours`, `notes`, `actif` | `code` unique par entreprise ; détection de doublons sur nom + téléphone |
| `ContactClient` | `client`, `nom`, `fonction`, `telephone` | — |
| `Adresse` | `client`, `libelle`, `adresse`, `commune`, `repere`, `latitude`, `longitude`, `consignes`, `par_defaut` | Une seule adresse par défaut par client |
| `Produit` | `code`, `nom`, `unite` (pièce, kg, carton…), `prix_reference`, `notes_preparation`, `actif` | `code` unique par entreprise |

### 3.3 `commandes`

| Modèle | Champs principaux | Contraintes |
| --- | --- | --- |
| `ModeleRecurrent` | `client`, `adresse`, `jours_semaine` (lun…dim), `creneau`, `date_debut`, `date_fin`, `actif` | — |
| `LigneModeleRecurrent` | `modele`, `produit`, `quantite` | — |
| `Commande` | `numero`, `client`, `adresse`, `canal` (WhatsApp, téléphone, sur place, commercial, bon écrit), `recue_le`, `date_livraison`, `creneau`, `urgente`, `instructions`, `modele_recurrent` (nullable), `statut` (FSM), `motif_annulation` | `numero` unique par entreprise |
| `LigneCommande` | `commande`, `produit`, `quantite`, `prix_unitaire` (figé), `montant` (calculé) | `quantite > 0` |
| `PieceJointe` | objet lié (clé générique), `fichier`, `type` (bon de commande, photo, justificatif) | Stockage privé |
| `Validation` | objet lié (clé générique), `action` (modification, annulation, urgence, substitution, écart, exception), `demandee_par`, `validee_par`, `decision`, `motif`, `date` | Validée par un profil habilité |

### 3.4 `production`

| Modèle | Champs principaux | Contraintes |
| --- | --- | --- |
| `PlanProduction` | `date_livraison`, `creneau` (optionnel), `statut` (brouillon, validé, clôturé), `valide_par` | Unique sur (`entreprise`, `date_livraison`, `creneau`) |
| `BesoinProduit` | `plan`, `produit`, `quantite_commandee` (calculée), `quantite_a_produire` (ajustable), `quantite_produite` (cumul calculé) | Unique sur (`plan`, `produit`) |
| `SaisieProduction` | `besoin`, `lot`, `quantite`, `saisie_le`, `saisie_par`, `commentaire`, `annulee`, `motif_annulation` | Jamais modifiée : une erreur se corrige par annulation + nouvelle saisie |

### 3.5 `logistique`

| Modèle | Champs principaux | Contraintes |
| --- | --- | --- |
| `Vehicule` | `immatriculation`, `libelle`, `actif` | Optionnel (option entreprise) |
| `Prestataire` | `nom`, `telephone`, `compte` (utilisateur, nullable) | — |
| `Tournee` | `numero`, `date`, `chauffeur` (utilisateur) ou `prestataire`, `vehicule`, `statut` (FSM), `depart_le`, `fin_le` | Un chauffeur ou un prestataire, pas les deux |
| `Chargement` | `tournee`, `commande`, `ordre_passage`, `statut` (FSM), `verifie_par`, `verifie_le`, `recu_par_chauffeur`, `recu_le` | Unique sur (`tournee`, `commande`) |
| `LigneChargement` | `chargement`, `ligne_commande`, `quantite_attendue`, `quantite_preparee`, `quantite_recue_chauffeur`, `ecart` (calculé) | — |
| `Livraison` | `chargement`, `commande`, `statut` (FSM), `arrivee_le`, `receptionnaire_nom`, `receptionnaire_fonction`, `motif_echec`, `commentaire`, `latitude`, `longitude`, `reportee_au` | Une livraison par chargement |
| `LigneLivraison` | `livraison`, `ligne_commande`, `quantite_prevue`, `quantite_livree`, `substitution_produit` (nullable) | `quantite_livree <= quantite_prevue` sauf validation |
| `Preuve` | `livraison`, `type` (photo bordereau, signature, code, GPS, numéro bordereau, autre), `fichier`, `valeur`, `capturee_le` | Au moins une preuve si l'option est obligatoire pour la catégorie de client |
| `AccordClient` | `livraison`, `objet` (partielle, substitution), `nom_client`, `moyen` (oral, signature, écrit), `preuve` | Obligatoire pour livraison partielle ou substitution |
| `Retour` | `livraison`, `produit`, `quantite`, `motif`, `etat` (revendable, à contrôler, abîmé), `decision`, `decide_par` | — |
| `Reliquat` | `commande_origine`, `ligne_commande`, `quantite`, `nouvelle_date`, `traite` | Rattaché à une prochaine tournée |

### 3.6 `facturation` et `paiements`

| Modèle | Champs principaux | Contraintes |
| --- | --- | --- |
| `Facture` | `numero_interne`, `client`, `livraisons` (M2M), `type_document` (FNE, autre document), `motif_sans_fne`, `numero_fne`, `date_document`, `montant_ht`, `montant_ttc`, `fichier`, `echeance`, `statut_paiement` (calculé), `choix_fait_par`, `choix_fait_le` | Choix FNE sans effet sur le statut de livraison |
| `Paiement` | `client`, `montant`, `date`, `mode` (espèces, virement, chèque, Mobile Money, autre), `reference`, `justificatif`, `annule`, `motif_annulation` | `montant > 0` |
| `AffectationPaiement` | `paiement`, `facture`, `montant` | Somme des affectations ≤ montant du paiement |

Le solde d'une facture = `montant_ttc` − somme des affectations non annulées. Le statut de paiement (non payé, partiel, payé, en retard) est calculé, jamais saisi à la main.

## 4. Machine à états — Commande

La commande ne passe en livraison que lorsque le chauffeur a confirmé le chargement. Les statuts aval (livrée, partielle, anomalie) sont posés par le système à partir de la livraison, jamais à la main.

```mermaid
stateDiagram-v2
    [*] --> brouillon : saisie manuelle
    [*] --> a_confirmer : génération récurrente
    brouillon --> a_confirmer : soumettre
    a_confirmer --> confirmee : confirmer
    confirmee --> a_planifier : inclure au plan
    a_planifier --> en_preparation : plan validé
    en_preparation --> prete_chargement : quantités disponibles
    prete_chargement --> en_livraison : départ tournée
    en_livraison --> livree : livraison complète
    en_livraison --> partiellement_livree : livraison partielle
    en_livraison --> en_anomalie : échec ou refus
    partiellement_livree --> livree : reliquat livré
    en_anomalie --> a_planifier : nouvelle tentative
    en_anomalie --> annulee : abandon validé
    brouillon --> annulee : annuler
    a_confirmer --> annulee : annuler
    confirmee --> annulee : annuler avec validation
    a_planifier --> annulee : annuler avec validation
    en_preparation --> annulee : annuler avec validation
    prete_chargement --> annulee : annuler avec validation
    livree --> [*]
    annulee --> [*]
```

| Transition | De → vers | Déclenchée par | Condition |
| --- | --- | --- | --- |
| `soumettre` | brouillon → a_confirmer | Commercial, gestionnaire | Client, adresse, date de livraison et au moins une ligne |
| `generer_du_jour` | (aucun) → a_confirmer | Système (tâche Celery chaque soir) | Modèle récurrent actif pour le jour J+1 |
| `confirmer` | a_confirmer → confirmee | Commercial, gestionnaire | Confirmation client enregistrée ; si urgente, `Validation` d'urgence approuvée |
| `inclure_au_plan` | confirmee → a_planifier | Système | Ajout au `PlanProduction` de la date de livraison |
| `lancer_preparation` | a_planifier → en_preparation | Système, à la validation du plan | Plan validé par le responsable de production |
| `marquer_prete` | en_preparation → prete_chargement | Gestionnaire, responsable production | Quantités réservées disponibles, ou `Validation` d'exception |
| `partir_en_livraison` | prete_chargement → en_livraison | Système, au départ de la tournée | Chargement de cette commande « reçu par le chauffeur » ou exception approuvée |
| `cloturer_livree` | en_livraison → livree | Système | Livraison au statut livrée, toutes quantités remises |
| `cloturer_partielle` | en_livraison → partiellement_livree | Système | Livraison partielle + `AccordClient` + `Reliquat` créé |
| `signaler_anomalie` | en_livraison → en_anomalie | Système | Livraison échouée, refusée ou client absent |
| `relancer` | en_anomalie → a_planifier | Gestionnaire | Nouvelle date et consigne saisies |
| `annuler` | brouillon, a_confirmer → annulee | Créateur, gestionnaire | Motif obligatoire |
| `annuler` | confirmee … prete_chargement → annulee | Gestionnaire, direction | Motif + `Validation` ; alerte production si le plan est validé |

Modifier une commande n'est pas une transition : c'est autorisé jusqu'à `prete_chargement`. À partir de `confirmee`, la modification exige une `Validation` et recalcule le besoin de production. Aucune annulation n'est possible une fois la tournée partie : il faut passer par l'anomalie.

## 5. Machine à états — Chargement

Un chargement n'est « reçu » que par une action faite depuis le compte du chauffeur affecté à la tournée : le préparateur ne peut jamais poser ce statut (§10).

```mermaid
stateDiagram-v2
    [*] --> a_preparer : commande affectée à la tournée
    a_preparer --> en_verification : commencer le contrôle
    en_verification --> verifiee_preparation : tout est conforme
    en_verification --> ecart_constate : quantité différente
    ecart_constate --> en_verification : complément apporté
    ecart_constate --> verifiee_preparation : exception validée
    verifiee_preparation --> recue_chauffeur : le chauffeur confirme
    verifiee_preparation --> ecart_constate : le chauffeur conteste
    recue_chauffeur --> [*]
```

| Transition | De → vers | Déclenchée par | Condition |
| --- | --- | --- | --- |
| `commencer_verification` | a_preparer → en_verification | Préparateur | — |
| `valider_preparation` | en_verification → verifiee_preparation | Préparateur | Toutes les lignes cochées et `quantite_preparee = quantite_attendue` |
| `constater_ecart` | en_verification → ecart_constate | Préparateur | Au moins une ligne en écart, quantité saisie |
| `completer` | ecart_constate → en_verification | Préparateur | Marchandise complétée |
| `accepter_exception` | ecart_constate → verifiee_preparation | Gestionnaire | `Validation` d'exception avec motif ; les quantités réellement chargées font foi |
| `confirmer_reception` | verifiee_preparation → recue_chauffeur | Chauffeur affecté uniquement | `request.user == tournee.chauffeur` et `quantite_recue_chauffeur` saisie sur chaque ligne |
| `contester` | verifiee_preparation → ecart_constate | Chauffeur affecté | Quantité reçue différente, motif obligatoire |

### Statut de la tournée

La clôture du chargement et le départ se gèrent au niveau de la `Tournee`, qui regroupe plusieurs chargements.

```mermaid
stateDiagram-v2
    [*] --> planifiee
    planifiee --> en_chargement : premier contrôle commencé
    en_chargement --> depart_autorise : tous les chargements reçus ou exception validée
    depart_autorise --> en_cours : le chauffeur démarre
    en_cours --> terminee : toutes les livraisons traitées
    terminee --> [*]
```

Au départ (`en_cours`), le système fige l'heure de départ et la liste des commandes chargées, puis fait passer chaque commande concernée à `en_livraison`. Le récapitulatif exigé par le §10 (attendues, vérifiées, manquantes, reçues) se calcule par simple comptage des statuts de chargement.

## 6. Machine à états — Livraison

Une livraison ne se clôture qu'avec les quantités réellement remises et la preuve exigée pour la catégorie du client. Un échec impose un motif, et une livraison partielle impose un accord client.

```mermaid
stateDiagram-v2
    [*] --> en_attente : départ de la tournée
    en_attente --> sur_place : arrivée chez le client
    sur_place --> livree : quantités complètes et preuve
    sur_place --> partiellement_livree : accord client et reliquat
    sur_place --> echouee : motif obligatoire
    en_attente --> echouee : non effectuée, motif
    echouee --> reportee : nouvelle date fixée
    livree --> [*]
    partiellement_livree --> [*]
    reportee --> [*]
```

| Transition | De → vers | Déclenchée par | Condition |
| --- | --- | --- | --- |
| `arriver` | en_attente → sur_place | Chauffeur | Heure et position GPS enregistrées (GPS si l'option est activée) |
| `livrer` | sur_place → livree | Chauffeur | `quantite_livree = quantite_prevue` sur chaque ligne + preuves obligatoires présentes + nom du réceptionnaire |
| `livrer_partiellement` | sur_place → partiellement_livree | Chauffeur | Au moins une ligne inférieure au prévu + `AccordClient` + preuve ; le système crée le `Reliquat` |
| `echouer` | sur_place ou en_attente → echouee | Chauffeur | Motif : client absent, refus, adresse incorrecte, marchandise manquante, retard, véhicule, autre |
| `reporter` | echouee → reportee | Gestionnaire | Nouvelle date et consigne ; la commande repasse à `a_planifier` |

La preuve obligatoire est vérifiée par une condition FSM qui lit `Entreprise.options`, par exemple `{"restaurant": ["photo_bordereau"], "supermarche": ["photo_bordereau", "receptionnaire"]}`. Pour le MVP, la photo du bordereau ou le nom du réceptionnaire suffisent ; signature, code et GPS s'activent par catégorie sans changer le code.

Les retours ne sont pas un statut. Un `Retour` (produit, quantité, motif, état) peut être créé depuis une livraison livrée, partielle ou échouée ; il notifie le gestionnaire, qui enregistre sa décision.

## 7. Enchaînement des statuts entre objets

Les effets en cascade passent par une couche `services.py` par application, exécutée dans `transaction.atomic()`. On n'utilise pas les signaux Django : un service rend la chaîne lisible, testable, et l'annule en entier en cas d'erreur.

| Événement | Effet automatique | Service |
| --- | --- | --- |
| Commande confirmée | Ajout au `PlanProduction` de la date, `BesoinProduit` recalculé, commande → `a_planifier` | `production.services.integrer_commande()` |
| Commande modifiée ou annulée après confirmation | `BesoinProduit` recalculé, alerte au responsable de production | `production.services.recalculer_besoin()` |
| Plan de production validé | Commandes du plan → `en_preparation` | `production.services.valider_plan()` |
| Nouvelle `SaisieProduction` | Cumul produit mis à jour, alerte si le disponible reste inférieur au besoin | `production.services.enregistrer_saisie()` |
| Commande ajoutée à une tournée | Création du `Chargement` et de ses lignes (`quantite_attendue` = quantités commandées) | `logistique.services.affecter_commande()` |
| Tournée démarrée | Liste figée, commandes → `en_livraison`, une `Livraison` en `en_attente` par chargement | `logistique.services.demarrer_tournee()` |
| Livraison livrée | Commande → `livree` (ou reste partielle si un reliquat est ouvert) ; commande ajoutée à la file « à facturer » | `logistique.services.cloturer_livraison()` |
| Livraison partielle | `Reliquat` créé, commande → `partiellement_livree` | idem |
| Livraison échouée | Commande → `en_anomalie`, notification au gestionnaire | idem |
| Toutes les livraisons d'une tournée traitées | Tournée → `terminee` | idem |
| Choix FNE ou autre document | `Facture` créée et liée aux livraisons ; aucun effet sur les statuts de livraison | `facturation.services.enregistrer_choix()` |
| Paiement affecté | Solde et statut de paiement de la facture recalculés | `paiements.services.affecter_paiement()` |

Règle de base : une vue appelle un service, le service appelle les transitions FSM. Une vue ne modifie jamais un statut directement.

## 8. Points à valider avant de coder

Ces choix de modélisation dépendent des arbitrages du §23. Chacun modifie un modèle ou une transition précise.

- [x] Contrôle du chargement par ligne de produit (modèle actuel, `LigneChargement`) ou par commande entière seulement : par ligne (voir 8.3)
- [x] Double validation imposée aussi aux prestataires externes, ou preuve transmise par le gestionnaire à leur place : les deux selon le cas (voir 8.3)
- [x] Sort d'une commande récurrente non confirmée à l'heure limite : maintien en `a_confirmer` avec alerte (voir 8.1)
- [x] Heure limite de confirmation des récurrentes et heure de génération : génération la veille à 18 h, limite à 20 h, réglables par entreprise (voir 8.1)
- [x] Profils autorisés à valider les modifications, les urgences et les annulations : Direction et Gestionnaire (voir 8.1)
- [x] Preuves obligatoires par catégorie de client : photo du bordereau ou nom du réceptionnaire par défaut, réglable par catégorie (voir 8.4)
- [x] Une facture peut-elle couvrir plusieurs livraisons (modèle actuel, M2M) ou une seule : plusieurs, du même client (voir 8.5)
- [x] TVA appliquée et produits exonérés, pour fixer `montant_ht` / `montant_ttc` : taux par produit, 0 % en attendant la confirmation de la comptabilité (voir 8.5)
- [x] Quantités entières uniquement ou décimales (vente au poids) : décimales seulement pour les produits vendus au kg (voir 8.1)

### 8.1 Décisions validées le 18 octobre 2026 (Sprint 2)

| Sujet | Décision |
| --- | --- |
| Validation des modifications après confirmation, des urgences et des annulations tardives | Direction et Gestionnaire |
| Quantités | Décimales autorisées uniquement si l'unité du produit est le kg ; entières sinon |
| Récurrentes : heures | Génération la veille à 18 h 00, heure limite de confirmation 20 h 00, réglables par entreprise |
| Récurrente non confirmée à l'heure limite | Reste `a_confirmer`, avec alerte ; elle n'est pas intégrée au plan de production |
| « Pas de livraison demain » (maquette 11) | Transition `annuler`, motif « Pas de livraison » |
| Confirmation client | Tracée par l'auteur et l'heure de la transition `confirmer` (historique), avec une note facultative |
| Fiche client : champs obligatoires | Nom, catégorie, téléphone ; NCC facultatif |
| Doublons de clients (même nom et même téléphone) | Avertissement, création possible en confirmant |
| Droits sur les clients (19 octobre 2026) | Lecture : Direction, Gestionnaire, Commercial, Facturation, Comptabilité. Création et ajout d'une adresse : Direction, Gestionnaire, Commercial. Choix de l'adresse par défaut, retrait d'une adresse, modification et désactivation : Direction, Gestionnaire |
| Auto-validation (19 octobre 2026) | Interdite : l'auteur d'une demande (modification, annulation, urgence…) ne peut ni l'accepter ni la refuser ; un autre responsable décide |
| « Pas de livraison » (19 octobre 2026) | Possible aussi pour le Commercial, sur les commandes générées par un modèle récurrent |
| Liste des commandes (19 octobre 2026) | Onglet « Brouillons » ajouté après « Toutes » |
| Créneaux de livraison | Liste réglable par entreprise ; par défaut 06h–08h, 08h–10h, 10h–12h, 16h–18h |
| Prix du catalogue | Prix affiché aux clients ; le traitement de la TVA est fixé au Sprint 6 (à confirmer avec la comptabilité) |
| Arrondi d'un montant de ligne (quantité × prix) | Au franc le plus proche, la moitié vers le haut |
| Gestion du catalogue et des modèles récurrents | Import Excel et administration Django (Direction, Gestionnaire) en attendant des écrans dédiés ; produits dans Paramètres et commandes récurrentes dans la fiche client depuis (§8.6) |
| Import initial | Fichiers de Mie Doré s'ils sont fournis, sinon modèle Excel à remplir |
| Alerte « commande urgente » | Repère « URGENTE » et filtre dans la liste, demande de validation créée automatiquement ; notification réelle au Sprint 6 |

### 8.2 Décisions validées le 20 octobre 2026 (Sprint 3 — production)

| Sujet | Décision |
| --- | --- |
| Quantités d'un besoin (§9 du cahier des charges) | **Commandée** : somme des commandes confirmées du plan (hors annulées). **À produire** : saisie par le responsable. **Produite** : cumul des saisies non annulées. **Manquante** : à produire − produite, si positif. **Réservée** : quantités des commandes déjà « prêtes au chargement ». **Disponible** : produite − réservée |
| Valeur de départ de « à produire » | Égale au commandé. Le responsable ajuste ; la **marge** affichée est la différence. Si le commandé change, la marge est conservée et « à produire » suit |
| Découpage du plan | Un plan par date de livraison, sans créneau pour l'instant |
| Validation du plan | Production, Gestionnaire, Direction |
| Saisie des fournées | Production, Gestionnaire |
| Commande confirmée après validation du plan | Intégrée au plan validé, passe directement « En préparation » ; besoin recalculé ; bandeau d'alerte sur le plan |
| Report de la date de livraison (20 octobre 2026) | Une commande « En préparation » reportée vers un plan non validé revient « À planifier » (transition système `replanifier`) ; une commande « À planifier » reportée vers un plan validé passe « En préparation » |
| Corrections après validation (§23) | Modifier « à produire » : Production, Gestionnaire, Direction, tracé, sans validation. Annuler une saisie (motif obligatoire) : son auteur ou un responsable ; une saisie n'est jamais modifiée |
| Commande « prête au chargement » | Quand, pour chacun de ses produits, le disponible couvre sa quantité ; une commande ou tout le plan à la fois (ordre des créneaux). Sinon, validation d'exception par un autre responsable. Par Production ou Gestionnaire (§4) |
| Clôture du plan | Manuelle, par un responsable, quand la production du jour est terminée ; bloque les nouvelles saisies et l'annulation des saisies existantes |
| Alertes du responsable de production | À l'écran (bandeau du plan, pastilles « Manque » et « À lancer », compteur sur le menu Production) ; envoi réel avec les notifications (Sprint 6) |
| Fiche atelier | Page HTML imprimable ; PDF avec les autres documents (Sprint 6) |
| Numéro de lot | Texte libre, prérempli « Lot N+1 » |

### 8.3 Décisions validées le 26 octobre 2026 (Sprint 4 — chargement et tournées)

| Sujet | Décision |
| --- | --- |
| Contrôle du chargement | Par ligne de produit (maquette 3, `LigneChargement`) |
| Prestataires externes | Avec un compte ComandFlow : il confirme lui-même la réception, comme un chauffeur. Sans compte : le gestionnaire saisit la réception à sa place, tracée, avec la validation d'un autre responsable |
| Commandes affectables à une tournée | Seulement « Prête au chargement », de la date de la tournée ; les reliquats arrivent au Sprint 5 |
| Création des tournées et affectation | Gestionnaire, Direction |
| Contrôle du chargement (préparateur) | Préparation, Gestionnaire |
| Motifs d'écart au chargement | Production insuffisante, Produit abîmé, Autre (texte libre) |
| Départ avec des commandes non reçues | Bloqué ; le gestionnaire retire la commande de la tournée, ou fait accepter une exception par un autre responsable |
| Retrait d'une commande avant le départ | Nouvel état de chargement « Retiré » ; la commande redevient affectable ; historique conservé |
| Écart accepté par exception | La commande ne change pas ; les quantités réellement chargées sont enregistrées et serviront de « prévu » pour la livraison (Sprint 5) |
| Ordre de passage | Proposition : tri par créneau puis par commune ; le gestionnaire réordonne. Carte reportée au Sprint 5 |
| Numéro de tournée | `TRN-AAAA-000123` (comme les commandes) |
| Véhicule | Facultatif ; véhicules gérés dans l'administration |
| Suivi « en temps réel » (§10) | Écran Tournées rafraîchi toutes les 30 secondes |
| Modification d'une tournée partie (§11) | Reportée au Sprint 5 ; au Sprint 4, une tournée partie est figée |
| Demandes d'écart (30 octobre 2026) | Une seule demande d'écart en attente par chargement ; après un nouveau comptage, l'ancienne demande est refusée avant d'en faire une nouvelle |
| Exception de départ (30 octobre 2026) | Demandée par le Gestionnaire, décidée par un autre responsable (Direction ou Gestionnaire) |
| Commande dans une tournée (30 octobre 2026) | Ni annulation ni modification tant qu'elle est dans une tournée : la retirer d'abord ; une demande antérieure peut être refusée, mais n'est acceptée qu'après le retrait |
| Maquettes | Sprint 4 : maquettes 3, 4 (réception par le chauffeur) et 14 ; Sprint 5 : maquettes 5 et 6 |

### 8.4 Décisions validées le 1er novembre 2026 (Sprint 5 — livraisons)

| Sujet | Décision |
| --- | --- |
| Preuves obligatoires | Par défaut, pour toutes les catégories de client : photo du bordereau **ou** nom du réceptionnaire. Réglable par catégorie dans `Entreprise.options` (signature, GPS…) sans changer le code |
| Résultats proposés au chauffeur (maquette 6) | Quatre choix : Livrée, Partielle, Refusée, Client absent. « Refusée » ouvre la liste des motifs du §12.3 : refus, adresse incorrecte, marchandise manquante, retard, problème de véhicule, autre |
| Report d'une livraison échouée | Réservé au Gestionnaire (transition `reporter`, §6) ; le chauffeur ne reporte pas lui-même |
| Quantité livrée supérieure au prévu | Interdite au MVP |
| Substitution de produit | Reportée après le MVP ; le champ `substitution_produit` reste vide |
| Reliquat | Créé par le système à la livraison partielle. Le Gestionnaire fixe la nouvelle date et l'affecte à une tournée ; le reliquat est ajouté au besoin du plan de production de cette date |
| Client qui renonce au reliquat | « Solder le reliquat » : motif et validation d'un autre responsable ; la commande passe « Livrée » |
| Échec puis report | La commande revient « À planifier » à la nouvelle date et est entièrement reproduite (nouveau besoin dans le plan de cette date) |
| Abandon d'une commande en anomalie | Gestionnaire ou Direction, avec motif et validation d'un autre responsable (comme les annulations tardives, 8.1) |
| Retours : déclaration | Par le chauffeur sur place, ou par le gestionnaire au retour au dépôt ; depuis une livraison livrée, partielle ou échouée |
| Retours : décision | Gestionnaire ou Direction. Décisions possibles : remise en vente, destruction, avoir à étudier (l'avoir lui-même relève du Sprint 6) |
| Modification d'une tournée partie (§11) | Au Sprint 5, seul l'ordre des arrêts restants peut être modifié. Réaffecter une commande ou ajouter une urgence (nouveau contrôle du chargement) est reporté ; l'urgence part dans une nouvelle tournée (lot B3, §8.6) |
| Incident de tournée (maquette 5) | Objet `Incident` rattaché à la tournée : type (panne, accident, autre), commentaire, heure ; signalé au gestionnaire, sans effet sur les statuts |
| Code client à usage unique | Désactivé au Sprint 5 (il faut un canal d'envoi, Sprint 6). Signature et GPS disponibles en option |
| Prestataire sans compte | Le gestionnaire saisit la livraison à sa place, tracée, avec la validation d'un autre responsable (comme la réception, 8.3) |
| PWA | Installable ; pas de travail hors connexion au MVP (phase 2, §17 et §21). Service worker écrit à la main (pas de Workbox, qui demande Node) : cache des fichiers statiques et page de repli |
| Reliquat affectable (3 novembre 2026) | Dès que sa nouvelle date est fixée et égale à celle de la tournée, sans contrôle de disponibilité ; le préparateur le compte au chargement comme une commande |
| Reliquat qui échoue (3 novembre 2026) | Le reliquat reste ouvert, la commande reste « Partiellement livrée » ; le gestionnaire fixe une nouvelle date ou le solde |
| Reliquat livré partiellement (3 novembre 2026) | Un nouveau reliquat remplace l'ancien pour la quantité manquante ; la commande reste « Partiellement livrée » |
| Reliquat et production (3 novembre 2026) | Compté dans le « commandé » du plan de sa nouvelle date, tant qu'il n'est pas soldé |

### 8.5 Décisions validées le 4 novembre 2026 (Sprint 6 — facturation, paiements, pilotage)

| Sujet | Décision |
| --- | --- |
| TVA | Prix du catalogue TTC. Un taux de TVA par produit, réglé dans l'administration, à 0 % tant que la comptabilité de Mie Doré n'a pas confirmé ; HT = TTC ÷ (1 + taux). À confirmer avec la comptabilité |
| Facture et livraisons | Une facture (ou un autre document) peut couvrir plusieurs livraisons, toutes du même client (maquette 15) |
| Choix FNE ou autre document | Facturation, Gestionnaire, Direction ; la Comptabilité consulte |
| FNE : pièces exigées | Le numéro FNE est obligatoire à l'enregistrement ; le PDF peut être joint plus tard, avec une alerte « document manquant » en attendant (§16.1) |
| Autre document | Types : Reçu, Bon de livraison valorisé, Autre ; motif obligatoire. ComandFlow ne fabrique jamais un document qui imite une FNE |
| Montant facturé | Quantités livrées × prix figé de la ligne de commande. Les retours ne sont pas déduits automatiquement ; l'avoir est une procédure distincte, hors MVP (§12.3) : une erreur se corrige en annulant le document puis en en émettant un nouveau |
| Annulation d'un document | Comptabilité ou Direction, motif obligatoire. Pour une FNE, la correction sur le portail de la DGI reste à faire à la main ; ComandFlow le rappelle |
| Échéance | Calculée selon les conditions du client (comptant : date du document ; fin de mois : dernier jour du mois ; X jours : date + X), modifiable. Les « bons à payer de fin de mois » correspondent au relevé mensuel du client |
| Statut « contesté / à vérifier » | Marquage manuel par la Comptabilité, avec motif ; il s'ajoute au statut de paiement calculé (non payé, partiel, payé, en retard) sans le remplacer |
| Paiements | Enregistrés par la Comptabilité, le Gestionnaire et la Direction. Un montant non affecté reste en avance du client, affectable plus tard. Annulation par la Comptabilité ou la Direction, motif obligatoire |
| Notifications | Dans l'application seulement au MVP (cloche et résumé quotidien) ; e-mail quand un serveur d'envoi sera configuré, WhatsApp en phase 3 (§21). Le code client à usage unique reste désactivé |
| Tableau de bord du Commercial | Chiffres limités aux commandes qu'il a créées, sans les créances |
| Écran Paramètres (maquette 17) | Reste « en préparation » ; les réglages (dont les preuves exigées) restent dans l'administration Django |

### 8.6 Décisions validées le 12 novembre 2026 (après la recette — alertes, mots de passe)

| Sujet | Décision |
| --- | --- |
| Commande nouvelle (§16.1) | Pas de notification à chaque commande : pastille du menu Commandes avec le nombre de commandes « À confirmer », pour la Direction, le Gestionnaire et le Commercial |
| Décision sur une demande | L'auteur de la demande est notifié quand elle est acceptée ou refusée (type « Décision ») |
| Commande non prête | Après « Marquer les commandes prêtes », celles restées en préparation faute de disponible sont signalées au Gestionnaire |
| Tournée non partie | Tournée du jour pas encore partie au début de son premier créneau : notification au Gestionnaire, avec le nombre de commandes non reçues, une fois par tournée |
| Livraison en retard | Livraison non traitée à la fin de son créneau (ou d'une tournée d'un jour passé) : notification au Gestionnaire, une fois par livraison |
| Facture à traiter | Notification quotidienne au service Facturation (heure du résumé) : livraisons à facturer et documents sans PDF, seulement s'il y en a |
| Résumé quotidien | Complété par la production du jour (produits complets sur produits à produire) et les livraisons de la veille (livrées, partielles, en échec) |
| Preuve de livraison manquante | Pas d'alerte : une livraison ne peut pas être clôturée sans les preuves exigées |
| Mot de passe oublié (lot B1) | Réinitialisé par le Gestionnaire ou la Direction depuis l'application ; pas d'envoi par e-mail ni par SMS pour l'instant |
| Écran Paramètres (maquette 17) | Livré (remplace la décision 8.5) : comptes, preuves exigées, heures et créneaux. Les autres réglages restent dans l'administration |
| Gestion des comptes | Direction et Gestionnaire par leur rôle, ou un autre profil par la permission individuelle « gérer les utilisateurs ». « Ajouter un utilisateur » (pas d'invitation) : mot de passe provisoire affiché une seule fois, à changer à la première connexion. Comptes des prestataires : avec leur fiche, dans l'administration |
| Comptes sensibles | Seule la Direction crée, réinitialise ou désactive un compte Direction ou Comptabilité. Personne n'agit sur son propre compte depuis l'écran. Aucun compte supprimé : désactivé |
| Code de vérification perdu | Une réinitialisation faite par la Direction efface aussi le code ; la personne le réactive à sa prochaine connexion. Toute réinitialisation lève le blocage après échecs |
| Grille des preuves | Par catégorie : moyens cochés et règle « au moins un » (une exigence à plusieurs moyens) ou « tous » (une exigence par moyen) ; au moins un moyen par catégorie |
| Interrupteurs de la maquette 17 (double validation, GPS continu, prestataires) | Non proposés : les règles des décisions 8.3 et 8.4 sont affichées en lecture seule. Le suivi GPS continu reste une question ouverte (§23) |
| Heures et créneaux | Génération des récurrentes, heure limite (après la génération), résumé quotidien ; créneaux au format « 06h–08h », sans doublon |
| Produits dans Paramètres (18 novembre 2026) | Création, modification (code, nom, unité, prix TTC, TVA, notes) et désactivation ou réactivation depuis l'écran Paramètres, par la Direction et le Gestionnaire (remplace la décision 8.1 « administration seulement » ; l'administration reste possible). Un prix modifié ne vaut que pour les nouvelles commandes (prix figé). Historique des produits conservé (`HistoriqueProduit`) ; « Historique des prix » de chaque produit affiché dans Paramètres (lot B9, 25 novembre 2026) : prix successifs du plus récent au plus ancien, avec date et auteur, changements de prix seulement ; pour un produit antérieur au suivi, mention « Historique tenu depuis le 18/11/2026 ». Unités inchangées (pièce, kg, carton) en attendant la liste de Mie Doré (B9) |
| Indicatif +225 (lot B9, 23 novembre 2026) | Un numéro à 10 chiffres saisi sans indicatif (espaces, points, tirets ignorés) reçoit +225 : connexion, comptes, clients, contacts, import. Comptes : forme compacte (+2250711223344). Clients et contacts : présentation saisie gardée (« +225 07 11 22 33 44 »), forme compacte si elle dépasserait 20 caractères. Numéros déjà enregistrés non modifiés ; la détection des doublons compare les numéros complétés |
| Commandes récurrentes dans la fiche client (lot B10, 26 novembre 2026) | Maquette 18 : carte « Récurrence » (jours et créneaux des modèles actifs) et bloc « Commandes récurrentes » de la fiche client. Ajout, modification, désactivation et réactivation par la Direction et le Gestionnaire ; le Commercial voit le bloc en lecture seule (décision 8.1). Un produit retiré garde sa ligne, désactivée et affichée barrée ; la génération l'ignore. Un changement vaut pour les prochaines générations : une commande déjà générée ne change pas et se corrige dans l'écran Récurrentes. Réactivation refusée sans produit actif. L'administration reste possible |
| Urgence après le départ (lot B3, 25 novembre 2026) | Une tournée partie n'est pas modifiée : l'urgence part dans une nouvelle tournée du jour (contrôle du chargement et réception habituels), confiée à un autre livreur ou au même chauffeur. Celui-ci peut la démarrer sans avoir terminé la première : les deux tournées sont en cours en même temps. « Ma tournée » affiche la plus ancienne tournée ouverte et un bandeau « Autres tournées aujourd'hui » (statut, arrêts restants) pour passer de l'une à l'autre |
| Tournée confiée dans la journée (lot B3) | Le livreur qui a un compte (chauffeur, prestataire) est notifié dans l'application d'une tournée du jour créée pour lui ou qui lui est réaffectée ; le Gestionnaire l'appelle aussi. Une tournée d'un autre jour ne notifie pas. Cloche des notifications sur les écrans terrain ; la page Notifications s'y affiche au format téléphone, avec un retour vers l'écran du profil |
| Photo du bordereau (lot A4) | Réduite sur le téléphone avant l'envoi : 1600 px au plus sur le grand côté, JPEG qualité 0,7 ; la photo d'origine part si la réduction échoue ou n'apporte rien. Le serveur garde ses contrôles (image, 15 Mo au plus) |
