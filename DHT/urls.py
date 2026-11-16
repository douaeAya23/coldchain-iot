
from django.urls import path
from .api import Dlist, Dhtviews
from .views import latest

urlpatterns = [
    path("list/", Dlist, name="dht-list"),
    path("post/", Dhtviews.as_view(), name="dht-create"),
    path("latest/", latest, name="latest"),
]
