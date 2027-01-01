from django.contrib import admin
from .models import *

# Register your models here.
admin.site.register(Medicine)
admin.site.register(Supplier)
admin.site.register(Issue)
admin.site.register(Batch)
admin.site.register(Purchase)
admin.site.register(Transaction)
admin.site.register(UserProfile)