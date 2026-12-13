from django.contrib import admin

from .models import Favorite, Notification, Review


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('trainer', 'author', 'rating', 'created_at')
    list_filter = ('rating', 'trainer')
    search_fields = ('comment', 'author__username', 'trainer__user__last_name')


@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
    list_display = ('user', 'trainer', 'created_at')
    list_filter = ('trainer',)


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('user', 'text', 'is_read', 'created_at')
    list_filter = ('is_read',)
    search_fields = ('text', 'user__username')
