from django.urls import path

from . import views, views_modeles

urlpatterns = [
    # Nom `ecran_recurrentes` : entrée du menu (comptes/navigation.py).
    path("", views.recurrentes, name="ecran_recurrentes"),
    path("action/", views.recurrentes_action, name="recurrentes_action"),
    # Commandes récurrentes gérées depuis la fiche client (lot B10, maquette 18).
    path("clients/<int:pk>/ajouter/", views_modeles.ajouter, name="client_recurrente_ajouter"),
    path("modeles/<int:pk>/modifier/", views_modeles.modifier, name="client_recurrente_modifier"),
    path(
        "modeles/<int:pk>/desactiver/",
        views_modeles.changer_activite,
        {"actif": False},
        name="client_recurrente_desactiver",
    ),
    path(
        "modeles/<int:pk>/reactiver/",
        views_modeles.changer_activite,
        {"actif": True},
        name="client_recurrente_reactiver",
    ),
]
