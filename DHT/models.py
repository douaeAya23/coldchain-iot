from django.db import models
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db.models import Q, F

class Dht11(models.Model):
    temperature = models.FloatField(null=True)
    humidity = models.FloatField(null=True)
    date = models.DateTimeField(auto_now_add=True, db_index=True)
    incident = models.ForeignKey(
        "Incident", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="mesures"
    )

    def __str__(self):
        return f"{self.temperature} °C / {self.humidity} %"

class Incident(models.Model):
    debut = models.DateTimeField()
    fin = models.DateTimeField(null=True, blank=True)
    en_cours = models.BooleanField(default=True)

    temperature_min = models.FloatField()
    temperature_max = models.FloatField()

    ack1 = models.BooleanField(default=False)
    ack2 = models.BooleanField(default=False)
    ack3 = models.BooleanField(default=False)

    message1 = models.TextField(blank=True)
    message2 = models.TextField(blank=True)
    message3 = models.TextField(blank=True)

    duree = models.DurationField(null=True, blank=True)
    compteur_mesures = models.PositiveIntegerField(default=0)
    seuil_min = models.FloatField(default=2)
    seuil_max = models.FloatField(default=8)

    class Meta:
        ordering = ["-debut"]
        constraints = [
            models.UniqueConstraint(
                fields=["en_cours"], condition=Q(en_cours=True),
                name="dht_un_seul_incident_ouvert"
            )
        ]

    def __str__(self):
        return f"Incident #{self.pk}"

    def cloturer(self, instant):
        if self.en_cours:
            self.fin = instant
            self.duree = instant - self.debut
            self.en_cours = False
            self.save(update_fields=["fin", "duree", "en_cours"])


class Operateur(models.Model):

    class Role(models.TextChoices):
        TECH = "TECH", "Technical Fridge Manager"
        MANAGER = "MANAGER", "Fridge Manager"
        CEO = "CEO", "CEO"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE
    )

    role = models.CharField(
        max_length=10,
        choices=Role.choices,
        unique=True
    )

    telephone = models.CharField(max_length=25)

    token_telegram = models.CharField(
        max_length=200,
        blank=True
    )

    chat_id_telegram = models.CharField(
        max_length=50,
        blank=True
    )

    def __str__(self):
        return self.user.username


    
class Configuration(models.Model):
    temperature_min = models.FloatField(default=2)
    temperature_max = models.FloatField(default=8)

    class Meta:
        verbose_name = "Configuration du réfrigérateur"
        verbose_name_plural = "Configuration du réfrigérateur"
        constraints = [
            models.CheckConstraint(
                condition=Q(id=1), name="dht_configuration_unique"
            ),
            models.CheckConstraint(
                condition=Q(temperature_min__lt=F("temperature_max")),
                name="dht_seuils_valides"
            )
        ]

    def clean(self):
        if self.temperature_min is not None and self.temperature_max is not None:
            if not self.temperature_min < self.temperature_max:
                raise ValidationError("Le seuil minimum doit être inférieur au maximum.")

    @classmethod
    def actuelle(cls):
        return cls.objects.get_or_create(pk=1)[0]

    def __str__(self):
        return f"{self.temperature_min:g} à {self.temperature_max:g} °C"


class JournalIncident(models.Model):
    class Type(models.TextChoices):
        OUVERTURE = "OUVERTURE", "Ouverture"
        CLOTURE = "CLOTURE", "Clôture"
        ACK = "ACK", "Acquittement"
        COMMENTAIRE = "COMMENTAIRE", "Commentaire"
        ALERTE = "ALERTE", "Alerte"

    incident = models.ForeignKey(
        Incident, on_delete=models.CASCADE, related_name="journal"
    )
    operateur = models.ForeignKey(
        Operateur, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="journal"
    )
    auteur = models.CharField(max_length=200, default="Système")
    role = models.CharField(max_length=10, blank=True)
    type = models.CharField(max_length=15, choices=Type.choices)
    message = models.TextField(blank=True)
    date = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["date", "pk"]

    def __str__(self):
        return f"{self.get_type_display()} — incident #{self.incident_id}"
