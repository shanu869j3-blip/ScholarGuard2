from django.db import models
from scholarships.models import Scholarship, BatchUpload


class Applicant(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField(blank=True, null=True)
    phone = models.CharField(max_length=15, blank=True, null=True)
    date_of_birth = models.DateField(blank=True, null=True)
    address = models.CharField(max_length=255, blank=True, null=True)
    national_id = models.CharField(max_length=50, blank=True, null=True)
    income = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    bank_account_no = models.CharField(max_length=50, blank=True, null=True)

    def __str__(self):
        return self.name or "Unknown Applicant"


class AcademicRecord(models.Model):
    applicant = models.ForeignKey(
        Applicant,
        on_delete=models.CASCADE,
        related_name='academic_records',
        null=True,
        blank=True
    )

    institution_name = models.CharField(max_length=200, blank=True, null=True)
    qualification = models.CharField(max_length=100, blank=True, null=True)
    year_of_passing = models.IntegerField(blank=True, null=True)
    total_marks = models.IntegerField(default=0)
    marks_obtained = models.IntegerField(default=0)
    percentage = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    grade = models.CharField(max_length=5, blank=True, null=True)
    marks_verified = models.BooleanField(default=False)

    def __str__(self):
        if self.applicant:
            return f"{self.applicant.name} - {self.qualification}"
        return f"Academic Record {self.id}"


class Application(models.Model):
    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Genuine', 'Genuine'),
        ('Suspicious', 'Suspicious'),
        ('Fake', 'Fake'),
    ]

    applicant = models.ForeignKey(
        Applicant,
        on_delete=models.CASCADE,
        related_name='applications',
        null=True,
        blank=True
    )

    scholarship = models.ForeignKey(
        Scholarship,
        on_delete=models.CASCADE,
        related_name='applications',
        null=True,
        blank=True
    )

    batch = models.ForeignKey(
        BatchUpload,
        on_delete=models.CASCADE,
        related_name='applications',
        null=True,
        blank=True
    )

    submission_date = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Pending')
    fraud_score = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    is_duplicate = models.BooleanField(default=False)
    reviewed_by_admin = models.BooleanField(default=False)
    reason = models.TextField(blank=True, null=True)
    extracted_text = models.TextField(blank=True, null=True)

    @property
    def student_name(self):
        return self.applicant.name if self.applicant else "Unknown Student"

    @property
    def phone(self):
        return self.applicant.phone if self.applicant else ""

    @property
    def aadhaar_number(self):
        return self.applicant.national_id if self.applicant else ""

    @property
    def income(self):
        return self.applicant.income if self.applicant else 0

    def __str__(self):
        if self.applicant:
            return f"{self.applicant.name} - {self.status}"
        return f"Application {self.id} - {self.status}"


class Document(models.Model):
    application = models.ForeignKey(
        Application,
        on_delete=models.CASCADE,
        related_name='documents',
        null=True,
        blank=True
    )

    doc_type = models.CharField(max_length=50, default='Application PDF')
    file_name = models.CharField(max_length=255)
    upload_time = models.DateTimeField(auto_now_add=True)
    verification_status = models.CharField(max_length=20, default='Pending')
    extracted_text = models.TextField(blank=True, null=True)

    def __str__(self):
        return self.file_name


class FraudLog(models.Model):
    application = models.ForeignKey(
        Application,
        on_delete=models.CASCADE,
        related_name='fraud_logs',
        null=True,
        blank=True
    )

    batch = models.ForeignKey(
        BatchUpload,
        on_delete=models.CASCADE,
        related_name='fraud_logs',
        null=True,
        blank=True
    )

    fraud_type = models.CharField(max_length=100)
    fraud_score = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    detected_at = models.DateTimeField(auto_now_add=True)
    description = models.TextField()

    def __str__(self):
        if self.application and self.application.applicant:
            return f"{self.fraud_type} - {self.application.applicant.name}"
        return f"{self.fraud_type} - Fraud Log {self.id}"
