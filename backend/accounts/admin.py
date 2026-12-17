from django.contrib import admin
from .models import AccountProfile, EmailVerificationGrant, OTPChallenge

admin.site.register(AccountProfile)
admin.site.register(OTPChallenge)
admin.site.register(EmailVerificationGrant)
