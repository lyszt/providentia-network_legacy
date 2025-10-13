import os

from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from .sigaa.sigaa import Sigaa

def get_sigaa_data(request):
    if not os.getenv("SIGAA_USER") or not os.getenv("SIGAA_PASS"):
        return JsonResponse({"error": "Sigaa credentials not found."}, status=401)
    try:
        data: dict = Sigaa().getCurriculum()
    except Exception as err:
        return JsonResponse({"error":str(err)}, status=500)
    return JsonResponse(data, status=200)