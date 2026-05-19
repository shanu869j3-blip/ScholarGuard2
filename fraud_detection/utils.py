import re
from decimal import Decimal
from datetime import datetime

import fitz
import pytesseract
from PIL import Image

from applications.models import Applicant, AcademicRecord, Application
from fraud_detection.models import FraudLog


# Tesseract OCR path
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


def clean_text(text):
    """Clean OCR text."""
    text = text.replace("\n", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def extract_text_from_scanned_pdf(pdf_path):
    """Convert scanned/image PDF pages to images and extract text using OCR."""
    full_text = ""

    pdf_document = fitz.open(pdf_path)

    for page_number, page in enumerate(pdf_document, start=1):
        pix = page.get_pixmap(matrix=fitz.Matrix(3, 3))
        image_path = f"temp_page_{page_number}.png"
        pix.save(image_path)

        image = Image.open(image_path)
        page_text = pytesseract.image_to_string(image)

        full_text += f"\n--- PAGE {page_number} ---\n"
        full_text += page_text

    pdf_document.close()
    return full_text


def find_value(text, patterns, default=""):
    """Try multiple regex patterns and return first matched value."""
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1).strip()
    return default


def clean_name(name):
    """Remove unwanted OCR words from name."""
    stop_words = [
        "Date of Birth",
        "DOB",
        "Father",
        "Father Name",
        "Father's Name",
        "Mother",
        "Mother Name",
        "Mother's Name",
        "Aadhaar",
        "Aadhar",
        "Permanent Address",
        "Phone",
        "Mobile",
        "Email",
        "E-mail",
        "Annual",
        "Income",
    ]

    for word in stop_words:
        if word.lower() in name.lower():
            name = re.split(word, name, flags=re.IGNORECASE)[0]

    return name.strip()


def clean_phone(phone):
    """Clean phone number."""
    phone = str(phone).strip()
    phone = phone.replace(" ", "")
    phone = phone.replace("-", "")
    phone = phone.replace(".", "")
    phone = phone.replace(",", "")

    if not phone:
        return "NotFound"

    return phone


def clean_number(value):
    """
    Convert OCR number text to a clean number.

    Examples:
    ₹ 1 00, 000/- -> 100000
    ₹ 1,00,000/-  -> 100000
    ₹ 52,000/-    -> 52000
    Rs. 100000    -> 100000
    """
    value = str(value)

    value = value.replace(",", "")
    value = value.replace(" ", "")
    value = value.replace("/-", "")
    value = value.replace("Rs.", "")
    value = value.replace("Rs", "")
    value = value.replace("INR", "")
    value = value.replace("₹", "")
    value = value.replace("Rupees", "")

    digits = re.sub(r"[^\d.]", "", value)

    return digits if digits else "0"


def clean_percentage(value):
    """Extract percentage number."""
    match = re.search(r"\d+(\.\d+)?", str(value))
    if match:
        return match.group(0)
    return "0"


def convert_dob(dob_text):
    """Convert DOB to Django date format."""
    dob_text = str(dob_text).strip()

    for fmt in ["%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d"]:
        try:
            return datetime.strptime(dob_text, fmt).date()
        except ValueError:
            pass

    return datetime.strptime("2004-01-01", "%Y-%m-%d").date()


def is_valid_value(value):
    """Avoid duplicate checking for missing/default OCR values."""
    value = str(value).strip().lower()

    invalid_values = [
        "",
        "notfound",
        "not found",
        "notfound@example.com",
        "unknown",
        "0000000000",
        "notavailable",
        "not available",
        "none",
        "null",
        "0",
        "00",
        "000",
    ]

    return value not in invalid_values


def create_fraud_log(application, fraud_type, score, description):
    FraudLog.objects.create(
        application=application,
        batch=application.batch,
        fraud_type=fraud_type,
        fraud_score=score,
        description=description
    )


def calculate_fraud_score(application):
    applicant = application.applicant
    scholarship = application.scholarship

    score = 0
    reasons = []

    duplicate_national_id = False
    duplicate_phone = False
    duplicate_bank = False

    # Duplicate Aadhaar check
    if is_valid_value(applicant.national_id):
        duplicate_national_id = Applicant.objects.filter(
            national_id=applicant.national_id
        ).exclude(id=applicant.id).exists()

        if duplicate_national_id:
            score += 50
            reasons.append("⚠ Duplicate Aadhaar Detected")

    # Duplicate phone check
    if is_valid_value(applicant.phone):
        duplicate_phone = Applicant.objects.filter(
            phone=applicant.phone
        ).exclude(id=applicant.id).exists()

        if duplicate_phone:
            score += 20
            reasons.append("⚠ Duplicate phone number detected")

    # Duplicate bank account check
    if is_valid_value(applicant.bank_account_no):
        duplicate_bank = Applicant.objects.filter(
            bank_account_no=applicant.bank_account_no
        ).exclude(id=applicant.id).exists()

        if duplicate_bank:
            score += 40
            reasons.append("⚠ Duplicate bank account detected")

    # Income eligibility check
    if applicant.income > scholarship.max_income:
        score += 20
        reasons.append("⚠ Suspicious Income Certificate")

    # Academic percentage check
    academic = AcademicRecord.objects.filter(applicant=applicant).first()

    if academic and academic.percentage < scholarship.min_percentage:
        score += 20
        reasons.append("⚠ Academic percentage below eligibility")

    # Final status
    if score >= 70:
        application.status = "fake"
        reasons.append(f"⚠ {applicant.name} application marked as fake")
    elif score >= 40:
        application.status = "suspicious"
        reasons.append(f"⚠ {applicant.name} flagged as suspicious")
    else:
        application.status = "genuine"
        reasons.append(f"✔ {applicant.name} application verified")

    application.fraud_score = score
    application.is_duplicate = duplicate_national_id or duplicate_phone or duplicate_bank
    application.save()

    for reason in reasons:
        create_fraud_log(
            application=application,
            fraud_type=reason,
            score=score,
            description=reason
        )

    return score, reasons


def extract_income_from_text(text):
    """
    Strong income extraction for OCR text.

    Supports:
    Annual Family Income: ₹ 1 00, 000/-
    Annual Family Income: ₹ 1,00,000/-
    Annual Family Income: ₹ 100000/-
    Annual Family Income: Rs. 52000
    """

    income_patterns = [
        r"Annual\s+Family\s+Income\s*[:\-]?\s*(?:₹|Rs\.?|INR|Rupees)?\s*([0-9,\s]{4,15})",
        r"Annual\s+Income\s*[:\-]?\s*(?:₹|Rs\.?|INR|Rupees)?\s*([0-9,\s]{4,15})",
        r"Family\s+Income\s*[:\-]?\s*(?:₹|Rs\.?|INR|Rupees)?\s*([0-9,\s]{4,15})",
        r"Income\s*[:\-]?\s*(?:₹|Rs\.?|INR|Rupees)?\s*([0-9,\s]{4,15})",
        r"Annual\s+Family\s+Income.*?(?:₹|Rs\.?|INR|Rupees)?\s*([0-9,\s]{4,15})",
        r"Income.*?(?:₹|Rs\.?|INR|Rupees)?\s*([0-9,\s]{4,15})",
        r"(?:₹|Rs\.?|INR|Rupees)\s*([0-9,\s]{4,15})",
    ]

    income = find_value(text, income_patterns, "0")
    cleaned_income = clean_number(income)

    # Avoid capturing Aadhaar number as income
    if len(cleaned_income) > 7:
        return "0"

    return cleaned_income

def split_students_from_ocr_text(text):
    """
    Split one batch PDF OCR text into multiple student application sections.
    Each student application starts from 'Name of Student'.
    """

    parts = re.split(r"(?=Name of Student)", text, flags=re.IGNORECASE)

    student_sections = []

    for part in parts:
        if re.search(r"Name of Student", part, re.IGNORECASE):
            student_sections.append(part)

    return student_sections


def analyze_uploaded_pdf(batch):
    """
    Analyze uploaded batch PDF.
    Supports multiple student applications in one PDF.
    """

    pdf_path = batch.batch_pdf.path

    try:
        raw_text = extract_text_from_scanned_pdf(pdf_path)
    except Exception as e:
        batch.status = "OCR Failed"
        batch.total_applications = 0
        batch.save()
        print("OCR ERROR:", e)
        return

    text = clean_text(raw_text)

    print("===== OCR TEXT START =====")
    print(text)
    print("===== OCR TEXT END =====")

    student_sections = split_students_from_ocr_text(text)

    if not student_sections:
        batch.status = "Extraction Failed"
        batch.total_applications = 0
        batch.save()
        return

    created_count = 0

    for student_text in student_sections:

        name = find_value(student_text, [
            r"Name of Student\s*[:\-]?\s*([A-Za-z ]+?)(?=\s+Date of Birth|\s+DOB|\s+Father|\s+Mother|\s+Aadhaar|\s+Aadhar|\s+Permanent Address|\s+Phone|\s+Mobile|\s+E-mail|\s+Email)",
            r"Student Name\s*[:\-]?\s*([A-Za-z ]+?)(?=\s+Register|\s+Course|\s+College|\s+Examination|\s+Date|\s+DOB)",
            r"Applicant Name\s*[:\-]?\s*([A-Za-z ]+?)(?=\s+Date|\s+DOB|\s+Father|\s+Mother|\s+Aadhaar|\s+Aadhar)",
            r"Name\s*[:\-]?\s*([A-Za-z ]+?)(?=\s+Date|\s+DOB|\s+Father|\s+Mother|\s+Aadhaar|\s+Aadhar)",
        ], "Unknown")

        name = clean_name(name)

        dob = find_value(student_text, [
            r"Date of Birth\s*[:\-]?\s*(\d{2}[\/\-]\d{2}[\/\-]\d{4})",
            r"Date of Birth\s+(\d{2}[\/\-]\d{2}[\/\-]\d{4})",
            r"DOB\s*[:\-]?\s*(\d{2}[\/\-]\d{2}[\/\-]\d{4})",
            r"DOB\s+(\d{2}[\/\-]\d{2}[\/\-]\d{4})",
        ], "01/01/2004")

        email = find_value(student_text, [
            r"E-?mail\s*[:\-]?\s*([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})",
            r"Email\s*[:\-]?\s*([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})",
        ], "notfound@example.com")

        phone = find_value(student_text, [
            r"Phone No\.?\s*[:\-]?\s*([0-9Xx ]{8,15})",
            r"Mobile No\.?\s*[:\-]?\s*([0-9Xx ]{8,15})",
            r"Mobile\s*[:\-]?\s*([0-9Xx ]{8,15})",
            r"Contact No\.?\s*[:\-]?\s*([0-9Xx ]{8,15})",
            r"(\d{10})",
            r"(\d{2}[Xx]{6,8})",
        ], "NotFound")

        phone = clean_phone(phone)

        national_id = find_value(student_text, [
            r"Aadhaar No\.?\s*[:\-]?\s*([0-9 ]{12,20})",
            r"Aadhar No\.?\s*[:\-]?\s*([0-9 ]{12,20})",
            r"Aadhaar\s*[:\-]?\s*([0-9 ]{12,20})",
            r"Aadhar\s*[:\-]?\s*([0-9 ]{12,20})",
            r"(\d{4}\s*\d{4}\s*\d{4})",
        ], "NOTFOUND")

        national_id = national_id.replace(" ", "")

        address = find_value(student_text, [
            r"Permanent Address\s*[:\-]?\s*(.*?)(?=\s+Phone|\s+Mobile|\s+E-mail|\s+Email|\s+Section B|\s+University)",
            r"Address\s*[:\-]?\s*(.*?)(?=\s+Annual|\s+Income|\s+Date|\s+Phone|\s+Mobile|\s+Email|$)",
        ], "Not Found")

        percentage = find_value(student_text, [
            r"Previous Exam %\s*[:\-]?\s*([0-9.]+)",
            r"Previous Exam\s*%\s*[:\-]?\s*([0-9.]+)",
            r"Overall Percentage\s*[:\-]?\s*([0-9.]+)",
            r"CGPA\s*/\s*Percentage\s*\(Last Exam\)\s*[:\-]?\s*([0-9.]+)",
            r"CGPA\s*/\s*Percentage.*?([0-9.]+)",
            r"Percentage\s*[:\-]?\s*([0-9.]+)",
            r"TOTAL\s+\d+\s+\d+\s+([0-9.]+)",
        ], "0")

        income = extract_income_from_text(student_text)

        bank_account_no = find_value(student_text, [
            r"Account No\.?\s*[:\-]?\s*([Xx0-9 ]+)",
            r"Account Number\s*[:\-]?\s*([Xx0-9 ]+)",
            r"Bank Account No\.?\s*[:\-]?\s*([Xx0-9 ]+)",
            r"Bank Account\s*[:\-]?\s*([Xx0-9 ]+)",
        ], "NOTFOUND")

        bank_account_no = bank_account_no.strip().replace(" ", "")

        institution_name = find_value(student_text, [
            r"College\s*/\s*Institution\s*[:\-]?\s*([A-Za-z ,]+?)(?=\s+Year|\s+Course|\s+Register|\s+Examination)",
            r"College\s*[:\-]?\s*([A-Za-z ,]+?)(?=\s+Course|\s+Register|\s+Examination)",
            r"Institution\s*[:\-]?\s*([A-Za-z ,]+?)(?=\s+Course|\s+Register|\s+Examination)",
        ], "Calicut University Centre")

        qualification = find_value(student_text, [
            r"Course\s*/\s*Programme\s*[:\-]?\s*([A-Za-z.() ]+?)(?=\s+College|\s+Year|\s+Register|\s+Previous|\s+Section)",
            r"Course\s*[:\-]?\s*([A-Za-z.() ]+?)(?=\s+Register|\s+Previous|\s+Section)",
            r"Qualification\s*[:\-]?\s*([A-Za-z.() ]+)",
        ], "Degree")

        print("===== STUDENT EXTRACTED =====")
        print("Name:", name)
        print("DOB:", dob)
        print("Email:", email)
        print("Phone:", phone)
        print("Aadhaar:", national_id)
        print("Income:", income)
        print("Percentage:", percentage)
        print("Bank:", bank_account_no)
        print("=============================")

        if not name or name == "Unknown":
            continue

        dob_value = convert_dob(dob)
        income_value = Decimal(clean_number(income))
        percentage_value = Decimal(clean_percentage(percentage))

        total_marks = 650
        marks_obtained = int((float(percentage_value) / 100) * total_marks)

        applicant = Applicant.objects.create(
            batch=batch,
            name=name,
            email=email,
            phone=phone,
            date_of_birth=dob_value,
            address=address,
            national_id=national_id,
            income=income_value,
            bank_account_no=bank_account_no,
        )

        AcademicRecord.objects.create(
            applicant=applicant,
            institution_name=institution_name,
            qualification=qualification,
            year_of_passing=2025,
            total_marks=total_marks,
            marks_obtained=marks_obtained,
            percentage=percentage_value,
            grade="A",
            marks_verified=True,
        )

        application = Application.objects.create(
            applicant=applicant,
            scholarship=batch.scholarship,
            batch=batch,
        )

        calculate_fraud_score(application)

        created_count += 1

    batch.total_applications = Application.objects.filter(batch=batch).count()

    if created_count > 0:
        batch.status = "Analyzed"
    else:
        batch.status = "Extraction Failed"

    batch.save()