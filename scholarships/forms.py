from django import forms
from scholarships.models import Scholarship


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault(
            "widget",
            MultipleFileInput(attrs={
                "class": "form-control",
                "accept": ".pdf",
                "multiple": True
            })
        )
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single_file_clean = super().clean

        if isinstance(data, (list, tuple)):
            return [single_file_clean(file, initial) for file in data]

        return single_file_clean(data, initial)


class ScholarshipForm(forms.ModelForm):
    class Meta:
        model = Scholarship
        fields = [
            'name',
            'amount',
            'eligibility_criteria',
            'min_percentage',
            'max_income',
            'deadline',
        ]

        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'amount': forms.NumberInput(attrs={'class': 'form-control'}),
            'eligibility_criteria': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4
            }),
            'min_percentage': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01'
            }),
            'max_income': forms.NumberInput(attrs={'class': 'form-control'}),
            'deadline': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date'
            }),
        }


class BatchUploadForm(forms.Form):
    batch_name = forms.CharField(
        max_length=200,
        required=True,
        label='Batch Name',
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Example: Merit Scholarship Batch 2026'
        })
    )

    scholarship = forms.ModelChoiceField(
        queryset=Scholarship.objects.all(),
        widget=forms.Select(attrs={'class': 'form-control'}),
        required=True,
        label='Select Scholarship'
    )

    pdf_files = MultipleFileField(
        required=True,
        label='Select Multiple Student PDF Applications'
    )