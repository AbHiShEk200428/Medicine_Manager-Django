from django.shortcuts import render
from django.contrib import messages

from django.conf.locale import te
from django.http import HttpResponse,HttpResponseRedirect,JsonResponse
from django.urls import reverse
from django.shortcuts import render
from django.template import loader

from django.utils.dateparse import parse_date
 
from django.views.decorators.http import require_http_methods,require_GET,require_POST

from .models import *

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
    return render(request, "modules/Pharmasist_index.html")


def inventory_staff_dashboard(request):
    return render(request, "modules/InventoryStaff_Index.html")


# Module fragments

def dashboard_fragment(request):
    return render(request, "fragments/dashboard.html")


def inventory_fragment(request):
    return render(request, "fragments/inventory.html")


def medicine_fragment(request):
    return render(request, "fragments/medicine_management.html")


def supplier_fragment(request):
    return render(request, "fragments/supplier_management.html")


def purchase_fragment(request):
    return render(request, "fragments/purchase_management.html")


def batch_fragment(request):
    return render(request, "fragments/batch_management.html")


def expiry_fragment(request):
    return render(request, "fragments/expiry.html")


def low_stock_fragment(request):
    return render(request, "fragments/low_stock.html")


def issue_fragment(request):
    return render(request, "fragments/issue.html")


def transaction_fragment(request):
    return render(request, "fragments/transactions.html")


def return_fragment(request):
    return render(request, "fragments/return.html")


def reports_fragment(request):
    return render(request, "fragments/reports.html")


def users_fragment(request):
    return render(request, "fragments/users.html")


@require_http_methods(["GET","POST"])
def medicine_API(request):

    if request.method == "GET":
        medicine= Medicine.objects.all().values()

        return JsonResponse({
            'success': True,
            'medicines': list(medicine)
        })
    if request.method == 'POST':

        name = request.POST.get("medicine")
        category = request.POST.get("category")
        generic_name=request.POST("generic_name")
        manufacturer=request.POST('manufacturer')
        dosage_form=request.POST("dosage_form")
        strength=request.POST("strength")
        reorder_level=request.POST("reorder_level")
        description=request.POST("description")

        if not name or not category:
            JsonResponse({
                'success': False,
                'message':'Medicine name or cateory cannot be empty'
            })
        try:
            reorder_level = int(request.POST.get("reorder_level", ""))

            if not name or not manufacturer or not dosage_form or not strength:
                return JsonResponse({
                    "success": False,
                    "message": "Please fill in all required fields."
                }, status=400)

            if reorder_level < 0:
                raise ValueError

        except ValueError:
            return JsonResponse({
                "success": False,
                "message": "Enter a valid reorder level."
            }, status=400)

        medicine = Medicine.objects.create(
            med_name= name,
            category=category,
            generic_name=generic_name,
            manufacturer=manufacturer,
            dosage_form=dosage_form,
            strength=strength,
            reorder_level=reorder_level,
            description=description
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

@require_http_methods(["POST"])
def purchase_API(request):

    # Get date strings from the HTML form
    manufacture_date_str = request.POST.get("manufacture_date")
    expiry_date_str = request.POST.get("expiry_date")
    purchase_date_str = request.POST.get("purchase_date")

    # Convert strings into Python date objects
    manufacture_date = parse_date(manufacture_date_str or "")
    expiry_date = parse_date(expiry_date_str or "")
    purchase_date = parse_date(purchase_date_str or "")

    # Validate dates
    if not manufacture_date or not expiry_date or not purchase_date:
        return JsonResponse({
            "success": False,
            "message": "Please enter valid manufacture, expiry and purchase dates."
        }, status=400)

    # Validate date order
    if expiry_date <= manufacture_date:
        return JsonResponse({
            "success": False,
            "message": "Expiry date must be after manufacture date."
        }, status=400)
 
    try:
        batch,txn,purchase_record=record_purchase(
            medicine_id=request.POST.get("medicine_id"),
            batch_number=request.POST.get("batch_number"),
            manufacture_date=request.POST.get("manufacture_date"),
            expiry_date=request.POST.get("expiry_date"),
            quantity=request.POST.get("quantity"),
            purchase_price=request.POST.get("purchase_price"),
            selling_price=request.POST.get("selling_price") or None,
            supplier_id=request.POST.get("supplier_id") or None,
            user=request.user,
            remark=request.POST.get("remark", ""),
        )
        return JsonResponse({
            "success": True,
            "message": "purchase recorded succesfully",
            "batch_id":batch.pk,
            "purchase_id":purchase_record.id,
            "transaction_id": txn.pk
        },status=201)
    except StockError as error:
        return JsonResponse({
            "success": False,
            "message":"error"
        },status=404)

@require_http_methods(["POST"])
def return_API(request):

    try:
        batch,txn = record_return(
            batch_id=request.POST.get("batch_id"),
            quantity=request.POST.get("quantity"),
            user=request.user,
            remark=request.POST.get("remark","")
        )
        return JsonResponse({
            "success": True,
            "message":"Medicine return was successful",
            "batch_id":batch.pk,
            "medicine":batch.medicine.name,
            'batch':batch.batch_number,
            'quantity':batch.quantity


        })
    except StockError as error:
        return JsonResponse({
            "success": False,
            "message":"The return was not sucesfull"
        },status=404)

@require_http_methods(["GET","POST"])
def supplier_API(request):
    if request.method == "GET":
        suppliers=Supplier.objects.all().values()

        return JsonResponse({
            "success": True,
            "suppliers" : list(suppliers)
        })
    if request.method == "POST":
        supplier_name = request.POST.get("supplier_name", "").strip()
        contact_person = request.POST.get("contact_person", "").strip()
        phone = request.POST.get("phone", "").strip()
        email = request.POST.get("email", "").strip()
        address = request.POST.get("address", "").strip()
        gst_number = request.POST.get("gst_number", "").strip()

        if not supplier_name or not phone:
            return JsonResponse({
                "success": False,
                "message":"Supplier name and phone are required"
            },status=401)
        supplier = Supplier.objects.create(
        supplier_name=supplier_name,
        contact_person=contact_person,
        phone=phone,
        email=email,
        address=address,
        gst_number=gst_number
    )

        return JsonResponse({
            "success": True,
            "message": "New supplier was created",
            "supplier_id": supplier.id
        },status=201)

@require_GET
def batch_API(request):
    batches=Batch.objects.select_related("medicine","supplier").all()
    data= []

    for batch in batches:
        data.append(
            {
                "batch_id": batch.id,
                "medicine": batch.medicine.name,
                "supplier_name" : (batch.supplier.supplier_name if batch.supplier else None),
                "batch_number" : batch.batch_number,
                "quantity": batch.quantity,
                "expiry_date": batch.expiry_date,
                "purchase_price": batch.purchase_price,
                "selling_price": batch.selling_price
            }
        )

    return JsonResponse({
        "success": True,
        "batches":data
    })
