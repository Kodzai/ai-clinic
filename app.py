import streamlit as st
import os
from PIL import Image

st.set_page_config(page_title="AI Doctor", page_icon="🤖", layout="wide")

#image = Image.open("C:/Users/USER/Desktop/Ai-Health/ai-doctor/assets/ai_doctor_hero7.jpg")
image = Image.open("assets/ai_doctor_hero7.jpg")
resized_image = image.resize((2000, 400))  # Width x Height in pixels
st.image(resized_image)


st.markdown(
    """
    <div style='text-align:center; font-size: 40px; font-weight: 700; margin-bottom: 10px; line-height: 1;'>Welcome to AI Doctor</div>
    <div style='text-align:center; color: #3b82f6; font-size: 30px; font-weight: 600; margin-bottom: 10px; line-height: 1;'>Your Smart AI Health Assistant</div>
    <div style='text-align:center; font-size: 20px;  line-height: 1.3;'>Analyze your symptoms, get instant health guidance, and find trusted doctors—all powered by advanced AI.</div>
    """,
    unsafe_allow_html=True
)

# --- CTA BUTTON & Navigation Links ---
st.markdown("<div style='text-align: center;'>", unsafe_allow_html=True)
cta = st.button("🩺 Start Symptoms", key="start_symptoms")
st.markdown("</div>", unsafe_allow_html=True)

if cta:
    st.switch_page("pages/1_symptoms.py")
#st.markdown("### Why Choose AI Doctor?")

col1, col2, col3, col4 = st.columns(4)
with col1:
    st.image("assets/ai_doctor_hero.jpg", width=150)
    st.markdown("##### 🤖 Instant AI Symptoms Checker")
    st.write("Enter your symptoms and let our AI suggest possible causes fast.")
    st.page_link("pages/1_symptoms.py", label="Try Now", icon="🩺")

with col2:
    st.image("assets/ai_doctor_hero4.jpg", width=150)
    st.markdown("##### 👨‍⚕️ Doctor Finder")
    st.write("Get matched with recommended doctors in your area for your condition.")
    st.page_link("pages/2_find_a_doctor.py", label="Find Doctor", icon="👨‍⚕️")

with col3:
    st.image("assets/ai_doctor_hero5.jpg", width=150)
    st.markdown("##### 💊 OTC Medication Tips")
    st.write("Discover over-the-counter options for symptom relief, plus pharmacy deals.")
    st.page_link("pages/3_otc_medication.py", label="See Meds", icon="💊")

with col4:
    st.image("assets/ai_doctor_hero5.jpg", width=150)
    st.markdown("##### 🏪 Nearby Pharmacies")
    st.write("Search for local pharmacies using your ZIP code.")
    st.page_link("pages/5_pharmacies_nearby.py", label="Find Pharmacies", icon="🏪")


st.markdown(
    """
    <hr style='margin: 10px 0;' />
    <div style='text-align: center; font-size: 0.8rem; color: gray; margin: 0;'>
        © 2025 AI Doctor | This app is not a substitute for professional medical advice.
    </div>
    """,
    unsafe_allow_html=True
)
