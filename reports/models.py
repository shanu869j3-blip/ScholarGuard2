from django.db import models
from scholarships.models import BatchUpload


class Report(models.Model):
    batch = models.ForeignKey(BatchUpload, on_delete=models.CASCADE)
    report_type = models.CharField(max_length=100)
    generated_at = models.DateTimeField(auto_now_add=True)
    summary = models.CharField(max_length=500)
    total_applications = models.IntegerField(default=0)
    total_pending = models.IntegerField(default=0)
    total_genuine = models.IntegerField(default=0)
    total_suspicious = models.IntegerField(default=0)
    total_fake = models.IntegerField(default=0)

    def __str__(self):
        return f"{self.report_type} - {self.batch.batch_name}"
