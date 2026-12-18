import csv
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponse, HttpResponseBadRequest, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.http import require_GET, require_POST

from .models import Configuration, Dht11, Incident, JournalIncident, Operateur


ROLES = {"TECH": 1, "MANAGER": 2, "CEO": 3}
METRIQUES = {"temperature": "°C", "humidity": "%"}


def _profil(request):
    return Operateur.objects.filter(user=request.user).first()


@login_required
def latest(request):
    mesure = Dht11.objects.order_by("-id").first()
    return render(request, "latest.html", {"mesure": mesure})


@login_required
def dashboard(request):
    return render(request, "dashboard.html", {"profil": _profil(request)})


@login_required
@require_GET
def latest_json(request):
    last = Dht11.objects.order_by("-date", "-pk").values(
        "temperature", "humidity", "date"
    ).first()
    config = Configuration.actuelle()
    profil = _profil(request)
    incident = Incident.objects.filter(en_cours=True).first()
    actif = None
    if incident:
        n = ROLES.get(profil.role) if profil else None
        actif = {
            "id": incident.pk,
            "debut": incident.debut.isoformat(),
            "compteur": incident.compteur_mesures,
            "ack1": incident.ack1,
            "ack2": incident.ack2,
            "ack3": incident.ack3,
            "peut_acquitter": bool(n) and not getattr(incident, f"ack{n}", True),
        }
    return JsonResponse({
        "temperature": last["temperature"] if last else None,
        "humidity": last["humidity"] if last else None,
        "timestamp": last["date"].isoformat() if last else None,
        "seuil_min": config.temperature_min,
        "seuil_max": config.temperature_max,
        "incident": actif,
        "nombre_clotures": Incident.objects.filter(en_cours=False).count(),
    })


@login_required
def graph_temp(request):
    return render(request, "graph_temp.html")


@login_required
def graph_hum(request):
    return render(request, "graph_hum.html")


def _periode(request):
    fin = timezone.now()
    debut = fin - timedelta(hours=24)
    for key in ("start", "end"):
        valeur = request.GET.get(key)
        if valeur:
            instant = parse_datetime(valeur)
            if instant is None or timezone.is_naive(instant):
                raise ValueError("Date ISO 8601 avec fuseau horaire requise.")
            if key == "start":
                debut = instant
            else:
                fin = instant
    if not request.GET.get("start"):
        debut = fin - timedelta(hours=24)
    if debut >= fin:
        raise ValueError("La date de début doit précéder la date de fin.")
    return debut, fin


def _mesures_filtrees(request):
    metric = request.GET.get("metric", "temperature")
    if metric not in METRIQUES:
        raise ValueError("Métrique inconnue.")
    debut, fin = _periode(request)
    return metric, Dht11.objects.filter(
        date__gte=debut, date__lte=fin
    ).order_by("date", "pk").values_list("date", metric)


@login_required
@require_GET
def historique_json(request):
    try:
        metric, mesures = _mesures_filtrees(request)
    except (ValueError, OverflowError) as e:
        return JsonResponse({"detail": str(e)}, status=400)
    rows = list(mesures[:100001])
    if len(rows) > 100000:
        return JsonResponse({"detail": "Période trop volumineuse pour le graphique. Utilisez l'export ou réduisez la période."}, status=413)
    return JsonResponse({
        "metric": metric, "unit": METRIQUES[metric],
        "data": [{"date": date.isoformat(), "value": value} for date, value in rows]
    })


@login_required
@require_GET
def historique_csv(request):
    try:
        metric, mesures = _mesures_filtrees(request)
    except (ValueError, OverflowError) as e:
        return HttpResponseBadRequest(str(e))
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="coldchain-{metric}.csv"'
    response.write("\ufeff")  # BOM UTF-8 pour Excel
    writer = csv.writer(response, delimiter=";")
    writer.writerow(["Date (UTC/ISO 8601)", f"{metric} ({METRIQUES[metric]})"])
    for date, valeur in mesures.iterator(chunk_size=2000):
        writer.writerow([date.isoformat(), "" if valeur is None else valeur])
    return response


@login_required
@require_GET
def incidents(request):
    profil = _profil(request)
    if profil is None:
        return HttpResponseForbidden("Profil requis")
    return render(request, "incidents.html", {
        "incidents": Incident.objects.order_by("-debut", "-pk"),
        "profil": profil,
        "nombre_ouverts": Incident.objects.filter(en_cours=True).count(),
        "nombre_clotures": Incident.objects.filter(en_cours=False).count(),
    })


@login_required
@require_GET
def incident_detail(request, pk):
    profil = _profil(request)
    if profil is None:
        return HttpResponseForbidden("Profil requis")
    incident = get_object_or_404(Incident, pk=pk)
    journal = list(incident.journal.all())
    # Les anciens ACK n'avaient pas de date enregistrée. Ne pas en inventer.
    roles_journal = {e.role for e in journal if e.type == JournalIncident.Type.ACK}
    anciens_ack = []
    for role, n in ROLES.items():
        if getattr(incident, f"ack{n}") and role not in roles_journal:
            anciens_ack.append({"role": role, "message": getattr(incident, f"message{n}")})
    return render(request, "incident_detail.html", {
        "incident": incident, "profil": profil,
        "journal": journal, "anciens_ack": anciens_ack,
    })


@transaction.atomic
def _ecrire_journal(profil, pk, ack, message, actif_requis):
    if not ack and not message:
        return HttpResponseBadRequest("Cochez ACK ou saisissez un commentaire.")
    n = ROLES[profil.role]
    champ_ack, champ_msg = f"ack{n}", f"message{n}"
    selection = Incident.objects.filter(pk=pk)
    incident = get_object_or_404(selection.select_for_update())
    if actif_requis and not incident.en_cours:
        return HttpResponseForbidden("Cet incident est déjà clôturé.")
    if ack:
        if actif_requis:
            selection = selection.filter(en_cours=True)
        # Mise à jour conditionnelle : le premier ACK est conservé.
        nb = selection.filter(**{champ_ack: False}).update(
            **{champ_ack: True, champ_msg: message}
        )
        if not nb:
            return HttpResponseForbidden("Acquittement déjà enregistré ou incident clôturé.")
    JournalIncident.objects.create(
        incident=incident, operateur=profil,
        auteur=profil.user.get_full_name() or profil.user.username,
        role=profil.role,
        type=JournalIncident.Type.ACK if ack else JournalIncident.Type.COMMENTAIRE,
        message=message,
    )
    return None


@login_required
@require_POST
def incident_action(request):
    profil = _profil(request)
    if profil is None:
        return HttpResponseForbidden("Profil requis")
    try:
        pk = int(request.POST.get("incident_id", ""))
    except ValueError:
        return HttpResponseBadRequest("Incident invalide.")
    message = request.POST.get("message", "").strip()
    if len(message) > 4000:
        return HttpResponseBadRequest("Commentaire trop long (4000 caractères maximum).")
    erreur = _ecrire_journal(profil, pk, request.POST.get("ack") == "on", message, True)
    if erreur is not None:
        return erreur
    messages.success(request, "Journal mis à jour.")
    return redirect("dashboard")


@login_required
@require_POST
def acquitter(request, pk):
    # Compatibilité avec l'ancien endpoint ACK ; la clôture et l'ACK
    # restent indépendants dans cette ancienne route.
    profil = _profil(request)
    if profil is None:
        return HttpResponseForbidden("Profil requis")
    message = request.POST.get("message", "").strip()
    if len(message) > 4000:
        return HttpResponseBadRequest("Commentaire trop long.")
    erreur = _ecrire_journal(profil, pk, True, message, False)
    if erreur is not None:
        return erreur
    return redirect("incidents")
