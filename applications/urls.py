from django.urls import path
from . import views

app_name = 'applications'

urlpatterns = [
    path(
        'batch/<int:batch_id>/applications/',
        views.batch_applications,
        name='batch_applications'
    ),

    path(
        'application/<int:application_id>/edit/',
        views.edit_application,
        name='edit_application'
    ),

    path(
        'batch/<int:batch_id>/download-csv/',
        views.download_batch_csv,
        name='download_batch_csv'
    ),
]