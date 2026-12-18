
from django.shortcuts import render
from .models import Dht11
from django.http import JsonResponse, HttpResponseForbidden
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST
from .models import Incident, Operateur

@login_required
def latest(request):
    mesure = Dht11.objects.order_by("-id").first()
    return render(request, "latest.html", {"mesure": mesure})


@login_required
def dashboard(request):
    profil = Operateur.objects.filter(
        user=request.user
    ).first()

    return render(request, "dashboard.html", {
        "profil": profil
    })

@login_required
def latest_json(request):
    last = Dht11.objects.order_by("-date").values(
        "temperature",
        "humidity",
        "date"
    ).first()

    if not last:
        return JsonResponse(
            {"detail": "no data"},
            status=404
        )

    return JsonResponse({
        "temperature": last["temperature"],
        "humidity": last["humidity"],
        "timestamp": last["date"].isoformat()
    })


@login_required
def graph_temp(request):
    return render(request, "graph_temp.html")


@login_required
def graph_hum(request):
    return render(request, "graph_hum.html")

@login_required
def incidents(request):
    profil = Operateur.objects.filter(
        user=request.user
    ).first()

    if profil is None:
        return HttpResponseForbidden("Profil requis")

    liste_incidents = Incident.objects.order_by("-debut")

    n = {
        "TECH": 1,
        "MANAGER": 2,
        "CEO": 3
    }[profil.role]

    for i in liste_incidents:
        i.peut_acquitter = not getattr(i, f"ack{n}")

    return render(request, "incidents.html", {
        "incidents": liste_incidents,
        "profil": profil,
        "nombre_ouverts": Incident.objects.filter(
            en_cours=True
        ).count(),
        "nombre_clotures": Incident.objects.filter(
            en_cours=False
        ).count()
    })

@login_required
@require_POST
def acquitter(request, pk):
    profil = Operateur.objects.filter(
        user=request.user
    ).first()

    if profil is None:
        return HttpResponseForbidden("Profil requis")

    i = get_object_or_404(Incident, pk=pk)

    n = {
        "TECH": 1,
        "MANAGER": 2,
        "CEO": 3
    }[profil.role]

    ack = f"ack{n}"
    msg = f"message{n}"

    if getattr(i, ack):
        return HttpResponseForbidden(
            "Vous avez déjà acquitté cet incident."
        )

    setattr(i, ack, True)
    setattr(i, msg, request.POST.get("message", ""))

    i.save(update_fields=[ack, msg])

    return redirect("incidents")
