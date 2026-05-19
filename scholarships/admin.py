from django.contrib import admin
from .models import BatchUpload


@admin.register(BatchUpload)
class BatchUploadAdmin(admin.ModelAdmin):
    list_display = ('id', 'status', 'total_applications', 'uploaded_at')
    list_filter = ('status', 'uploaded_at')
    search_fields = ('status',)
