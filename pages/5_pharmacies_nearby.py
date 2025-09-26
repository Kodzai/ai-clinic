# pages/5_pharmacies_nearby.py
import math
import re
import time
import requests
import streamlit as st
import pgeocode
import urllib.parse

st.set_page_config(page_title="AI Doctor | Labs Nearby", page_icon="🧪", layout="wide")

col1, col2 = st.columns([1, 1])  # two equal-width columns
with col1:
    st.image("assets/ai_doctor_hero4.jpg", use_container_width=True)
with col2:
    st.image("assets/h4u_logo.png", use_container_width=True)

#st.title("🧪 Medical Labs Near You (NPI Registry — No API Key)")
st.title("🏪 Pharmacies Near You (OpenStreetMap)")




# --------- Helpers: safe link button (works across Streamlit versions) ----------
def link_btn(label: str, url: str, *, fill_width: bool = True):
    """
    Try Streamlit's link_button if available; otherwise render an HTML link styled like a button.
    No 'key' param is used (link_button doesn't support it).
    """
    try:
        # Newer Streamlit versions
        return st.link_button(label, url, use_container_width=fill_width)
    except TypeError:
        # Older versions or signature mismatch: fallback to HTML
        style = (
            "display:inline-block;padding:0.6rem 1rem;border-radius:0.5rem;"
            "text-decoration:none;background:#f0f2f6;color:#111;font-weight:600;"
            "border:1px solid #d0d3da;width:100%;text-align:center;"
        ) if fill_width else (
            "display:inline-block;padding:0.6rem 1rem;border-radius:0.5rem;"
            "text-decoration:none;background:#f0f2f6;color:#111;font-weight:600;"
            "border:1px solid #d0d3da;"
        )
        st.markdown(f'<a href="{url}" target="_blank" rel="noopener noreferrer" style="{style}">{label}</a>', unsafe_allow_html=True)
        return None
    except AttributeError:
        # Very old Streamlit: no link_button attribute at all
        style = (
            "display:inline-block;padding:0.6rem 1rem;border-radius:0.5rem;"
            "text-decoration:none;background:#f0f2f6;color:#111;font-weight:600;"
            "border:1px solid #d0d3da;width:100%;text-align:center;"
        ) if fill_width else (
            "display:inline-block;padding:0.6rem 1rem;border-radius:0.5rem;"
            "text-decoration:none;background:#f0f2f6;color:#111;font-weight:600;"
            "border:1px solid #d0d3da;"
        )
        st.markdown(f'<a href="{url}" target="_blank" rel="noopener noreferrer" style="{style}">{label}</a>', unsafe_allow_html=True)
        return None

# =========================
# Get ZIP from Symptom Checker (read-only)
# =========================
zip_code = st.session_state.get("zip_code", "")
first_name = st.session_state.get("first_name", "")

def _zip5(z: str | None) -> str | None:
    if not z:
        return None
    m = re.match(r"^\s*(\d{5})(?:-\d{4})?\s*$", z)
    return m.group(1) if m else None

zip5_user = _zip5(zip_code)
if not zip5_user:
    st.warning("⚠️ Please enter your ZIP on the Symptom Checker first.")
    st.page_link("pages/1_symptoms.py", label="Go to Symptom Checker", icon="🩺")
    st.stop()

st.caption(f"Searching **pharmacies near ZIP {zip5_user}** for {first_name or 'you'} (no API key required).")

# =========================
# Geo helpers (no Google needed)
# =========================
@st.cache_resource
def geocoder():
    return pgeocode.Nominatim("us")

@st.cache_data(ttl=900, show_spinner=False)
def geocode_zip(z5: str):
    rec = geocoder().query_postal_code(z5)
    try:
        lat, lon = float(rec.latitude), float(rec.longitude)
        if math.isnan(lat) or math.isnan(lon):
            return None
        return lat, lon
    except Exception:
        return None

def haversine_miles(lat1, lon1, lat2, lon2):
    r = 3958.8
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlmb/2)**2
    return 2 * r * math.asin(math.sqrt(a))

# =========================
# Overpass (OpenStreetMap) search
# =========================
OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",         # main
    "https://overpass.kumi.systems/api/interpreter",   # community mirror
]

def overpass_query(lat: float, lon: float, radius_m: int):
    """
    Query pharmacies (nodes, ways, relations) around lat/lon within radius_m (meters).
    Returns JSON or raises on HTTP error.
    """
    query = f"""
    [out:json][timeout:25];
    (
      node["amenity"="pharmacy"](around:{radius_m},{lat},{lon});
      way["amenity"="pharmacy"](around:{radius_m},{lat},{lon});
      relation["amenity"="pharmacy"](around:{radius_m},{lat},{lon});
    );
    out body center;
    """
    last_err = None
    for url in OVERPASS_URLS:
        try:
            r = requests.post(url, data={"data": query}, timeout=40)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            last_err = e
            time.sleep(0.8)
    raise RuntimeError(f"Overpass request failed: {last_err}")

def build_address(tags: dict) -> str:
    parts = []
    hn = (tags.get("addr:housenumber") or "").strip()
    stname = (tags.get("addr:street") or "").strip()
    if hn or stname:
        parts.append(" ".join([hn, stname]).strip())
    city = (tags.get("addr:city") or "").strip()
    state = (tags.get("addr:state") or "").strip()
    postcode = (tags.get("addr:postcode") or "").strip()
    town = (tags.get("addr:town") or "").strip()
    village = (tags.get("addr:village") or "").strip()
    place = city or town or village
    tail = ", ".join([p for p in [place, state] if p])
    if postcode:
        tail = f"{tail} {postcode}".strip()
    if tail:
        parts.append(tail)
    return ", ".join([p for p in parts if p]) or "(No address available)"

def normalize_osm_element(el: dict, user_lat: float, user_lon: float):
    tags = el.get("tags", {}) or {}
    if el.get("type") == "node":
        plat = el.get("lat")
        plon = el.get("lon")
    else:
        center = el.get("center") or {}
        plat = center.get("lat")
        plon = center.get("lon")

    dist = None
    if plat is not None and plon is not None:
        dist = round(haversine_miles(float(plat), float(plon), user_lat, user_lon), 1)

    name = tags.get("name") or "(Pharmacy)"
    brand = tags.get("brand")
    operator = tags.get("operator")
    phone = tags.get("phone") or tags.get("contact:phone") or ""
    opening_hours = tags.get("opening_hours") or ""
    address = build_address(tags)

    if plat is not None and plon is not None:
        maps_url = f"https://www.google.com/maps/search/?api=1&query={plat}%2C{plon}"
    else:
        q = urllib.parse.quote_plus(f"{name} {address}")
        maps_url = f"https://www.google.com/maps/search/?api=1&query={q}"

    info_line = []
    if brand: info_line.append(brand)
    if operator and operator != brand: info_line.append(operator)
    if opening_hours: info_line.append(f"Hours: {opening_hours}")

    return {
        "name": name,
        "info": " • ".join(info_line),
        "address": address,
        "phone_display": phone,
        "phone_tel": ("tel:" + re.sub(r"[^\d+]", "", phone)) if phone else "",
        "distance_mi": dist,
        "maps_url": maps_url,
    }

# =========================
# Controls
# =========================
c1, c2 = st.columns([1, 1])
with c1:
    radius_miles = st.slider("Search radius (miles)", 1, 25, 10, 1,
                             help="How far around your ZIP center to look.")
with c2:
    how_many = st.selectbox("Show how many (nearest)", [5, 10, 15, 20, 30, 50], index=1)

go = st.button("🔎 Search Pharmacies")
if not go:
    st.stop()

# =========================
# Run search
# =========================
geo = geocode_zip(zip5_user)
if not geo:
    st.error("Could not geolocate your ZIP. Please double-check it.")
    st.stop()

user_lat, user_lon = geo

with st.spinner("Querying OpenStreetMap (Overpass)…"):
    try:
        data = overpass_query(user_lat, user_lon, radius_m=int(radius_miles * 1609.344))
        elements = data.get("elements", [])
    except Exception as e:
        st.error(f"Could not fetch results from Overpass: {e}")
        q = urllib.parse.quote_plus(f"pharmacy near {zip5_user}")
        link_btn("🗺️ Open Google Maps search", f"https://www.google.com/maps/search/?api=1&query={q}")
        st.stop()

if not elements:
    st.info("No pharmacies found in OpenStreetMap near your ZIP. Try increasing the radius.")
    st.stop()

items = [normalize_osm_element(el, user_lat, user_lon) for el in elements]
items = [x for x in items if x.get("distance_mi") is not None]
items.sort(key=lambda x: (x["distance_mi"], x["name"]))
items = items[:how_many]

st.caption(f"Showing {len(items)} nearest result(s) within ~{radius_miles} miles of ZIP {zip5_user}.")

# =========================
# Render results (cards) — link buttons with fallback; unique key only for st.button
# =========================
for i, p in enumerate(items, start=1):
    with st.container(border=True):
        st.markdown(f"### {i}. {p['name']}")
        bits = []
        if p["distance_mi"] is not None:
            bits.append(f"~{p['distance_mi']} mi")
        if p["info"]:
            bits.append(p["info"])
        st.caption(" • ".join(bits) if bits else "Pharmacy")

        st.write(p["address"])
        colA, colB = st.columns(2)
        with colA:
            link_btn("🗺️ Open in Google Maps", p["maps_url"], fill_width=True)
        with colB:
            if p["phone_tel"]:
                link_btn(f"📞 Call {p['phone_display']}", p["phone_tel"], fill_width=True)
            else:
                st.button("📞 Call (phone unavailable)", disabled=True, use_container_width=True, key=f"no_call_{i}")

st.markdown("---")
st.page_link("pages/1_symptoms.py", label="Back to Symptom Checker", icon="🩺")
st.page_link("pages/2_find_a_doctor.py", label="Find a Doctor", icon="👨‍⚕️")
st.page_link("pages/3_otc_medication.py", label="OTC Medications", icon="💊")
