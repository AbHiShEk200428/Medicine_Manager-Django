from django.db import models
from django.contrib.auth.models import User


class UserProfile(models.Model):

    ROLE_CHOICES = [
        ("Admin", "Admin"),
        ("Pharmacist", "Pharmacist"),
        ("InventoryStaff", "Inventory Staff"),
    ]
    user = models.OneToOneField(User,on_delete=models.CASCADE,related_name="profile")
    role = models.CharField(max_length=20,choices=ROLE_CHOICES,default="InventoryStaff")

    must_change_password = models.BooleanField(default=True)
    
    def __str__(self):
        return f"{self.user.username} - {self.role}"

class Medicine(models.Model):
  name = models.CharField(max_length=100)
  generic_name = models.CharField(max_length=100)
  category = models.CharField(max_length=100,blank=True)
  manufacturer = models.CharField(max_length=100,blank=True)
  dosage_form = models.CharField(max_length=100)
  strength = models.CharField(max_length=100)
  reorder_level = models.IntegerField()
  description = models.TextField(blank=True)


class Supplier(models.Model):
  supplier_name = models.CharField(max_length=100)
  contact_person = models.CharField(max_length=100)
  phone = models.CharField(max_length=20)
  email = models.EmailField(blank=True)
  address = models.TextField(blank=True)
  gst_number = models.CharField(max_length=100,blank=True)


class Batch(models.Model):
  medicine = models.ForeignKey(Medicine, on_delete=models.CASCADE)
  supplier = models.ForeignKey(
      Supplier, on_delete=models.SET_NULL, null=True, blank=True
  )
  batch_number = models.CharField(max_length=100)
  manufacture_date = models.DateField()
  expiry_date = models.DateField()
  quantity = models.IntegerField()
  purchase_price = models.DecimalField(
      max_digits=10, decimal_places=2, blank=True, null=True
  )
  selling_price = models.DecimalField(
      max_digits=10, decimal_places=2, blank=True, null=True
  )


class Purchase(models.Model):
  supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE)
  medicine = models.ForeignKey(Medicine, on_delete=models.CASCADE)

  batch_number = models.CharField(max_length=50)
  manufacture_date = models.DateField()
  expiry_date = models.DateField()
  quantity = models.IntegerField()
  purchase_price = models.DecimalField(
      max_digits=10, decimal_places=2, blank=True, null=True
  )
  selling_price = models.DecimalField(
      max_digits=10, decimal_places=2, blank=True, null=True
  )
  purchase_date = models.DateField()
  remarks = models.TextField()


class Issue(models.Model):
  medicine = models.ForeignKey(Medicine, on_delete=models.CASCADE)
  batch = models.ForeignKey(Batch, on_delete=models.CASCADE)
  quantity = models.IntegerField()
  customer_name = models.CharField(max_length=100, blank=True)
  issue_date = models.DateTimeField(auto_now_add=True)
  remarks = models.TextField(blank=True)


class Transaction(models.Model):
  TRANSACTION_CHOICES = [
      ("purchase", "Purchase"),
      ("sale", "Sale"),
      ("return", "Return"),
      ("adjustment", "Adjustment"),
  ]
  medicine = models.ForeignKey(Medicine, on_delete=models.CASCADE)
  batch = models.ForeignKey(
      Batch, on_delete=models.SET_NULL, null=True, blank=True
  )
  transaction_type = models.CharField(max_length=20, choices=TRANSACTION_CHOICES)
  quantity = models.IntegerField()
  user = models.CharField(max_length=100, blank=True, null=True)
  transaction_date = models.DateField(auto_now_add=True)
  remark = models.TextField(blank=True, null=True)

