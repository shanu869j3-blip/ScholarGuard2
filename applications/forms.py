from django import forms
from .models import Application


class ApplicationForm(forms.ModelForm):
    applicant_name = forms.CharField(
        label="Student Name",
        max_length=100,
        required=True,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )

    phone = forms.CharField(
        label="Phone Number",
        max_length=15,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )

    aadhaar_number = forms.CharField(
        label="Aadhaar / National ID",
        max_length=50,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )

    income = forms.DecimalField(
        label="Income",
        max_digits=15,
        decimal_places=2,
        required=False,
        widget=forms.NumberInput(attrs={'class': 'form-control'})
    )

    institution_name = forms.CharField(
        label="Institution Name",
        max_length=200,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )

    academic_percentage = forms.DecimalField(
        label="Academic Percentage",
        max_digits=5,
        decimal_places=2,
        required=False,
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'step': '0.01'
        })
    )

    class Meta:
        model = Application
        fields = [
            'status',
            'fraud_score',
            'reviewed_by_admin',
            'reason',
        ]

        widgets = {
            'status': forms.Select(attrs={'class': 'form-control'}),
            'fraud_score': forms.NumberInput(attrs={'class': 'form-control'}),
            'reviewed_by_admin': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'reason': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        application = self.instance

        if application and application.pk and application.applicant:
            applicant = application.applicant
            self.fields['applicant_name'].initial = applicant.name
            self.fields['phone'].initial = applicant.phone
            self.fields['aadhaar_number'].initial = applicant.national_id
            self.fields['income'].initial = applicant.income

            academic = applicant.academic_records.first()
            if academic:
                self.fields['institution_name'].initial = academic.institution_name
                self.fields['academic_percentage'].initial = academic.percentage