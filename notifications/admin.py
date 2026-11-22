from django.contrib import admin

from .models import ContactMessage, Conversation, Message, Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ['title', 'user', 'notification_type', 'is_read', 'created_at']
    list_filter = ['notification_type', 'is_read']
    search_fields = ['title', 'message', 'user__email']
    readonly_fields = ['created_at']
    date_hierarchy = 'created_at'


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ['subject', 'name', 'email', 'is_resolved', 'created_at']
    list_filter = ['is_resolved']
    search_fields = ['subject', 'name', 'email']


admin.site.register(Conversation)
admin.site.register(Message)

# Register your models here.
