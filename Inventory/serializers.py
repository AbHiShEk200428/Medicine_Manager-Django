from rest_framework import serializers
from .models import *

class MedicineSerializer(serializers.ModelSerializer):
        class Meta:
            model = Medicine

            fields = [
                'id',
                'name',
                'generic_name',
                'category',
                'manufacturer',
                'dosage_form',
                'strength',
                'reorder_level',
                'description',
            ]
class SupplierSerializer(serializers.ModelSerializer):
      class Meta:
            model=Supplier
            fields = [
                  'id',
                  'supplier_name',
                  'contact_person',
                  'phone',
                  'email',
                  'address',
                  'gst_number'
            ]

