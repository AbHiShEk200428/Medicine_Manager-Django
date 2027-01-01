from django.shortcuts import render
from django.contrib import messages

from django.contrib.auth import authenticate, login, logout

#Admin user
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction

#Serializer imports
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status

from .serializers import MedicineSerializer,SupplierSerializer

from django.conf.locale import te
from django.http import HttpResponse,HttpResponseRedirect,JsonResponse
from django.urls import reverse
from django.shortcuts import render,redirect
from django.template import loader
from django.db.models import Sum,F, Value
from django.utils.dateparse import parse_date
from django.utils import timezone

from datetime import timedelta
from django.db.models.functions import Coalesce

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

    if not request.user.is_authenticated:
        return redirect("login")

    if not is_admin_user(request.user):
        return redirect_user_by_role(request, request.user)

    return render(request, "modules/admin.html")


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

    if not request.user.is_authenticated:
        return redirect("login")

    if not is_admin_user(request.user):
        return redirect_user_by_role(request, request.user)

    return render(request, "fragments/users.html")
 
def login_view(request):

    if request.user.is_authenticated:
        return redirect_user_by_role(request, request.user)

    if request.method == "POST":

        username = request.POST.get("username")
        password = request.POST.get("password")

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None:

            try:
                user.profile
            except UserProfile.DoesNotExist:
                return render(request, "auth/login.html", {
                    "error": "Contact the administrator. Your account has no role assigned."
                })

            login(request, user)

            request.session.set_expiry(0)
            return redirect_user_by_role(request, user)

        return render(request, "auth/login.html", {
            "error": "Invalid username or password."
        })

    return render(request, "auth/login.html")


def redirect_user_by_role(request, user):

    try:
        role = user.profile.role
    except UserProfile.DoesNotExist:
        logout(request)
        return redirect("login")

    if role == "Admin":
        return redirect("/")

    elif role == "Pharmacist":
        return redirect("/pharmasist_dashboard/")

    elif role == "InventoryStaff":
        return redirect("/inventory_staff_dashboard/")

    logout(request)
    return redirect("login")

def is_admin_user(user):

    if not user.is_authenticated:
        return False

    try:
        return user.profile.role == "Admin"
    except UserProfile.DoesNotExist:
        return False

@api_view(["GET", "POST"])
def users_API(request):

    # Only Admin can access this API
    if not is_admin_user(request.user):
        return Response({
            "success": False,
            "message": "You do not have permission to manage users."
        }, status=status.HTTP_403_FORBIDDEN)

    # GET: Retrieve users
    if request.method == "GET":

        profiles = UserProfile.objects.select_related("user").all()

        data = []

        for profile in profiles:

            user = profile.user

            data.append({
                "id": user.id,
                "fullname": user.get_full_name() or user.username,
                "username": user.username,
                "email": user.email,
                "role": profile.role
            })

        return Response({
            "success": True,
            "users": data
        }, status=status.HTTP_200_OK)
    if request.method == "POST":
        # POST: Create staff account
        fullname = str(request.data.get("fullname") or "").strip()
        username = str(request.data.get("username") or "").strip()
        email = str(request.data.get("email") or "").strip()
        password = request.data.get("password") or ""
        role = request.data.get("role")

        # Validate required fields
        if not all([fullname, username, email, password, role]):
            return Response({
                "success": False,
                "message": "All fields are required."
            }, status=status.HTTP_400_BAD_REQUEST)

        # Validate role
        allowed_roles = [
            "Admin",
            "Pharmacist",
            "InventoryStaff"
        ]

        if role not in allowed_roles:
            return Response({
                "success": False,
                "message": "Invalid role selected."
            }, status=status.HTTP_400_BAD_REQUEST)

        # Check duplicate username
        if User.objects.filter(username=username).exists():
            return Response({
                "success": False,
                "message": "Username already exists."
            }, status=status.HTTP_400_BAD_REQUEST)

        # Check duplicate email
        if User.objects.filter(email=email).exists():
            return Response({
                "success": False,
                "message": "Email already exists."
            }, status=status.HTTP_400_BAD_REQUEST)

        # Validate password using Django's configured validators
        try:
            validate_password(password)
        except ValidationError as error:
            return Response({
                "success": False,
                "message": error.messages
            }, status=status.HTTP_400_BAD_REQUEST)

        # Split fullname
        name_parts = fullname.split(maxsplit=1)

        first_name = name_parts[0]
        last_name = name_parts[1] if len(name_parts) > 1 else ""

        try:
            with transaction.atomic():

                # Create Django user
                new_user = User.objects.create_user(
                    username=username,
                    email=email,
                    password=password,
                    first_name=first_name,
                    last_name=last_name
                )

                # The signal creates the profile automatically
                profile = new_user.profile

                # Assign selected role
                profile.role = role
                profile.must_change_password = True
                profile.save()

            return Response({
                "success": True,
                "message": "Staff account created successfully.",
                "user": {
                    "id": new_user.id,
                    "fullname": new_user.get_full_name(),
                    "username": new_user.username,
                    "email": new_user.email,
                    "role": profile.role
                }
            }, status=status.HTTP_201_CREATED)

        except Exception as error:
            print("User creation error:", error)

            return Response({
                "success": False,
                "message": "Unable to create the account. Please try again."
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        
@require_POST
def logout_view(request):
    logout(request)
    return redirect("login")



@api_view(["GET","POST"])
def medicine_API(request):

    if request.method == "GET":
        medicines = Medicine.objects.all()

        serializer=MedicineSerializer(medicines,many=True)

        return Response({
            "success": True,
            "medicines": serializer.data
        },status=status.HTTP_200_OK)
    
    elif request.method == 'POST':
        serializer=MedicineSerializer(data=request.data)

        if serializer.is_valid():
            medicine= serializer.save()

            return Response({
                "success": True,
                "message": "Medicine created",
                "medicine_id": medicine.id,
                "medicine": serializer.data
            },status=status.HTTP_201_CREATED)

        return Response({
                "success": False,
                "message": serializer.errors
            },status=status.HTTP_404_NOT_FOUND)

 
@api_view(['DELETE','PATCH'])
def medicine_detail_API(request,id):
    
    try:
        medicine=Medicine.objects.get(id=id)
        
    except Medicine.DoesNotExist:
        return Response({
            "success":False,
            "message": "Medicine does not exist!"
                },status=status.HTTP_404_NOT_FOUND)
    if request.method == "DELETE":    
        medicine.delete()
        return Response({
                    "success":True,
                    'message':" message deleted succesfuly"
                },status=status.HTTP_200_OK)
    
    elif request.method == "PATCH":
        serializer=MedicineSerializer(medicine,data=request.data,partial=True)

        if serializer.is_valid():
            serializer.save()
            return Response({
                "success": True,
                "medicine":serializer.data,
                "message": "Medicine updated successfuly"
            },status=status.HTTP_200_OK
            )
        else:
            return Response({
                "success": False,
                "message": "The Medicine update failed",
                "error": serializer.error
            },status=status.HTTP_400_BAD_REQUEST )

        
@api_view(["GET","POST"])
def purchase_API(request):
    if request.method == "GET":
        purchases= Purchase.objects.select_related("medicine","supplier").order_by("-purchase_date")
        data=[]

        for purchase in purchases:
            data.append({
                "purchase_id": purchase.pk,
                "supplier": (
                    purchase.supplier.supplier_name
                    if purchase.supplier else None
                ),
                "medicine": purchase.medicine.name,
                "batch_number": purchase.batch_number,
                "quantity": purchase.quantity,
                "purchase_price": purchase.purchase_price,
                "selling_price": purchase.selling_price,
                "purchase_date": purchase.purchase_date,
                "manufacture_date": purchase.manufacture_date,
                "expiry_date": purchase.expiry_date,
                "remarks": purchase.remarks
            })
        return Response({
            "success": True,
            "message": "Purchase record retrieved successfuly",
            "purchases": data
        },status=status.HTTP_200_OK)
    
    elif request.method=="POST":
        manufacture_date_str = request.data.get("manufacture_date")
        expiry_date_str = request.data.get("expiry_date")
        purchase_date_str = request.data.get("purchase_date")

        manufacture_date = parse_date(manufacture_date_str or "")
        expiry_date = parse_date(expiry_date_str or "")
        purchase_date = parse_date(purchase_date_str or "")

        if not manufacture_date or not expiry_date or not purchase_date:
            return Response({
                "success": False,
                "message": "Enter valid dates"
            },status=status.HTTP_400_BAD_REQUEST)

        if expiry_date <= manufacture_date :
            return Response({
                "success": False,
                "message": "Expiry date should be more than manufacture date"
            },status=status.HTTP_400_BAD_REQUEST)

        try:
            batch, txn, purchase_record = record_purchase(
                medicine_id=request.data.get("medicine_id"),
                batch_number=request.data.get("batch_number"),
                manufacture_date=manufacture_date,
                expiry_date=expiry_date,
                purchase_date=purchase_date,
                quantity=request.data.get("quantity"),
                purchase_price=request.data.get("purchase_price"),
                selling_price=request.data.get("selling_price") or None,
                supplier_id=request.data.get("supplier_id") or None,
                user=request.user,
                remark=request.data.get("remark", "")
            )
            return Response({
                "success": True,
                "message": "Purchase recorded succesfuly",
                "purchase_id":purchase_record.pk,
                "batch_id":batch.pk,
                "transaction_id":txn.pk,
                "batch_quantity":batch.quantity
            },status=status.HTTP_201_CREATED)
        
        except StockError as error:
                return Response(
        {
            "success": False,
            "message": str(error)
        },
        status=status.HTTP_400_BAD_REQUEST
    )

@api_view(["GET","POST"])
def supplier_API(request):

    if request.method == "GET":
        suppliers = Supplier.objects.all()

        serializer = SupplierSerializer(suppliers,many=True)

        return Response({
            "success": True,
            "suppliers": serializer.data
        },status=status.HTTP_200_OK)
    
    elif request.method == 'POST':
        serializer=SupplierSerializer(data=request.data)

        if serializer.is_valid():
            supplier = serializer.save()

            return Response({
                "success": True,
                "message": "Supplier created",
                "supplier_id": supplier.id,
                "supplier": serializer.data
            },status=status.HTTP_201_CREATED)

        return Response({
            "success": False,
            "message": serializer.errors
        },status=status.HTTP_404_NOT_FOUND)

@api_view(['DELETE','PATCH'])
def supplier_detail_API(request,id):

    try:
        supplier=Supplier.objects.get(id=id)
    except Supplier.DoesNotExist:
        return Response({
            "success": False,
            "message": "Supplier does not exist"
        },status=status.HTTP_404_NOT_FOUND)

    if request.method == 'DELETE':
        supplier.delete()
        return Response({
            "seccess": True,
            "message": "Suplpier was deleted succesfuly"

        },status=status.HTTP_200_OK)
    elif request.method == 'PATCH':
        serializer= SupplierSerializer(supplier,data=request.data,partial=True)

        if serializer.is_valid():
            serializer.save()
            return Response({
                "success": True,
                "supplier":serializer.data,
                "message": "Supplier updated successfuly"
                },status=status.HTTP_200_OK)
        else:
             return Response({
                    "success": False,
                    "message": "The Supplier update failed",
                    "error": serializer.error
                },status=status.HTTP_400_BAD_REQUEST )

@api_view(["GET"])
def batch_API(request):
    batches=Batch.objects.select_related("medicine","supplier").all()
    
    data=[]

    for batch in batches:
        batchstatus,days_left=get_expiry_status(batch.expiry_date)

        data.append({
                "batch_id": batch.pk,
                "medicine_id": batch.medicine.pk,
                "medicine": batch.medicine.name,
                "supplier_name": (
                    batch.supplier.supplier_name
                    if batch.supplier else None
                ),
                "batch_number": batch.batch_number,
                "manufacture_date": batch.manufacture_date,
                "expiry_date": batch.expiry_date,
                "quantity": batch.quantity,
                "purchase_price": batch.purchase_price,
                "selling_price": batch.selling_price,
                "expiry_status": batchstatus,
                "days_left": days_left
            })
        
    return Response({
            "success": True,
            "message": "batch info retrieved succesfuly",
            "batches": data
        },status=status.HTTP_200_OK)


@api_view(["GET","POST"])
def issue_API(request):
    if request.method == "GET":
        sales=Issue.objects.select_related("medicine","batch").order_by("-issue_date")
        data=[]

        for sale in sales:
            data.append({
                "issue_id":sale.pk,
                "medicine": sale.medicine.name,
                "batch":sale.batch.batch_number,
                "sale_quantity":sale.quantity,
                "issue_date":sale.issue_date,
                "customer_name": sale.customer_name
            })
        return Response({
        "success": True,
        "message": "Sale record retrieved successfuly",
        "sales": data
            },status=status.HTTP_200_OK)
     
    elif request.method == "POST":
 

        batch_id = request.data.get("batch_id")
        quantity = request.data.get("quantity")
        customer_name = str(
            request.data.get("customer_name") or ""
        ).strip()
        remarks = str(
            request.data.get("remarks") or ""
        )

        if not batch_id:
            return Response({
                "success": False,
                "message": "Please select a batch"
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            batch_id = int(batch_id)

        except (ValueError, TypeError):
            return Response({
                "success": False,
                "message": "Invalid batch ID"
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            # Keep stock update and issue record together
      

            batch, txn , issueRecord = record_sale(
                    batch_id=batch_id,
                    quantity=quantity,
                    customer_name=customer_name,
                    user=request.user if request.user.is_authenticated else None,
                    remark=remarks
                )


            return Response({
                "success": True,
                "message": "Medicine issued successfully",
                "issue_id": issueRecord.pk,
                "batch_id": batch.pk,
                "medicine": batch.medicine.name,
                "batch_number": batch.batch_number,
                "issued_quantity": txn.quantity,
                "remaining_quantity": batch.quantity,
                "transaction_id": txn.pk
            }, status=status.HTTP_201_CREATED)

        except Batch.DoesNotExist:
            return Response({
                "success": False,
                "message": "Selected batch does not exist"
            }, status=status.HTTP_404_NOT_FOUND)

        except StockError as error:
            return Response({
                "success": False,
                "message": str(error)
            }, status=status.HTTP_400_BAD_REQUEST)
    

@api_view(["GET", "POST"])
def return_API(request):

    # GET: Retrieve all medicine return records
    if request.method == "GET":

        returns = Transaction.objects.filter(
            transaction_type="return"
        ).select_related(
            "medicine", "batch"
        ).order_by("-transaction_date")

        data = []

        for ret in returns:
            data.append({
                "return_id": ret.pk,
                "medicine": ret.medicine.name,
                "batch": (
                    ret.batch.batch_number
                    if ret.batch else None
                ),
                "quantity": ret.quantity,
                "return_date": ret.transaction_date,
                "remarks": ret.remark
            })

        return Response({
            "success": True,
            "message": "Return records retrieved successfully",
            "returns": data
        }, status=status.HTTP_200_OK)

    # POST: Record a medicine return
    elif request.method == "POST":

        batch_id = request.data.get("batch_id")
        quantity = request.data.get("quantity")
        reason = str(request.data.get("reason") or "").strip()
        remarks = str(request.data.get("remarks") or "").strip()

        if not batch_id:
            return Response({
                "success": False,
                "message": "Please select a batch"
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            batch_id = int(batch_id)

        except (ValueError, TypeError):
            return Response({
                "success": False,
                "message": "Invalid batch ID"
            }, status=status.HTTP_400_BAD_REQUEST)

        # Combine reason and remarks because Transaction
        # currently has only one remark field.
        remark = f"Reason: {reason}. Remarks: {remarks}".strip()

        try:
            batch, txn = record_return(
                batch_id=batch_id,
                quantity=quantity,
                user=(
                    request.user
                    if request.user.is_authenticated
                    else None
                ),
                remark=remark
            )

            return Response({
                "success": True,
                "message": "Medicine return recorded successfully",
                "return_id": txn.pk,
                "batch_id": batch.pk,
                "medicine": batch.medicine.name,
                "batch_number": batch.batch_number,
                "returned_quantity": txn.quantity,
                "remaining_quantity": batch.quantity,
                "transaction_id": txn.pk
            }, status=status.HTTP_201_CREATED)

        except Batch.DoesNotExist:
            return Response({
                "success": False,
                "message": "Selected batch does not exist"
            }, status=status.HTTP_404_NOT_FOUND)

        except StockError as error:
            return Response({
                "success": False,
                "message": str(error)
            }, status=status.HTTP_400_BAD_REQUEST)
        
@api_view(["GET"])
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
    return Response({
            "success":  True,
            "transactions":data
        })

@api_view(["GET"])
def dashboard_API(request):

    # Get today's date
    today = timezone.localdate()

    # Calculate the date 30 days from today
    near_expiry_date = today + timedelta(days=30)

    # 1. Total number of medicines
    total_medicines = Medicine.objects.count()

    # 2. Total number of batches
    total_batches = Batch.objects.count()

    # 3. Total quantity of stock
    total_stock = Batch.objects.aggregate(
        total=Coalesce(Sum("quantity"), Value(0))
    )["total"]

    # 4. Count medicines with low stock
    low_stock = Medicine.objects.annotate(
        total_quantity=Coalesce(
            Sum("batch__quantity"),
            Value(0)
        )
    ).filter(
        total_quantity__lte=F("reorder_level")
    ).count()

    # 5. Count batches nearing expiry (within 30 days)
    near_expiry = Batch.objects.filter(
        expiry_date__gte=today,
        expiry_date__lte=near_expiry_date
    ).count()

    # 6. Count expired batches
    expired = Batch.objects.filter(
        expiry_date__lt=today
    ).count()

    return Response({
        "success": True,
        "dashboard": {
            "total_medicines": total_medicines,
            "total_batches": total_batches,
            "total_stock": total_stock,
            "low_stock": low_stock,
            "near_expiry": near_expiry,
            "expired": expired
        }
    })


@api_view(["GET"])
def inventory_API(request):
    inventory =Batch.objects.select_related("medicine").all()
    medicine_stock = {
    item["medicine_id"]: item["total_quantity"]
    for item in Batch.objects.values("medicine_id").annotate(
            total_quantity=Sum("quantity")
        )
    }

    data=[]
    for inv in inventory:
        batchstatus,days_left=get_expiry_status(inv.expiry_date)
        # Calculate stock status


        total_quantity = medicine_stock.get(inv.medicine_id, 0)

        if total_quantity <= inv.medicine.reorder_level:
            stock_status = "LOW STOCK"
        else:
            stock_status = "IN STOCK"

        data.append({
            "medicine":inv.medicine.name,
            "batch_number":inv.batch_number,
            "quantity":inv.quantity,
            "reorder_level": inv.medicine.reorder_level,
            "stock_status":stock_status,
            "expiry_status":batchstatus,
            "days_left":days_left,
            "category":inv.medicine.category
        })
    return Response({
        "success":True,
        "message":"Inventory info retrieved",
        "inventory":data 
    },status=status.HTTP_200_OK)



    
@api_view(["GET"])
def lowstock_API(request):
    medicines=Medicine.objects.annotate(
        total_stock= Sum("batch__quantity")
    ).filter(
        total_stock__lte=F("reorder_level")
    )

    data=[]
    for medicine in medicines:
        total_stock=medicine.total_stock or 0
        data.append({
            "medicine_id": medicine.pk,
            "name":medicine.name,
            "manufacturer":medicine.manufacturer,
            "total_stock": medicine.total_stock,
            "reorder_level":medicine.reorder_level,
            "shortage": max(medicine.reorder_level - total_stock,0)
        })

    return Response({
            "success":True,
            "low_stock": data
        })

@api_view(["GET"])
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

    return Response({
                "success":True,
                "message":  "Expiry data retrieved",
                "expiry_data":data

            })


 


@api_view(["GET"])
def report_API(request):

    report_type = request.GET.get("report_type")

    from_date = request.GET.get("from_date")
    to_date = request.GET.get("to_date")
    medicine_id = request.GET.get("medicine_id")

    # Validate report type
    if report_type not in ["Sales", "Inventory"]:
        return Response({
            "success": False,
            "message": "Invalid report type"
        }, status=400)

    # SALES REPORT
    if report_type == "Sales":

        sales = Transaction.objects.filter(
            transaction_type__iexact="sale"
        ).select_related("medicine", "batch")

        # Filter by starting date
        if from_date:
            parsed_from = parse_date(from_date)

            if not parsed_from:
                return Response({
                    "success": False,
                    "message": "Invalid from date"
                }, status=400)

            sales = sales.filter(
                transaction_date__date__gte=parsed_from
            )

        # Filter by ending date
        if to_date:
            parsed_to = parse_date(to_date)

            if not parsed_to:
                return Response({
                    "success": False,
                    "message": "Invalid to date"
                }, status=400)

            sales = sales.filter(
                transaction_date__date__lte=parsed_to
            )

        # Filter by medicine
        if medicine_id and medicine_id != "None":
            sales = sales.filter(medicine_id=medicine_id)

        sales_data = []

        for sale in sales:

            sales_data.append({
                "transaction_id": sale.id,
                "medicine": sale.medicine.name,
                "batch": sale.batch.batch_number if sale.batch else "N/A",
                "quantity": sale.quantity,
                "date": sale.transaction_date.strftime("%Y-%m-%d"),
                "remarks": sale.remark
            })

        return Response({
            "success": True,
            "report_type": "Sales",
            "sales": sales_data
        })


    # INVENTORY REPORT
    elif report_type == "Inventory":

        batches = Batch.objects.select_related(
            "medicine"
        ).all()

        # Filter by medicine
        if medicine_id and medicine_id != "None":
            batches = batches.filter(medicine_id=medicine_id)

        inventory_data = []

        for batch in batches:

            inventory_data.append({
                "batch_id": batch.id,
                "medicine": batch.medicine.name,
                "batch": batch.batch_number,
                "quantity": batch.quantity,
                "manufacture_date": batch.manufacture_date.strftime("%Y-%m-%d"),
                "expiry_date": batch.expiry_date.strftime("%Y-%m-%d")
            })

        return Response({
            "success": True,
            "report_type": "Inventory",
            "inventory": inventory_data
        })
