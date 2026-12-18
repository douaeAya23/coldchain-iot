
from django.urls import path
from .api import Dlist, Dhtviews
from .views import latest
from . import views
from django.contrib.auth import views as auth_views

urlpatterns = [
    path("list/", Dlist, name="dht-list"),
    path("post/", Dhtviews.as_view(), name="dht-create"),
    path("latest/", latest, name="latest"),
    path("", views.dashboard, name="dashboard"),
    path("latest/json/", views.latest_json, name="latest_json"),
    path("graph_temp/", views.graph_temp, name="graph_temp"),
    path("graph_hum/", views.graph_hum, name="graph_hum"),
    path("login/", auth_views.LoginView.as_view(template_name="login.html" ), name="login"),
    path("logout/", auth_views.LogoutView.as_view(),name="logout"),
    path("incidents/", views.incidents, name="incidents"),
    path("incidents/action/", views.incident_action, name="incident_action"),
    path("incidents/<int:pk>/", views.incident_detail, name="incident_detail"),
    path("historique/json/", views.historique_json, name="historique_json"),
    path("historique/csv/", views.historique_csv, name="historique_csv"),
    path("incidents/<int:pk>/ack/",views.acquitter, name="ack"),
]
