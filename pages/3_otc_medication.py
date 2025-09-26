#import streamlit as st
import streamlit as st

#st.caption(f"Pages present: {os.listdir('pages')}")

st.set_page_config(page_title="AI Doctor | OTC Medication", page_icon="💊", layout="wide")

col1, col2 = st.columns([1, 1])  # two equal-width columns
with col1:
    st.image("assets/ai_doctor_hero5.jpg", use_container_width=True)
with col2:
    st.image("assets/h4u_logo.png", use_container_width=True)
#st.image("assets/ai_doctor_hero5.jpg", width=600)

st.title("💊 OTC Medication Suggestions & Pharma Offers")

condition_summary = st.session_state.get("condition_summary", "")

if not condition_summary:
    st.warning("⚠️ No suggestions found. Please run the symptom checker first.")
    st.stop()
else:
    st.markdown("### Your Possible Suggestions:")
    st.write(condition_summary)

    st.markdown("### Suggested OTC Medications (for relief):")
    st.markdown("- Acetaminophen (Tylenol)\n- Ibuprofen (Advil)\n- Cough drops\n- Saline nasal spray")

    st.markdown("---")
    st.markdown("## 🏷️ Pharma Offers")
    st.image("assets/ai_doctor_hero4.jpg", width=250, caption="20% Off Cough & Cold Relief")
    st.image("assets/ai_doctor_hero5.jpg", width=250, caption="Acetaminophen Value Pack")

    st.info("⚠️ These are sample ads and not endorsements. Consult your pharmacist for professional guidance.")
    #st.page_link("pages/1_symptoms.py", label="Return to Symptom Checker")
    st.page_link("pages/1_symptoms.py", label="Return to Symptom Checker", icon="🩺")

