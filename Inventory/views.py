from django.shortcuts import render
from django.contrib import messages

#Serializer imports
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status

from .serializers import MedicineSerializer

from django.conf.locale import te
from django.http import HttpResponse,HttpResponseRedirect,JsonResponse
from django.urls import reverse
from django.shortcuts import render
from django.template import loader
from django.db.models import Sum,F
from django.utils.dateparse import parse_date

#Django Built-In decorators
from django.views.decorators.http import require_http_methods,require_GET,require_POST

#import all the models
from .models import *
 

#Services function imports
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
    elif request.method == 'POST':

        name = request.POST.get("name")
        category = request.POST.get("category")
        generic_name=request.POST.get("generic_name")
        manufacturer=request.POST.get('manufacturer')
        dosage_form=request.POST.get("dosage_form")
        strength=request.POST.get("strength")
        reorder_level=request.POST.get("reorder_level")
        description=request.POST.get("description")

        if not name or not category:
            return JsonResponse({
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
            name= name,
            category=category,
            generic_name=generic_name,
            manufacturer=manufacturer,
            dosage_form=dosage_form,
            strength=strength,
            reorder_level=reorder_level,
            description=description
        )

        return JsonResponse({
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
    elif request.method == "POST":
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
                "batch_id": batch.pk,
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

@require_POST
def issue_API(request):
    batch_id=request.POST.get("batch_id")
    quantity=request.POST.get("quantity")
    customer_name=request.POST.get("customer_name","")
    remark=request.POST.get("remark","")


    try:
        batch,txn,issue_record=record_sale(
            batch_id=batch_id,
            quantity=quantity,
            customer_name=customer_name,
            remark=remark
        )
        return JsonResponse({
            "success": True,
            "message": "The sale was procesed succesfully",
            "issue_id": issue_record.id,
            "medicine":batch.medicine.name,
            "batch_number":batch.batch_number,
            "transaction_id":txn.pk
        },status=201)
    except StockError as e:
        return JsonResponse({
            "success": False,
            "message":"There was an error while processing sale"
        },status=401)

@require_POST
def return_API(request):
    batch_id=request.POST.get("batch_id")
    quantity=request.POST.get("quantity")
    remark=request.POST.get("remark","")

    try:
        batch,txn= record_return(
            batch_id=batch_id,
            quantity=quantity,
            remark=remark
        )
        return JsonResponse({
            "success": True,
            "message": "Medicine return was successful",
            "batch_id": batch.pk,
            "medicine": batch.medicine.name,
            "quantity": batch.quantity,
            "transaction_id":txn.pk
        },status=201)

    except StockError as error:
        return JsonResponse({
            "success": False,
            "message": error
        },status=401)
@require_GET
def transaction_API(request):
    transactions=Transaction.objects.select_related("medicine","batch").order_by("-transaction_date")
    data=[]

    for transaction in transactions:
        data.append({
            "transaction_id":transaction.pk,
            "medicine":transaction.medicine.name,
            "batch_number":transaction.batch.batch_number,
            "transaction_type":transaction.transaction_type,
            "quantity":transaction.quantity,
            "transaction_date":transaction.transaction_date
        })
    return JsonResponse({
            "success":  True,
            "transactions":data
        })
@require_GET
def dashboard_API(request):
    total_medicines=Medicine.objects.count()
    total_batches=Batch.objects.count()

    total_stock=(
        Batch.objects.aggregate(
        total=Sum("quantity")
    )['total'] or 0
    )

    low_stock_count=0
    near_expiry_count=0
    expired_count=0

    batches= Batch.objects.select_related("medicine").all()

    for batch in batches:
        if batch.quantity <= batch.medicine.reorder_level:
            low_stock_count+=1

        status,days_left=get_expiry_status(batches.expiry_date)

        if status== "NEAR_EXPIRY":
            near_expiry_count+=1
        if status == "EXPIRED":
            expired_count+=1


        return JsonResponse({
            "success":True,
            "total_medicines": total_medicines,
            "total_batches": total_batches,
            "total_stock": total_stock,
            "low_stock": low_stock_count,
            "near_expiry": near_expiry_count,
            "expired": expired_count
        })
@require_GET
def inventory_API(request):
    medicines= Medicine.objects.all()
       
    data=[]

    for medicine in medicines:
        total_quantity = (
            Batch.objects.filter(
                medicine=medicine
            ).aggregate(
                total=Sum("quantity")
            )["total"] or 0
        )

        data.append({
            "id": medicine.id,
            "name": medicine.name,
            "generic_name": medicine.generic_name,
            "manufacturer": medicine.manufacturer,
            "dosage_form": medicine.dosage_form,
            "strength": medicine.strength,
            "total_stock": total_quantity,
            "reorder_level": medicine.reorder_level,
            "status": (
                "LOW STOCK" 
                if total_quantity<= medicine.reorder_level 
                else "IN STOCK"
            )
        })
    return JsonResponse({
            "success" : True,
            "message": "Inventory retrieved",
            "Inventory": data

        },status=201)
    
@require_GET
def lowstock_API(request):
    medicines=Medicine.objects.annotate(
        total_stock= Sum("batch__quantity")
    ).filter(
        total_stock__lte=F("reorder_level")
    )

    data=[]
    for medicine in medicines:
        total_stock=medicine.total_stock or 0
        reorder_level=medicine.reorder_level
        data.append({
            "medicine_id": medicine.pk,
            "name":medicine.name,
            "manufacturer":medicine.manufacturer,
            "total_stock": medicine.total_stock,
            "reorder_level":medicine.reorder_level,
            "shortage": max(medicine.reorder_level - total_stock,0)
        })

    return JsonResponse({
            "success":True,
            "low_stock": data
        })

@require_GET
def expiry_API(request):
    batches=Batch.objects.select_related("medicine").all()
    data=[]
    for batch in batches:
        status,days_left=get_expiry_status(batch.expiry_date)

        if status != "NORMAL":

            data.append({
                "batch_id":batch.pk,
                "medicine":batch.medicine.name,
                "batch_number": batch.batch_number,
                "expiry_date": batch.expiry_date,
                "reorder_level": batch.medicine.reorder_level,
                "quantity": batch.quantity,
                "status":status,
                "days_left": days_left
            })

    return JsonResponse({
                "success":True,
                "message":  "Expiry data retrieved",
                "expiry_data":data

            })

@require_GET
def report_API(request):
    
    sale=Transaction.objects.filter(
        transaction_type="sale" or "SALE"
    ).aggregate(
        total=Sum("quantity"))["total"] or 0

    returns = Transaction.objects.filter(
        transaction_type="return"
    ).aggregate(
        total=Sum("quantity")
    )["total"] or 0

    purchases = Transaction.objects.filter(
        transaction_type="purchase"
    ).aggregate(
        total=Sum("quantity")
    )["total"] or 0

    return JsonResponse({
        "success":True,
        "purchase_quantity": purchases,
        "sale_quantity": sale,
        "return_quantity": returns
    })


