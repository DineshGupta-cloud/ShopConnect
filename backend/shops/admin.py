from django.contrib import admin
from .models import CustomerInvitation, CustomerMembership, Shop

admin.site.register(Shop)
admin.site.register(CustomerInvitation)
admin.site.register(CustomerMembership)
