import csv

from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse
from django.contrib import messages

from scholarships.models import Scholarship, BatchUpload
from scholarships.forms import ScholarshipForm, BatchUploadForm

from applications.models import (
    Applicant,
    AcademicRecord,
    Application,
    Document,
    FraudLog,
)
from applications.forms import ApplicationForm

from .utils import (
    extract_text_from_pdf,
    extract_application_details,
    calculate_fraud_score,
)


def dashboard(request):
    total_batches = BatchUpload.objects.count()
    total_applications = Application.objects.count()

    pending_count = Application.objects.filter(status='Pending').count()
    genuine_count = Application.objects.filter(status='Genuine').count()
    suspicious_count = Application.objects.filter(status='Suspicious').count()
    fake_count = Application.objects.filter(status='Fake').count()
    fraud_alerts = FraudLog.objects.count()

    recent_fraud_logs = FraudLog.objects.select_related(
        'application',
        'application__applicant'
    ).order_by('-detected_at')[:5]

    context = {
        'total_batches': total_batches,
        'total_applications': total_applications,
        'pending_count': pending_count,
        'genuine_count': genuine_count,
        'suspicious_count': suspicious_count,
        'fake_count': fake_count,
        'fraud_alerts': fraud_alerts,
        'recent_fraud_logs': recent_fraud_logs,
    }

    return render(request, 'scholarships/dashboard.html', context)


def add_scholarship(request):
    if request.method == 'POST':
        form = ScholarshipForm(request.POST)

        if form.is_valid():
            form.save()
            messages.success(request, 'Scholarship added successfully.')
            return redirect('applications:dashboard')
    else:
        form = ScholarshipForm()

    return render(request, 'scholarships/add_scholarship.html', {
        'form': form
    })


def upload_batch(request):
    if request.method == 'POST':
        form = BatchUploadForm(request.POST, request.FILES)

        if form.is_valid():
            batch_name = form.cleaned_data.get('batch_name', 'Scholarship Batch')
            scholarship = form.cleaned_data['scholarship']
            pdf_files = request.FILES.getlist('pdf_files')

            success_count = 0
            failed_count = 0

            if not pdf_files:
                messages.error(request, 'Please select at least one PDF file.')
                return redirect('applications:upload_batch')

            for pdf_file in pdf_files:
                batch = BatchUpload.objects.create(
                    batch_name=batch_name,
                    scholarship=scholarship,
                    pdf_file=pdf_file,
                    status='Processing',
                    total_applications=0
                )

                try:
                    extracted_text = extract_text_from_pdf(batch.pdf_file.path)

                    if not extracted_text or extracted_text.strip() == '':
                        batch.status = 'Extraction Failed'
                        batch.error_message = 'No readable text found in PDF.'
                        batch.total_applications = 0
                        batch.save()
                        failed_count += 1
                        continue

                    details = extract_application_details(extracted_text)

                    student_name = details.get('student_name') or 'Unknown Student'
                    phone = details.get('phone') or ''
                    aadhaar_number = details.get('aadhaar_number') or ''
                    income = details.get('income') or 0
                    percentage = details.get('percentage') or 0
                    institution_name = details.get('institution_name') or ''

                    existing_aadhaar = False
                    existing_phone = False

                    if aadhaar_number:
                        existing_aadhaar = Applicant.objects.filter(
                            national_id=aadhaar_number
                        ).exists()

                    if phone:
                        existing_phone = Applicant.objects.filter(
                            phone=phone
                        ).exists()

                    fraud_score, risk_level, old_status, reason = calculate_fraud_score(
                        {
                            'student_name': student_name,
                            'phone': phone,
                            'aadhaar_number': aadhaar_number,
                            'income': income,
                            'percentage': percentage,
                        },
                        existing_aadhaar=existing_aadhaar,
                        existing_phone=existing_phone,
                        scholarship=scholarship
                    )

                    if old_status == 'Fraud':
                        status = 'Fake'
                    elif old_status == 'Suspicious':
                        status = 'Suspicious'
                    else:
                        status = 'Genuine'

                    applicant = Applicant.objects.create(
                        name=student_name,
                        phone=phone,
                        national_id=aadhaar_number,
                        income=income
                    )

                    application = Application.objects.create(
                        applicant=applicant,
                        scholarship=scholarship,
                        batch=batch,
                        status=status,
                        fraud_score=fraud_score,
                        is_duplicate=existing_aadhaar or existing_phone,
                        reason=reason,
                        extracted_text=extracted_text
                    )

                    AcademicRecord.objects.create(
                        applicant=applicant,
                        institution_name=institution_name,
                        qualification='SSLC / Academic Record',
                        percentage=percentage,
                        marks_verified=True if percentage else False
                    )

                    Document.objects.create(
                        application=application,
                        doc_type='Application PDF',
                        file_name=pdf_file.name,
                        verification_status='Extracted',
                        extracted_text=extracted_text
                    )

                    if status in ['Suspicious', 'Fake']:
                        FraudLog.objects.create(
                            application=application,
                            batch=batch,
                            fraud_type=status,
                            fraud_score=fraud_score,
                            description=reason
                        )

                    batch.status = 'Completed'
                    batch.total_applications = 1
                    batch.error_message = ''
                    batch.save()

                    success_count += 1

                except Exception as e:
                    batch.status = 'Extraction Failed'
                    batch.error_message = str(e)
                    batch.total_applications = 0
                    batch.save()
                    failed_count += 1

            messages.success(
                request,
                f'{success_count} PDF(s) processed successfully. {failed_count} PDF(s) failed.'
            )

            return redirect('applications:batch_history')

        messages.error(request, 'Please correct the errors below.')

    else:
        form = BatchUploadForm()

    return render(request, 'scholarships/upload_batch.html', {
        'form': form
    })


def batch_history(request):
    batches = BatchUpload.objects.select_related(
        'scholarship'
    ).order_by('-uploaded_at')

    return render(request, 'scholarships/batch_history.html', {
        'batches': batches
    })


def batch_applications(request, batch_id):
    batch = get_object_or_404(BatchUpload, id=batch_id)

    applications = Application.objects.filter(batch=batch).select_related(
        'applicant',
        'scholarship',
        'batch'
    ).prefetch_related(
        'applicant__academic_records'
    )

    fraud_logs = FraudLog.objects.filter(batch=batch).select_related(
        'application',
        'application__applicant'
    )

    context = {
        'batch': batch,
        'applications': applications,
        'fraud_logs': fraud_logs,
        'genuine_count': applications.filter(status='Genuine').count(),
        'suspicious_count': applications.filter(status='Suspicious').count(),
        'fake_count': applications.filter(status='Fake').count(),
    }

    return render(request, 'applications/batch_applications.html', context)


def application_list(request):
    url_name = request.resolver_match.url_name

    applications = Application.objects.select_related(
        'applicant',
        'scholarship',
        'batch'
    ).prefetch_related(
        'applicant__academic_records'
    ).order_by('-submission_date')

    page_title = 'All Applications'

    if url_name == 'pending_applications':
        applications = applications.filter(status='Pending')
        page_title = 'Pending Applications'

    elif url_name == 'genuine_applications':
        applications = applications.filter(status='Genuine')
        page_title = 'Genuine Applications'

    elif url_name == 'suspicious_applications':
        applications = applications.filter(status='Suspicious')
        page_title = 'Suspicious Applications'

    elif url_name == 'fake_applications':
        applications = applications.filter(status='Fake')
        page_title = 'Fake Applications'

    elif url_name == 'fraud_applications':
        applications = applications.filter(status='Fake')
        page_title = 'Fake Applications'

    return render(request, 'scholarships/application_list.html', {
        'applications': applications,
        'page_title': page_title
    })


def edit_application(request, application_id):
    application = get_object_or_404(
        Application.objects.select_related('applicant', 'scholarship', 'batch'),
        id=application_id
    )

    if request.method == 'POST':
        form = ApplicationForm(request.POST, instance=application)

        if form.is_valid():
            application = form.save(commit=False)
            applicant = application.applicant

            if applicant:
                applicant.name = form.cleaned_data['applicant_name']
                applicant.phone = form.cleaned_data['phone']
                applicant.national_id = form.cleaned_data['aadhaar_number']
                applicant.income = form.cleaned_data['income'] or 0
                applicant.save()

                academic = applicant.academic_records.first()

                if not academic:
                    academic = AcademicRecord.objects.create(applicant=applicant)

                academic.institution_name = form.cleaned_data.get('institution_name') or ''
                academic.percentage = form.cleaned_data.get('academic_percentage') or 0
                academic.qualification = 'SSLC / Academic Record'
                academic.marks_verified = True if academic.percentage else False
                academic.save()

                existing_aadhaar = False
                existing_phone = False

                if applicant.national_id:
                    existing_aadhaar = Applicant.objects.filter(
                        national_id=applicant.national_id
                    ).exclude(id=applicant.id).exists()

                if applicant.phone:
                    existing_phone = Applicant.objects.filter(
                        phone=applicant.phone
                    ).exclude(id=applicant.id).exists()

                fraud_score, risk_level, old_status, reason = calculate_fraud_score(
                    {
                        'student_name': applicant.name,
                        'phone': applicant.phone,
                        'aadhaar_number': applicant.national_id,
                        'income': applicant.income,
                        'percentage': academic.percentage,
                    },
                    existing_aadhaar=existing_aadhaar,
                    existing_phone=existing_phone,
                    scholarship=application.scholarship
                )

                if old_status == 'Fraud':
                    application.status = 'Fake'
                elif old_status == 'Suspicious':
                    application.status = 'Suspicious'
                else:
                    application.status = 'Genuine'

                application.fraud_score = fraud_score
                application.reason = reason
                application.reviewed_by_admin = True

            application.save()

            if application.status in ['Suspicious', 'Fake']:
                FraudLog.objects.update_or_create(
                    application=application,
                    defaults={
                        'batch': application.batch,
                        'fraud_type': application.status,
                        'fraud_score': application.fraud_score,
                        'description': application.reason,
                    }
                )
            else:
                FraudLog.objects.filter(application=application).delete()

            messages.success(
                request,
                'Application updated and fraud score recalculated successfully.'
            )

            if application.batch:
                return redirect(
                    'applications:batch_applications',
                    batch_id=application.batch.id
                )

            return redirect('applications:application_list')

    else:
        form = ApplicationForm(instance=application)

    return render(request, 'applications/edit_application.html', {
        'form': form,
        'application': application
    })


def fraud_logs(request):
    fraud_logs = FraudLog.objects.select_related(
        'application',
        'application__applicant',
        'application__scholarship'
    ).order_by('-detected_at')

    return render(request, 'scholarships/fraud_logs.html', {
        'fraud_logs': fraud_logs
    })


def download_csv_report(request, batch_id):
    batch = get_object_or_404(BatchUpload, id=batch_id)

    applications = Application.objects.filter(batch=batch).select_related(
        'applicant',
        'scholarship',
        'batch'
    ).prefetch_related(
        'applicant__academic_records'
    )

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = (
        f'attachment; filename="batch_{batch.id}_report.csv"'
    )

    writer = csv.writer(response)

    writer.writerow([
        'Student Name',
        'Phone',
        'Aadhaar/National ID',
        'Income',
        'Institution Name',
        'Academic Percentage',
        'Scholarship',
        'Fraud Score',
        'Status',
        'Reason',
    ])

    for app in applications:
        academic = None

        if app.applicant:
            academic = app.applicant.academic_records.first()

        writer.writerow([
            app.student_name,
            app.phone,
            app.aadhaar_number,
            app.income,
            academic.institution_name if academic else '',
            academic.percentage if academic else '',
            app.scholarship.name if app.scholarship else '',
            app.fraud_score,
            app.status,
            app.reason,
        ])

    return response