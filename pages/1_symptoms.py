
import re
import os
import streamlit as st
from openai import OpenAI

# -------------------------
# App Setup
# -------------------------
st.set_page_config(page_title="AI Doctor | Symptoms", page_icon="🩺", layout="wide")

col1, col2 = st.columns([1, 1])  # two equal-width columns
with col1:
    st.image("assets/ai_doctor_hero.jpg", use_container_width=True)
with col2:
    st.image("assets/h4u_logo.png", use_container_width=True)

st.title("🩺 AI Symptom Checker")
st.markdown("Describe your symptoms and/or upload a medical image for AI-powered suggestions (not a diagnosis).")

# -------------------------
api_key = os.getenv("OPENAI_API_KEY")
client = OpenAI(api_key=api_key)



# -------------------------
# Helpers
# -------------------------
def _normalize_zip(raw: str | None) -> str | None:
    if not raw:
        return None
    m = re.match(r"^\s*(\d{5})(?:-\d{4})?\s*$", raw)
    return m.group(1) if m else None

# Condition keywords → specialty suggestions (expand as needed)
CONDITION_TO_SPECIALTIES = [
    (["heart", "chest pain", "arrhythmia", "angina"], ["Cardiology", "Emergency Medicine", "Internal Medicine"]),
    (["shortness of breath", "wheezing", "pneumonia", "bronchitis"], ["Pulmonary Disease", "Internal Medicine"]),
    (["covid", "influenza", "flu", "infection", "malaria"], ["Infectious Disease", "Internal Medicine"]),
    (["migraine", "headache", "seizure", "numbness"], ["Neurology", "Emergency Medicine"]),
    (["anxiety", "depression", "panic"], ["Psychiatry", "Psychology"]),
    (["rash", "acne", "eczema", "psoriasis"], ["Dermatology"]),
    (["stomach", "abdominal pain", "gastro", "gi", "acid reflux", "gerd", "ulcer", "diarrhea"], ["Gastroenterology", "Internal Medicine"]),
    (["uti", "urinary", "kidney stone", "prostate"], ["Urology"]),
    (["diabetes", "thyroid", "hormone"], ["Endocrinology", "Internal Medicine"]),
    (["twisted ankle", "sprain", "knee", "joint", "fracture", "back pain"], ["Orthopaedic Surgery", "Sports Medicine", "Podiatry"]),
    (["pregnancy", "prenatal", "pelvic pain"], ["Obstetrics & Gynecology"]),
    (["ear pain", "sore throat", "sinus", "tonsillitis"], ["Otolaryngology", "Family Medicine"]),
    (["eye pain", "vision", "pink eye"], ["Ophthalmology"]),
    (["tooth", "gum", "dental"], ["Dentistry"]),
]

def suggest_specialties(condition_summary: str) -> list[str]:
    text = (condition_summary or "").lower()
    suggestions = []
    for keywords, specs in CONDITION_TO_SPECIALTIES:
        if any(k in text for k in keywords):
            for s in specs:
                if s not in suggestions:
                    suggestions.append(s)
    # General fallbacks last
    for gen in ["Family Medicine", "Internal Medicine", "General Practice"]:
        if gen not in suggestions:
            suggestions.append(gen)
    return suggestions

def get_conditions_from_gpt(symptoms=None, age=None, sex=None, duration=None) -> str:
    """
    Calls OpenAI with the new SDK. Keeps names out of the prompt for privacy.
    """
    patient_info = ""
    if symptoms: patient_info += f"Symptoms: {', '.join(symptoms)}. "
    if age is not None: patient_info += f"Age: {age}. "
    if sex: patient_info += f"Sex: {sex}. "
    if duration: patient_info += f"Duration: {duration}. "
    if not patient_info:
        patient_info = "No symptoms provided. Please analyze only the uploaded image."

    messages = [
        {"role": "system", "content":
         "You are a helpful and knowledgeable medical assistant. "
         "Based on the provided symptoms and/or image, provide a list of possible medical conditions "
         "with short explanations. Do not make a diagnosis. Always include a brief disclaimer "
         "that a doctor should be consulted."},
        {"role": "user", "content": f"{patient_info} What are some possible causes?"}
    ]

    resp = client.chat.completions.create(
        model="gpt-4o",
        messages=messages,
        max_tokens=600,
        temperature=0.5,
    )
    return resp.choices[0].message.content

# -------------------------
# Inputs
# -------------------------
zip_raw = st.text_input(
    "ZIP code (US)",
    value=st.session_state.get("zip_code", ""),
    max_chars=10,
    placeholder="e.g., 33351"
)
zip_norm = _normalize_zip(zip_raw)
if zip_raw and not zip_norm:
    st.warning("Please enter a valid US ZIP (e.g., 33351 or 33351-1234).")
elif zip_norm:
    st.session_state["zip_code"] = zip_norm

# First & Last Name right after ZIP (kept out of model prompt)
c_fn, c_ln = st.columns(2)
with c_fn:
    first_name = st.text_input("First Name", value=st.session_state.get("first_name", "")).strip()
with c_ln:
    last_name = st.text_input("Last Name", value=st.session_state.get("last_name", "")).strip()
st.session_state["first_name"] = first_name
st.session_state["last_name"]  = last_name

uploaded_image = st.file_uploader("Optional: upload an image (JPG/PNG)", type=["jpg", "jpeg", "png"])
if uploaded_image:
    st.session_state["uploaded_image"] = uploaded_image.getvalue()

symptoms_text = st.text_area(
    "Describe your symptoms (comma-separated for multiple)",
    placeholder="e.g., fever, cough, headache"
)

# Age, Sex, Days of Symptoms (free-text for age/days as requested)
c1, c2, c3 = st.columns(3)
with c1:
    age_input = st.text_input(
        "Age (years)",
        value=(str(st.session_state.get("age")) if st.session_state.get("age") is not None else ""),
        placeholder="e.g., 22"
    )
with c2:
    sex_input = st.selectbox("Sex", ["", "Male", "Female"])
with c3:
    dur_days_input = st.text_input(
        "Number of days of symptoms",
        value=st.session_state.get("duration_days", ""),
        placeholder="e.g., 5"
    )

# Validate numeric fields (gentle checks)
age_val = None
if age_input.strip():
    if age_input.strip().isdigit():
        age_val = int(age_input.strip())
        if age_val < 0 or age_val > 120:
            st.warning("Please enter a realistic age (0–120).")
    else:
        st.warning("Age must be a whole number (e.g., 22).")

dur_val = None
if dur_days_input.strip():
    if dur_days_input.strip().isdigit():
        dur_val = int(dur_days_input.strip())
        if dur_val < 0 or dur_val > 3650:
            st.warning("Please enter a realistic number of days (e.g., 5).")
    else:
        st.warning("Days of symptoms must be a whole number (e.g., 5).")

# For model prompt (keeps downstream logic simple)
duration_input = f"{dur_val} days" if dur_val is not None else ""

# -------------------------
# Analyze
# -------------------------
diagnosis_completed = False
if st.button("Analyze"):
    # Persist inputs first
    st.session_state["symptoms_input"] = symptoms_text or ""
    st.session_state["age"] = age_val
    st.session_state["sex"] = sex_input or None
    st.session_state["duration_days"] = dur_days_input
    st.session_state["duration"] = duration_input

    # Require at least one detail to proceed
    if not (symptoms_text or (age_val is not None) or sex_input or (dur_val is not None) or uploaded_image):
        st.error("Please enter at least one detail: symptoms, age, sex, days of symptoms, or upload an image.")
        st.stop()

    symptoms_list = [s.strip() for s in symptoms_text.split(",") if s.strip()] if symptoms_text else None

    # Call model (names are intentionally not sent)
    ai_text = get_conditions_from_gpt(
        symptoms=symptoms_list,
        age=age_val,
        sex=(sex_input if sex_input else None),
        duration=duration_input
    )
    st.session_state["condition_summary"] = ai_text

    st.markdown("### Possible Conditions (from AI)")
    st.write(ai_text)

    # Suggested specialties
    suggested = suggest_specialties(ai_text)
    st.session_state["suggested_specialties"] = suggested
    st.session_state["primary_specialty"] = suggested[0] if suggested else ""

    st.markdown("### Suggested Specialist(s)")
    st.write(", ".join(suggested[:2]) + ("…" if len(suggested) > 2 else ""))

    diagnosis_completed = True

# -------------------------
# Navigation
# -------------------------
if diagnosis_completed:
    st.info("Ready for the next step? Choose below:")
    st.page_link("pages/2_find_a_doctor.py", label="Find a Doctor", icon="👨‍⚕️")
    st.page_link("pages/3_otc_medication.py", label="OTC Medication Suggestions", icon="💊")
    st.page_link("pages/5_pharmacies_nearby.py", label="Find Nearby Pharmacies", icon="🏪")

st.info("Disclaimer: This tool does not provide medical diagnoses. Always consult a qualified clinician.")
