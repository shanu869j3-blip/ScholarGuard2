from django.contrib import admin
from .models import Applicant, AcademicRecord, Application, Document, FraudLog


@admin.register(Applicant)
class ApplicantAdmin(admin.ModelAdmin):
    list_display = (
        'name',
        'phone',
        'email',
        'national_id',
        'income',
    )
    search_fields = (
        'name',
        'phone',
        'email',
        'national_id',
        'bank_account_no',
    )


@admin.register(AcademicRecord)
class AcademicRecordAdmin(admin.ModelAdmin):
    list_display = (
        'applicant',
        'qualification',
        'percentage',
        'grade',
        'marks_verified',
    )
    list_filter = ('qualification', 'marks_verified')
    search_fields = ('applicant__name', 'institution_name', 'qualification')


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = (
        'applicant',
        'scholarship',
        'batch',
        'status',
        'fraud_score',
        'is_duplicate',
        'reviewed_by_admin',
        'submission_date',
    )
    list_filter = (
        'status',
        'is_duplicate',
        'reviewed_by_admin',
        'submission_date',
    )
    search_fields = (
        'applicant__name',
        'applicant__phone',
        'applicant__national_id',
        'scholarship__name',
    )


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = (
        'application',
        'doc_type',
        'file_name',
        'verification_status',
        'upload_time',
    )
    list_filter = ('doc_type', 'verification_status', 'upload_time')
    search_fields = ('file_name', 'application__applicant__name')


@admin.register(FraudLog)
class FraudLogAdmin(admin.ModelAdmin):
    list_display = (
        'application',
        'batch',
        'fraud_type',
        'fraud_score',
        'detected_at',
    )
    list_filter = ('fraud_type', 'detected_at')
    search_fields = (
        'application__applicant__name',
        'fraud_type',
        'description',
    )
