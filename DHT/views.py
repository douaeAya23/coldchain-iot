
from django.shortcuts import render
from .models import Dht11

def latest(request):
    mesure = Dht11.objects.order_by("-id").first()
    return render(request, "latest.html", {"mesure": mesure})
