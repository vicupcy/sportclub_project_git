from django.contrib import admin

from .models import Membership, MembershipPlan


@admin.register(MembershipPlan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ('name', 'duration_days', 'visits_limit', 'price', 'is_active')
    list_filter = ('is_active',)
    filter_horizontal = ('workout_types',)


@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ('client', 'plan', 'start_date', 'end_date', 'visits_left', 'status')
    list_filter = ('status', 'plan')
    search_fields = ('client__username', 'client__last_name')
    date_hierarchy = 'purchased_at'
