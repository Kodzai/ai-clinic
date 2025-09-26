# pages/6_labs_nearby.py
import math
import re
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

st.title("🧪 Medical Labs Near You (NPI Registry)")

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

st.caption(f"Searching **medical labs near ZIP {zip5_user}** for {first_name or 'you'} (no API key required).")

# =========================
# Geo helpers
# =========================
@st.cache_resource
def geocoder():
    return pgeocode.Nominatim("us")

@st.cache_data(ttl=900, show_spinner=False)
def geocode_zip(z5: str):
    rec = geocoder().query_postal_code(z5)
    try:
        lat, lon = float(rec.latitude), float(rec.longitude)
        state = (rec.state_code or "").strip()
        if math.isnan(lat) or math.isnan(lon) or not state:
            return None
        return lat, lon, state
    except Exception:
        return None

def miles(lat1, lon1, lat2, lon2):
    r = 3958.8
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlmb/2)**2
    return 2 * r * math.asin(math.sqrt(a))

# We’ll geocode ZIP5s returned by NPI to compute distances
@st.cache_data(ttl=900, show_spinner=False)
def geocode_zip_fast(z5: str):
    rec = geocoder().query_postal_code(z5)
    try:
        lat, lon = float(rec.latitude), float(rec.longitude)
        if math.isnan(lat) or math.isnan(lon):
            return None
        return (lat, lon)
    except Exception:
        return None

# =========================
# NPI Registry search
# =========================
NPI_API = "https://npiregistry.cms.hhs.gov/api/"
NPI_VERSION = "2.1"

# Common lab taxonomy descriptions
LAB_TAXONOMIES = [
    "Clinical Medical Laboratory",
    "Medical Laboratory",
    "Physiological Laboratory",  # rare, but include
]

@st.cache_data(ttl=600, show_spinner=False)
def npi_search_state(taxonomy_desc: str, state: str, limit: int = 1200):
    """
    Search NPI Registry by state + taxonomy_description for organizations (NPI-2).
    """
    params = {
        "version": NPI_VERSION,
        "taxonomy_description": taxonomy_desc,
        "state": state,
        "enumeration_type": "NPI-2",
        "country_code": "US",
        "limit": min(max(limit, 1), 1200),
    }
    r = requests.get(NPI_API, params=params, timeout=25)
    r.raise_for_status()
    return r.json()

def find_labs_by_state_then_radius(user_zip: str, radius_mi: int, state: str, brand_filter: list[str] | None = None):
    """Fetch by state for selected lab taxonomies, then compute distance to user's ZIP and filter by radius."""
    geo_user = geocode_zip_fast(user_zip)
    if not geo_user:
        return [], {"reason": "Could not geolocate user ZIP."}
    u_lat, u_lon = geo_user

    rows = []
    tried = []
    for desc in LAB_TAXONOMIES:
        tried.append(("NPI-2", state, desc))
        try:
            data = npi_search_state(desc, state, limit=1200)
        except Exception:
            continue
        results = data.get("results") or []
        for rec in results:
            basic = rec.get("basic", {}) or {}
            # org name may be in basic.organization_name or basic.legal_name; fall back to first/last if present (rare)
            org_name = basic.get("organization_name") or basic.get("legal_name") \
                       or f"{basic.get('first_name','')} {basic.get('last_name','')}".strip() or "(Lab)"

            # Choose location address
            addr_list = rec.get("addresses", []) or []
            loc = next((a for a in addr_list if (a.get("address_purpose","") or "").lower() == "location"), None) \
                  or (addr_list[0] if addr_list else {})

            zip5 = (loc.get("postal_code","") or "")[:5]
            latlon = geocode_zip_fast(zip5) if zip5 else None
            dist = miles(u_lat, u_lon, latlon[0], latlon[1]) if latlon else None

            phone = (loc.get("telephone_number") or
                     next((a.get("telephone_number") for a in addr_list if a.get("telephone_number")), None))

            primary_tax = next((t for t in (rec.get("taxonomies") or []) if t.get("primary")), None)
            if not primary_tax and rec.get("taxonomies"):
                primary_tax = rec["taxonomies"][0]
            taxonomy_text = (primary_tax or {}).get("desc") or (primary_tax or {}).get("code") or desc

            rows.append({
                "name": org_name,
                "npi": rec.get("number"),
                "taxonomy": taxonomy_text,
                "phone": phone or "",
                "address": f"{loc.get('address_1','')} {loc.get('address_2','')}, "
                           f"{loc.get('city','')}, {loc.get('state','')} {zip5}".strip(),
                "zip": zip5,
                "distance_mi": round(dist, 1) if dist is not None else None,
                "_state": state,
                "_taxonomy": desc,
            })

    # brand filter (optional)
    if brand_filter:
        lowers = [b.lower() for b in brand_filter]
        def brand_match(name: str) -> bool:
            n = (name or "").lower()
            return any(b in n for b in lowers)
        rows = [r for r in rows if brand_match(r["name"])]

    # keep only those with computed distance within radius
    in_radius = [r for r in rows if r["distance_mi"] is not None and r["distance_mi"] <= radius_mi]

    # dedupe by (name, zip)
    seen = set()
    deduped = []
    for r in in_radius:
        key = (r["name"].strip().lower(), (r["zip"] or "").strip())
        if key in seen:
            continue
        seen.add(key)
        deduped.append(r)

    deduped.sort(key=lambda x: (x["distance_mi"], x["name"]))
    meta = {"tried": tried, "state": state, "total_raw": len(rows)}
    return deduped, meta

# =========================
# Controls
# =========================
col1, col2, col3 = st.columns([1, 1, 1])
with col1:
    radius_miles = st.slider("Search radius (miles)", 5, 100, 20, 5)
with col2:
    # Optional brand narrowing
    brand_filter = st.multiselect(
        "Filter by brand (optional)",
        ["Quest", "Labcorp", "BioReference", "Sonora Quest", "Aegis", "Any Lab Test Now", "ARCpoint"],
        help="Show only labs whose organization name contains one of these."
    )
with col3:
    how_many = st.selectbox("How many to show (nearest)", [5, 10, 15, 20, 30, 50], index=1)

go = st.button("🔎 Search Labs")
if not go:
    st.stop()

# =========================
# Run search
# =========================
geo = geocode_zip(zip5_user)
if not geo:
    st.error("Could not geolocate your ZIP. Please double-check it.")
    st.stop()

user_lat, user_lon, state = geo

with st.spinner(f"Searching clinical laboratories in **{state}** and filtering within {radius_miles} miles…"):
    try:
        items, meta = find_labs_by_state_then_radius(zip5_user, radius_miles, state, brand_filter=brand_filter)
    except Exception as e:
        st.error(f"Could not fetch results from NPI Registry: {e}")
        st.stop()

if not items:
    st.info("No labs found within your radius. Try a larger radius or remove the brand filter.")
    st.stop()

st.caption(f"Found {len(items)} labs within ~{radius_miles} miles of ZIP {zip5_user} (state: {state}).")

# =========================
# Render results (cards)
# =========================
for i, p in enumerate(items[:how_many], start=1):
    with st.container(border=True):
        st.markdown(f"### {i}. {p['name']}")
        bits = []
        if p.get("distance_mi") is not None: bits.append(f"~{p['distance_mi']} mi")
        if p.get("taxonomy"): bits.append(p["taxonomy"])
        st.caption(" • ".join(bits) if bits else "Clinical laboratory")

        st.write(p["address"] or "(No address)")
        # Build a maps link from address (best-effort)
        maps_q = urllib.parse.quote_plus(f"{p['name']} {p['address']}")
        maps_url = f"https://www.google.com/maps/search/?api=1&query={maps_q}"

        colA, colB = st.columns(2)
        with colA:
            # link_button without key to avoid TypeError on some versions
            try:
                st.link_button("🗺️ Open in Google Maps", maps_url, use_container_width=True)
            except TypeError:
                st.markdown(f'[🗺️ Open in Google Maps]({maps_url})', unsafe_allow_html=True)
        with colB:
            phone_disp = p.get("phone") or ""
            if phone_disp:
                tel = "tel:" + re.sub(r"[^\d+]", "", phone_disp)
                try:
                    st.link_button(f"📞 Call {phone_disp}", tel, use_container_width=True)
                except TypeError:
                    st.markdown(f'[📞 Call {phone_disp}]({tel})', unsafe_allow_html=True)
            else:
                st.button("📞 Call (phone unavailable)", disabled=True, use_container_width=True, key=f"no_call_{i}")

st.markdown("---")
st.page_link("pages/1_symptoms.py", label="Back to Symptom Checker", icon="🩺")
st.page_link("pages/5_pharmacies_nearby.py", label="Find Pharmacies", icon="🏪")
st.page_link("pages/2_find_a_doctor.py", label="Find a Doctor", icon="👨‍⚕️")

