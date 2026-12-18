from django.contrib import admin
from DHT import models


@admin.register(models.Dht11)
class Dht11Admin(admin.ModelAdmin):
    list_display = ("id", "temperature", "humidity", "date", "incident")
    readonly_fields = ("date", "incident")
    list_filter = ("date",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(models.Incident)
class IncidentAdmin(admin.ModelAdmin):
    list_display = ("id", "debut", "fin", "en_cours", "compteur_mesures", "ack1", "ack2", "ack3")
    list_filter = ("en_cours",)
    readonly_fields = (
        "debut", "fin", "en_cours", "temperature_min", "temperature_max",
        "duree", "compteur_mesures", "seuil_min", "seuil_max",
        "ack1", "ack2", "ack3", "message1", "message2", "message3"
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(models.Operateur)
class OperateurAdmin(admin.ModelAdmin):
    list_display = ("user", "role", "telephone")


@admin.register(models.Configuration)
class ConfigurationAdmin(admin.ModelAdmin):
    fields = ("temperature_min", "temperature_max")

    def has_add_permission(self, request):
        return super().has_add_permission(request) and not models.Configuration.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(models.JournalIncident)
class JournalIncidentAdmin(admin.ModelAdmin):
    list_display = ("incident", "date", "type", "auteur", "role")
    list_filter = ("type", "role")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
