from django.db import models
from applications.models import Application
from scholarships.models import BatchUpload


class FraudLog(models.Model):
    application = models.ForeignKey(Application, on_delete=models.CASCADE)
    batch = models.ForeignKey(BatchUpload, on_delete=models.CASCADE)
    fraud_type = models.CharField(max_length=100)
    fraud_score = models.DecimalField(max_digits=5, decimal_places=2)
    detected_at = models.DateTimeField(auto_now_add=True)
    description = models.CharField(max_length=500)

    def __str__(self):
        return f"{self.application.applicant.name} - {self.fraud_type}"
