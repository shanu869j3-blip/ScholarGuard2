import re
import fitz
import pytesseract
from PIL import Image
from django.conf import settings


def extract_text_from_pdf(pdf_path):
    """
    Extract text from PDF using both normal PDF extraction and OCR.
    This helps when merged PDFs contain image-based pages.
    """

    try:
        pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD
    except Exception:
        pass

    full_text = ""

    try:
        doc = fitz.open(pdf_path)

        for page_number in range(len(doc)):
            page = doc[page_number]

            # Normal PDF text extraction
            normal_text = page.get_text() or ""
            full_text += normal_text + "\n"

            # OCR extraction also
            try:
                pix = page.get_pixmap(dpi=300)

                img = Image.frombytes(
                    "RGB",
                    [pix.width, pix.height],
                    pix.samples
                )

                ocr_text = pytesseract.image_to_string(img)
                full_text += ocr_text + "\n"

            except Exception as ocr_error:
                print("OCR error on page", page_number + 1, ":", ocr_error)

        doc.close()

        print("========== EXTRACTED PDF TEXT ==========")
        print(full_text)
        print("========================================")

        return full_text.strip()

    except Exception as e:
        print("PDF extraction error:", e)
        return ""


def clean_student_name(name):
    """
    Clean extra words from extracted student name.
    Example:
    'Of Student Adithyan Ms' -> 'Adithyan Ms'
    'Of Applicant Krishnapriya G' -> 'Krishnapriya G'
    """

    if not name:
        return ""

    name = name.strip()

    remove_words = [
        "Name of Applicant",
        "Name Of Applicant",
        "Applicant Name",
        "Student Name",
        "Full Name",
        "Account Holder Name",
        "Name Of Student",
        "Of Student",
        "of Student",
        "Of Applicant",
        "of Applicant",
        "Applicant",
        "Student",
        "Name",
        ":",
        "-",
    ]

    for word in remove_words:
        name = name.replace(word, "")

    name = re.sub(r"\s+", " ", name).strip()

    stop_words = [
        "Subject", "Course", "Code", "Max", "Marks", "Obtained",
        "Grade", "Credit", "Data", "Str", "Date", "DOB", "Gender",
        "Father", "Mother", "Phone", "Mobile", "Aadhaar", "Aadhar",
        "Income", "Address", "Reg", "No", "School", "College",
        "Department", "University", "Scholarship", "Section",
        "Signature", "Certificate", "Details", "Age", "Class",
        "Institution", "Percentage", "Result"
    ]

    for word in stop_words:
        parts = re.split(
            r"\b" + re.escape(word) + r"\b",
            name,
            flags=re.IGNORECASE
        )
        name = parts[0].strip()

    return name.title()


def get_value_after_label(text, labels):
    """
    Read value from line-based text.

    Example:
    Full Name Krishnapriya G
    Mobile Number 7654321098
    """

    lines = [line.strip() for line in text.splitlines() if line.strip()]

    for line in lines:
        for label in labels:
            pattern = r"^" + re.escape(label) + r"\s*[:\-]?\s*(.+)$"
            match = re.search(pattern, line, re.IGNORECASE)

            if match:
                return match.group(1).strip()

    return ""


def extract_student_name(text):
    """
    Extract actual student name.
    Priority:
    1. Full Name
    2. Student Name
    3. Name of Applicant
    4. certify that pattern
    """

    value = get_value_after_label(text, [
        "Full Name",
        "Student Name",
        "Name of Applicant",
        "Applicant Name",
        "Account Holder Name",
        "Name",
    ])

    if value:
        cleaned = clean_student_name(value)
        if cleaned:
            return cleaned

    clean_text = text.replace("\n", " ")
    clean_text = re.sub(r"\s+", " ", clean_text)

    name_patterns = [
        r"Full\s*Name\s*[:\-]?\s*([A-Za-z ]{2,80})",
        r"Student\s*Name\s*[:\-]?\s*([A-Za-z ]{2,80})",
        r"Name\s*of\s*Applicant\s*[:\-]?\s*([A-Za-z ]{2,80})",
        r"Applicant\s*Name\s*[:\-]?\s*([A-Za-z ]{2,80})",
        r"Of\s*Student\s*([A-Za-z ]{2,80})",
        r"Of\s*Applicant\s*([A-Za-z ]{2,80})",
        r"This\s+is\s+to\s+certify\s+that\s+([A-Za-z ]{2,80})",
        r"certify\s+that\s+([A-Za-z ]{2,80})",
    ]

    for pattern in name_patterns:
        match = re.search(pattern, clean_text, re.IGNORECASE)

        if match:
            cleaned = clean_student_name(match.group(1))
            if cleaned:
                return cleaned

    return ""


def extract_institution_name(text):
    """
    Extract school/college/institution name from PDF.
    """

    value = get_value_after_label(text, [
        "College Name",
        "Institution Name",
        "School Name",
        "School",
        "Institution",
        "College",
    ])

    if value:
        institution = value.strip()

        institution = re.split(
            r"\b(Phone|District|Date|Department|Course|University|Reg|Year|Academic|Gender|DOB)\b",
            institution,
            flags=re.IGNORECASE
        )[0].strip()

        return institution

    clean_text = text.replace("\n", " ")
    clean_text = re.sub(r"\s+", " ", clean_text)

    institution_patterns = [
        r"College\s*Name\s*[:\-]?\s*([A-Za-z0-9 &.,'-]{3,120})",
        r"Institution\s*Name\s*[:\-]?\s*([A-Za-z0-9 &.,'-]{3,120})",
        r"School\s*Name\s*[:\-]?\s*([A-Za-z0-9 &.,'-]{3,120})",
        r"School\s*[:\-]?\s*([A-Za-z0-9 &.,'-]{3,120})",
        r"(Government\s+[A-Za-z &.'-]+School[A-Za-z &.,'-]*)",
        r"(Government\s+[A-Za-z &.'-]+College[A-Za-z &.,'-]*)",
    ]

    for pattern in institution_patterns:
        match = re.search(pattern, clean_text, re.IGNORECASE)

        if match:
            institution = match.group(1).strip()

            institution = re.split(
                r"\b(Phone|District|Date|Department|Course|University|Reg|Year|Academic|Gender|DOB)\b",
                institution,
                flags=re.IGNORECASE
            )[0].strip()

            return institution

    return ""


def extract_application_details(text):
    """
    Extract important applicant details from uploaded PDF text.
    """

    details = {
        "student_name": "",
        "phone": "",
        "aadhaar_number": "",
        "income": 0,
        "percentage": 0,
        "institution_name": "",
    }

    if not text:
        return details

    clean_text = text.replace("\n", " ")
    clean_text = re.sub(r"\s+", " ", clean_text)

    # Student name
    details["student_name"] = extract_student_name(text)

    # Institution name
    details["institution_name"] = extract_institution_name(text)

    # Phone / Mobile
    phone_value = get_value_after_label(text, [
        "Mobile Number",
        "Contact Number",
        "Phone Number",
        "Phone",
        "Mobile",
        "Contact",
    ])

    phone_match = re.search(r"\b[6-9]\d{9}\b", phone_value)

    if not phone_match:
        phone_match = re.search(r"\b[6-9]\d{9}\b", clean_text)

    if phone_match:
        details["phone"] = phone_match.group(0).strip()

    # Aadhaar / National ID
    aadhaar_value = get_value_after_label(text, [
        "Aadhaar Number",
        "Aadhar Number",
        "Aadhaar No",
        "Aadhar No",
        "Aadhaar",
        "Aadhar",
        "National ID",
        "ID Number",
    ])

    aadhaar_match = re.search(
        r"\b\d{4}\s?\d{4}\s?\d{4}\b",
        aadhaar_value
    )

    if not aadhaar_match:
        aadhaar_match = re.search(
            r"\b\d{4}\s?\d{4}\s?\d{4}\b",
            clean_text
        )

    if aadhaar_match:
        details["aadhaar_number"] = (
            aadhaar_match.group(0)
            .replace(" ", "")
            .strip()
        )

    # Income extraction
    income_patterns = [
        r"Annual\s*Family\s*Income.*?(?:Rs\.?|₹|Rupees)?\s*([\d,]+(?:\.\d{1,2})?)",
        r"Family\s*Income.*?(?:Rs\.?|₹|Rupees)?\s*([\d,]+(?:\.\d{1,2})?)",
        r"Annual\s*Income.*?(?:Rs\.?|₹|Rupees)?\s*([\d,]+(?:\.\d{1,2})?)",
        r"total\s*annual\s*income.*?(?:Rs\.?|₹|Rupees)?\s*([\d,]+(?:\.\d{1,2})?)",
        r"certified\s+to\s+be\s+Rs\.?\s*([\d,]+(?:\.\d{1,2})?)",
        r"Rs\.?\s*([\d,]+(?:\.\d{1,2})?)\s*/-",
        r"₹\s*([\d,]+(?:\.\d{1,2})?)",
    ]

    found_incomes = []

    for pattern in income_patterns:
        matches = re.findall(pattern, clean_text, re.IGNORECASE)

        for value in matches:
            try:
                amount = float(value.replace(",", ""))

                # Avoid capturing dates/page numbers/marks
                if 1000 <= amount <= 1000000:
                    found_incomes.append(amount)

            except Exception:
                pass

    if found_incomes:
        details["income"] = max(found_incomes)

    # Academic percentage extraction
    percentage_patterns = [
        r"SSLC\s*Percentage\s*[:\-]?\s*([0-9]{1,3}(?:\.\d{1,2})?)\s*%",
        r"Academic\s*Percentage\s*[:\-]?\s*([0-9]{1,3}(?:\.\d{1,2})?)\s*%",
        r"Percentage\s*[:\-]?\s*([0-9]{1,3}(?:\.\d{1,2})?)\s*%",
        r"([0-9]{1,3}(?:\.\d{1,2})?)\s*%",
    ]

    for pattern in percentage_patterns:
        match = re.search(pattern, clean_text, re.IGNORECASE)

        if match:
            try:
                percentage = float(match.group(1))
                if 0 <= percentage <= 100:
                    details["percentage"] = percentage
                    break
            except Exception:
                pass

    print("========== EXTRACTED DETAILS ==========")
    print(details)
    print("=======================================")

    return details


def calculate_fraud_score(
    details,
    existing_aadhaar=False,
    existing_phone=False,
    scholarship=None
):
    """
    Rule-based fraud scoring.
    0-30   Genuine
    31-69  Suspicious
    70+    Fraud
    """

    score = 0
    reasons = []

    if existing_aadhaar:
        score += 50
        reasons.append("Duplicate Aadhaar/National ID detected")

    if existing_phone:
        score += 25
        reasons.append("Duplicate phone number detected")

    income = details.get("income", 0)
    percentage = details.get("percentage", 0)

    try:
        income = float(income)
    except Exception:
        income = 0

    try:
        percentage = float(percentage)
    except Exception:
        percentage = 0

    if income <= 0:
        score += 20
        reasons.append("Income missing or invalid")

    if not details.get("student_name"):
        score += 20
        reasons.append("Student name missing")

    if not details.get("aadhaar_number"):
        score += 30
        reasons.append("Aadhaar/National ID missing")

    if not details.get("phone"):
        score += 15
        reasons.append("Phone number missing")

    # Scholarship eligibility checking
    if scholarship:
        try:
            if income > float(scholarship.max_income):
                score += 25
                reasons.append("Income exceeds scholarship eligibility limit")
        except Exception:
            pass

        try:
            if percentage > 0 and percentage < float(scholarship.min_percentage):
                score += 25
                reasons.append("Academic percentage is below required minimum")
        except Exception:
            pass

    if score >= 70:
        risk_level = "High"
        status = "Fraud"
    elif score >= 31:
        risk_level = "Medium"
        status = "Suspicious"
    else:
        risk_level = "Low"
        status = "Genuine"

    reason_text = (
        ", ".join(reasons)
        if reasons
        else "Eligible and no major issue detected"
    )

    return score, risk_level, status, reason_text