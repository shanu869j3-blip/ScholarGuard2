from django.db import models


class Scholarship(models.Model):
    name = models.CharField(max_length=200)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    eligibility_criteria = models.TextField()
    min_percentage = models.DecimalField(max_digits=5, decimal_places=2)
    max_income = models.DecimalField(max_digits=10, decimal_places=2)
    deadline = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class BatchUpload(models.Model):
    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Processing', 'Processing'),
        ('Completed', 'Completed'),
        ('Extraction Failed', 'Extraction Failed'),
    ]

    batch_name = models.CharField(
        max_length=200,
        default='Scholarship Batch'
    )

    scholarship = models.ForeignKey(
        Scholarship,
        on_delete=models.CASCADE,
        related_name='batch_uploads',
        null=True,
        blank=True
    )

    pdf_file = models.FileField(upload_to='batch_pdfs/')
    uploaded_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(
        max_length=50,
        choices=STATUS_CHOICES,
        default='Pending'
    )
    total_applications = models.PositiveIntegerField(default=0)
    error_message = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"{self.batch_name} - {self.status}"
