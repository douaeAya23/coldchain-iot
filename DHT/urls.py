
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
    path("incidents/<int:pk>/ack/",views.acquitter, name="ack"),
]
