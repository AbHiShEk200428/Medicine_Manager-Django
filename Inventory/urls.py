from django.urls import path
from . import views

urlpatterns = [ 
    path('',views.admin_dashboard,name='admin_dashboard'),
    path('pharmasist_dashboard/',views.pharmacist_dashboard,name='pharmasist_dashboard'),
    path('inventory_staff_dashboard/',views.inventory_staff_dashboard,name='inventory_staff_dashboard'),
    
    path('fragments/dashboard/',views.dashboard_fragment,name='dashboard'),
    path('fragments/inventory/',views.inventory_fragment,name='inventory'),
    path('fragments/medicine/',views.medicine_fragment,name='medicine'),
    path('fragments/supplier/',views.supplier_fragment,name='supplier'),
    path("fragments/purchase_management/", views.purchase_fragment),
    path("fragments/batch_management/", views.batch_fragment),
    path("fragments/expiry/", views.expiry_fragment),
    path("fragments/low_stock/", views.low_stock_fragment),
    path("fragments/issue/", views.issue_fragment),
    path("fragments/transactions/", views.transaction_fragment),
    path("fragments/return/", views.return_fragment),
    path("fragments/reports/", views.reports_fragment),
    path("fragments/users/", views.users_fragment),

    # APIs
    path("api/medicines/", views.medicine_API, name="medicine_api"),
    path("api/purchases/", views.purchase_API, name="purchase_api"),
]
