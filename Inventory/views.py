from django.shortcuts import render
from django.contrib import messages

from django.conf.locale import te
from django.http import HttpResponse,HttpResponseRedirect,JsonResponse
from django.urls import reverse
from django.shortcuts import render
from django.template import loader
 
from django.views.decorators.http import require_http_methods

from .models import Medicine

from django.shortcuts import render

from .services import (StockError,_validate_positive_int,
                       record_purchase,
                       record_sale,
                       record_return,
                       get_expiry_status)


# Main role shells

def admin_dashboard(request):
    return render(request, "modules/index.html")


def pharmacist_dashboard(request):
    return render(request, "modulesPharmasist_index.html")


def inventory_staff_dashboard(request):
    return render(request, "modules/InventoryStaff_Index.html")


# Module fragments

def dashboard_fragment(request):
    return render(request, "/fragments/dashboard.html")


def inventory_fragment(request):
    return render(request, "/fragments/inventory.html")


def medicine_fragment(request):
    return render(request, "/fragments/medicine_management.html")


def supplier_fragment(request):
    return render(request, "/fragments/supplier_management.html")


def purchase_fragment(request):
    return render(request, "/fragments/purchase_management.html")


def batch_fragment(request):
    return render(request, "/fragments/batch_management.html")


def expiry_fragment(request):
    return render(request, "/fragments/expiry.html")


def low_stock_fragment(request):
    return render(request, "/fragments/low_stock.html")


def issue_fragment(request):
    return render(request, "/fragments/issue.html")


def transaction_fragment(request):
    return render(request, "/fragments/transactions.html")


def return_fragment(request):
    return render(request, "/fragments/return.html")


def reports_fragment(request):
    return render(request, "/fragments/reports.html")


def users_fragment(request):
    return render(request, "/fragments/users.html")


@require_http_methods(["GET","POST"])
def madicine_API(request):

    if request.method == "GET":
        medicine= Medicine.objects.all().values()

        return JsonResponse({
            'success': True,
            'medicines': list(medicine)
        })
    if request.method == 'POST':

        name = request.POST.get("medicine")
        category = request.POST.get("category")

        if not name or not category:
            JsonResponse({
                'success': False,
                'message':'Medicine name or cateory cannot be empty'
            })

        medicine = Medicine.objects.create(
            med_name= name,
            category=category
        )
        JsonResponse({
            "success": True,
            "message": "The medicine was created succesfully",
            "medicine" : {
                "med_id": medicine.pk,
                "med_name": medicine.name,
                "category": medicine.category
            }
        },status=201)