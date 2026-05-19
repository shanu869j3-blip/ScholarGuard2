from django.urls import path
from . import views


app_name = 'applications'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),

    path('scholarships/add/', views.add_scholarship, name='add_scholarship'),

    path('applications/upload-batch/', views.upload_batch, name='upload_batch'),

    path('applications/batch-history/', views.batch_history, name='batch_history'),

    path('applications/', views.application_list, name='application_list'),

    path('applications/all/', views.application_list, name='all_applications'),
    path('applications/pending/', views.application_list, name='pending_applications'),
    path('applications/suspicious/', views.application_list, name='suspicious_applications'),
    path('applications/fake/', views.application_list, name='fake_applications'),
    path('applications/fraud/', views.application_list, name='fraud_applications'),
    path('applications/genuine/', views.application_list, name='genuine_applications'),

    path(
        'applications/batch/<int:batch_id>/applications/',
        views.batch_applications,
        name='batch_applications'
    ),

    path(
        'applications/edit/<int:application_id>/',
        views.edit_application,
        name='edit_application'
    ),

    path(
        'applications/batch/<int:batch_id>/download-csv/',
        views.download_csv_report,
        name='download_csv_report'
    ),

    path('fraud-logs/', views.fraud_logs, name='fraud_logs'),
]