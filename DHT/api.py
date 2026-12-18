
from .models import Dht11
from .serializers import DHT11serialize

from rest_framework.decorators import api_view
from rest_framework import generics
from rest_framework.response import Response

from rest_framework.decorators import permission_classes
from rest_framework.permissions import IsAuthenticated
from django.db import transaction
from .services import traiter_mesure


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def Dlist(request):
    all_data = Dht11.objects.order_by("date", "pk")
    data = DHT11serialize(all_data, many=True).data
    return Response({"data": data})


class Dhtviews(generics.CreateAPIView):
    queryset = Dht11.objects.all()
    serializer_class = DHT11serialize

    def perform_create(self, serializer):
        # Enregistrer les donnees dans SQLite
        with transaction.atomic():
            data = serializer.save()
            traiter_mesure(data)
