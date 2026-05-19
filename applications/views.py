import csv

from django.http import HttpResponse
from django.shortcuts import render, get_object_or_404, redirect

from scholarships.models import BatchUpload
from .models import Application, AcademicRecord
from .forms import ApplicantCorrectionForm, AcademicCorrectionForm
from fraud_detection.models import FraudLog
from fraud_detection.utils import calculate_fraud_score


def get_risk_level(score):
    score = float(score)

    if score >= 70:
        return "High Risk"
    elif score >= 40:
        return "Medium Risk"
    else:
        return "Low Risk"


def batch_applications(request, batch_id):
    batch = get_object_or_404(BatchUpload, id=batch_id)
    applications = Application.objects.filter(batch=batch)
    fraud_logs = FraudLog.objects.filter(batch=batch).order_by('-detected_at')

    result_rows = []

    for application in applications:
        logs = FraudLog.objects.filter(application=application)
        reasons = [log.description for log in logs]

        result_rows.append({
            'application': application,
            'risk_level': get_risk_level(application.fraud_score),
            'reasons': reasons,
        })

    total = applications.count()
    genuine = applications.filter(status='genuine').count()
    suspicious = applications.filter(status='suspicious').count()
    fake = applications.filter(status='fake').count()

    context = {
        'batch': batch,
        'fraud_logs': fraud_logs,
        'result_rows': result_rows,
        'total': total,
        'genuine': genuine,
        'suspicious': suspicious,
        'fake': fake,
    }

    return render(request, 'applications/batch_applications.html', context)


def edit_application(request, application_id):
    application = get_object_or_404(Application, id=application_id)
    applicant = application.applicant

    academic, created = AcademicRecord.objects.get_or_create(
        applicant=applicant,
        defaults={
            'institution_name': 'Not Found',
            'qualification': 'Degree',
            'year_of_passing': 2025,
            'total_marks': 0,
            'marks_obtained': 0,
            'percentage': 0,
            'grade': 'N',
            'marks_verified': True,
        }
    )

    if request.method == 'POST':
        applicant_form = ApplicantCorrectionForm(request.POST, instance=applicant)
        academic_form = AcademicCorrectionForm(request.POST, instance=academic)

        if applicant_form.is_valid() and academic_form.is_valid():
            applicant_form.save()
            academic_form.save()

            # Delete old logs before recalculation
            FraudLog.objects.filter(application=application).delete()

            # Reset status and score
            application.status = 'pending'
            application.fraud_score = 0
            application.is_duplicate = False
            application.save()

            # Recalculate fraud score
            calculate_fraud_score(application)

            return redirect(
                'applications:batch_applications',
                batch_id=application.batch.id
            )

    else:
        applicant_form = ApplicantCorrectionForm(instance=applicant)
        academic_form = AcademicCorrectionForm(instance=academic)

    context = {
        'application': application,
        'applicant_form': applicant_form,
        'academic_form': academic_form,
    }

    return render(request, 'applications/edit_application.html', context)


def download_batch_csv(request, batch_id):
    batch = get_object_or_404(BatchUpload, id=batch_id)
    applications = Application.objects.filter(batch=batch)

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{batch.batch_name}_report.csv"'

    writer = csv.writer(response)

    writer.writerow([
        'Student Name',
        'Email',
        'Phone',
        'Aadhaar / National ID',
        'Income',
        'Percentage',
        'Fraud Score',
        'Status',
        'Fraud Reasons',
    ])

    for application in applications:
        applicant = application.applicant
        academic = AcademicRecord.objects.filter(applicant=applicant).first()
        logs = FraudLog.objects.filter(application=application)

        reasons = " | ".join([log.description for log in logs])

        writer.writerow([
            applicant.name,
            applicant.email,
            applicant.phone,
            applicant.national_id,
            applicant.income,
            academic.percentage if academic else '',
            application.fraud_score,
            application.status,
            reasons,
        ])

    return response
