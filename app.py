
import json
from pathlib import Path

import pandas as pd
import pydeck as pdk
import streamlit as st


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Data Centre Water Intelligence",
    page_icon="💧",
    layout="wide"
)

DATA_DIR = Path(__file__).parent / "data"


# --------------------------------------------------
# LOAD DATA
# --------------------------------------------------

@st.cache_data
def load_data():

    facilities = pd.read_csv(
        DATA_DIR / "facility_screening.csv"
    )

    groundwater = pd.read_csv(
        DATA_DIR / "groundwater_districts.csv"
    )

    with open(
        DATA_DIR / "tamil_nadu_districts.geojson",
        encoding="utf-8"
    ) as f:
        districts_geojson = json.load(f)

    return facilities, groundwater, districts_geojson


try:
    facilities, groundwater, districts_geojson = load_data()
except Exception as e:
    st.error(f"Could not load application data: {e}")
    st.stop()


# --------------------------------------------------
# DATA PREPARATION
# --------------------------------------------------

facilities.columns = facilities.columns.str.strip()
groundwater.columns = groundwater.columns.str.strip()

for col in ["latitude", "longitude", "it_load_mw",
            "extraction_stage_pct"]:
    if col in facilities.columns:
        facilities[col] = pd.to_numeric(
            facilities[col], errors="coerce"
        )

if "extraction_stage_pct" in groundwater.columns:
    groundwater["extraction_stage_pct"] = pd.to_numeric(
        groundwater["extraction_stage_pct"],
        errors="coerce"
    )

# Map facility coordinates
if "latitude" not in facilities.columns and "lat" in facilities.columns:
    facilities["latitude"] = facilities["lat"]

if "longitude" not in facilities.columns and "lng" in facilities.columns:
    facilities["longitude"] = facilities["lng"]

# Add a safe fallback for missing text columns
for col in [
    "name", "operator", "district", "status",
    "investigation_priority", "groundwater_signal",
    "district_match_confidence", "coordinate_note",
    "next_action", "decision_reason"
]:
    if col not in facilities.columns:
        facilities[col] = "Not available"


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def pressure_label(value):

    if pd.isna(value):
        return "Unavailable"
    if value > 100:
        return "Above 100% — very high extraction"
    if value >= 90:
        return "90–100% — high extraction"
    if value >= 70:
        return "70–90% — elevated extraction"
    return "Below 70% — lower extraction ratio"


def priority_color(priority):

    priority = str(priority).upper()

    if priority.startswith("P1"):
        return [210, 55, 55]
    if priority.startswith("P2"):
        return [235, 145, 45]
    if priority.startswith("P3"):
        return [230, 195, 65]
    if priority.startswith("P4"):
        return [55, 155, 100]

    return [130, 130, 130]


# --------------------------------------------------
# SIDEBAR
# --------------------------------------------------

st.sidebar.title("💧 Water Intelligence")

page = st.sidebar.radio(
    "Application",
    [
        "Overview",
        "Water Risk Map",
        "Facility Screening",
        "Compare Locations",
        "Methodology"
    ]
)

st.sidebar.caption(
    "Tamil Nadu prototype | CGWB 2025 groundwater data"
)


# --------------------------------------------------
# OVERVIEW
# --------------------------------------------------

if page == "Overview":

    st.title("Data Centre Water Sustainability Intelligence")

    st.write(
        "An evidence-based decision-support application "
        "for screening groundwater pressure around data-centre "
        "locations and comparing potential sites."
    )

    total_facilities = len(facilities)

    operational = (
        facilities["status"].astype(str)
        .str.lower().eq("operational").sum()
    )

    under_construction = (
        facilities["status"].astype(str)
        .str.lower().eq("under_construction").sum()
    )

    districts_covered = groundwater["district"].nunique()

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Tracked facilities", total_facilities)
    c2.metric("Operational", int(operational))
    c3.metric("Under construction", int(under_construction))
    c4.metric("Districts in CGWB data", int(districts_covered))

    st.divider()

    st.subheader("What does this application assess?")

    st.markdown(
        """
        - **Groundwater pressure:** Official CGWB district extraction-stage data.
        - **Facility locations:** Community-maintained India data-centre tracker.
        - **Location confidence:** Whether the available facility location
          supports a reliable district match.
        - **Investigation priority:** Transparent rules identifying locations
          that need further investigation.
        - **Site comparison:** Compare available groundwater evidence
          between two districts.
        """
    )

    st.warning(
        "A high groundwater extraction stage does not prove that a "
        "data centre caused local water scarcity. Facility-level water "
        "withdrawal and consumption data are not currently available."
    )


# --------------------------------------------------
# WATER RISK MAP
# --------------------------------------------------

elif page == "Water Risk Map":

    st.title("Tamil Nadu Water Pressure Map")

    st.write(
        "District groundwater extraction-stage indicators "
        "and tracked data-centre locations."
    )

    valid_facilities = facilities.dropna(
        subset=["latitude", "longitude"]
    ).copy()

    valid_facilities["latitude"] = pd.to_numeric(
        valid_facilities["latitude"], errors="coerce"
    )
    valid_facilities["longitude"] = pd.to_numeric(
        valid_facilities["longitude"], errors="coerce"
    )

    valid_facilities = valid_facilities.dropna(
        subset=["latitude", "longitude"]
    )

    district_layer = pdk.Layer(
        "GeoJsonLayer",
        data=districts_geojson,
        stroked=True,
        filled=True,
        get_line_color=[75, 75, 75],
        get_line_width=1,
        line_width_min_pixels=1,
        get_fill_color="""
        properties.extraction_stage_pct > 100
        ? [210, 55, 55, 125]
        : properties.extraction_stage_pct >= 90
        ? [235, 145, 45, 125]
        : properties.extraction_stage_pct >= 70
        ? [230, 195, 65, 125]
        : properties.extraction_stage_pct == null
        ? [150, 150, 150, 100]
        : [55, 155, 100, 125]
        """,
        pickable=True,
        auto_highlight=True
    )

    facility_layer = pdk.Layer(
        "ScatterplotLayer",
        data=valid_facilities,
        get_position="[longitude, latitude]",
        get_radius=3500,
        radius_min_pixels=4,
        radius_max_pixels=12,
        get_fill_color="[220, 40, 40, 220]",
        get_line_color=[255, 255, 255],
        line_width_min_pixels=1,
        pickable=True,
        auto_highlight=True
    )

    view = pdk.ViewState(
        latitude=11.0,
        longitude=78.5,
        zoom=6.2,
        pitch=0
    )

    tooltip = {
        "html": """
        <b>{name}</b><br/>
        District: {district}<br/>
        Operator: {operator}<br/>
        Status: {status}<br/>
        Priority: {investigation_priority}
        """,
        "style": {
            "backgroundColor": "white",
            "color": "black"
        }
    }

    deck = pdk.Deck(
        layers=[district_layer, facility_layer],
        initial_view_state=view,
        tooltip=tooltip,
        map_style=None
    )

    st.pydeck_chart(deck, use_container_width=True)

    st.caption(
        "District colours represent extraction-stage screening bands. "
        "Grey indicates unavailable data. Red points represent tracked "
        "data-centre records. Some coordinates may be approximate."
    )

    st.markdown(
        """
        **Map legend**

        - 🔴 Above 100% — extraction exceeds annual extractable resource
        - 🟠 90–100% — high extraction
        - 🟡 70–90% — elevated extraction
        - 🟢 Below 70% — lower extraction ratio, not proof of abundance
        - ⚪ Grey — unavailable
        """
    )


# --------------------------------------------------
# FACILITY SCREENING
# --------------------------------------------------

elif page == "Facility Screening":

    st.title("Data Centre Facility Screening")

    search = st.text_input(
        "Search facility or operator",
        placeholder="Enter a facility or company name"
    )

    filtered = facilities.copy()

    if search:
        mask = (
            filtered["name"].astype(str).str.contains(
                search, case=False, na=False
            )
            |
            filtered["operator"].astype(str).str.contains(
                search, case=False, na=False
            )
        )
        filtered = filtered[mask]

    st.dataframe(
        filtered,
        use_container_width=True,
        hide_index=True
    )

    if len(filtered) > 0:

        selected = st.selectbox(
            "Inspect a facility",
            filtered["name"].astype(str).tolist()
        )

        record = filtered[
            filtered["name"].astype(str) == selected
        ].iloc[0]

        st.divider()
        st.subheader(selected)

        a, b, c = st.columns(3)

        a.metric("District", str(record["district"]))
        b.metric(
            "Groundwater extraction stage",
            (
                f"{record['extraction_stage_pct']:.2f}%"
                if pd.notna(record.get("extraction_stage_pct"))
                else "Unavailable"
            )
        )
        c.metric(
            "Investigation priority",
            str(record["investigation_priority"])
        )

        st.write(
            "**Groundwater signal:**",
            record["groundwater_signal"]
        )

        st.write(
            "**District match confidence:**",
            record["district_match_confidence"]
        )

        st.write(
            "**Coordinate quality:**",
            record["coordinate_note"]
        )

        st.write(
            "**Reason:**",
            record["decision_reason"]
        )

        st.info(
            "Recommended next action: "
            + str(record["next_action"])
        )


# --------------------------------------------------
# COMPARE LOCATIONS
# --------------------------------------------------

elif page == "Compare Locations":

    st.title("Compare Potential Data Centre Locations")

    st.write(
        "Compare two Tamil Nadu districts using available "
        "official groundwater extraction-stage indicators."
    )

    available_districts = sorted(
        groundwater["district"].dropna().unique().tolist()
    )

    if len(available_districts) >= 2:

        left, right = st.columns(2)

        district_a = left.selectbox(
            "Location A",
            available_districts,
            index=0
        )

        district_b = right.selectbox(
            "Location B",
            available_districts,
            index=1
        )

        if district_a == district_b:
            st.warning("Select two different districts.")

        else:

            row_a = groundwater[
                groundwater["district"] == district_a
            ].iloc[0]

            row_b = groundwater[
                groundwater["district"] == district_b
            ].iloc[0]

            comparison = pd.DataFrame([
                {
                    "Indicator": "Extraction stage (%)",
                    district_a: row_a["extraction_stage_pct"],
                    district_b: row_b["extraction_stage_pct"]
                },
                {
                    "Indicator": "Annual recharge (Ham)",
                    district_a: row_a["total_annual_recharge"],
                    district_b: row_b["total_annual_recharge"]
                },
                {
                    "Indicator": "Annual extraction (Ham)",
                    district_a: row_a["total_extraction"],
                    district_b: row_b["total_extraction"]
                },
                {
                    "Indicator": "Net future availability (Ham)",
                    district_a: row_a["net_future_availability"],
                    district_b: row_b["net_future_availability"]
                }
            ])

            st.dataframe(
                comparison,
                use_container_width=True,
                hide_index=True
            )

            stage_a = row_a["extraction_stage_pct"]
            stage_b = row_b["extraction_stage_pct"]

            if pd.notna(stage_a) and pd.notna(stage_b):

                if stage_a < stage_b:
                    st.success(
                        f"{district_a} has a lower district "
                        "groundwater extraction ratio in this dataset."
                    )
                elif stage_b < stage_a:
                    st.success(
                        f"{district_b} has a lower district "
                        "groundwater extraction ratio in this dataset."
                    )
                else:
                    st.info(
                        "Both districts have the same extraction ratio."
                    )

                st.warning(
                    "This is not a final site recommendation. "
                    "A lower district extraction ratio alone does not "
                    "establish water availability or suitability for a "
                    "new data centre. Local sources, water quality, "
                    "seasonality, competing demand and facility demand "
                    "must also be assessed."
                )


# --------------------------------------------------
# METHODOLOGY
# --------------------------------------------------

elif page == "Methodology":

    st.title("Methodology and Data Sources")

    st.subheader("Data sources")

    st.markdown(
        """
        **Groundwater**
        - Central Ground Water Board (CGWB), National Compilation
          on Dynamic Ground Water Resources of India, 2025.
        - Tamil Nadu district-wise groundwater assessment.

        **Data-centre locations**
        - India Data Centre Watch community-maintained tracker.
        - Not an official government facility register.

        **Geographical boundaries**
        - Tamil Nadu district GeoJSON boundary dataset.
        """
    )

    st.subheader("Groundwater extraction-stage bands")

    st.markdown(
        """
        | Extraction stage | Screening interpretation |
        |---|---|
        | Above 100% | Very high extraction signal |
        | 90–100% | High extraction signal |
        | 70–90% | Elevated extraction signal |
        | Below 70% | Lower extraction ratio |
        | Missing | Unavailable |
        """
    )

    st.subheader("Important limitations")

    st.markdown(
        """
        1. District-level groundwater values are not plot-level measurements.
        2. Some facility coordinates may represent approximate locations.
        3. Repeated coordinates require site verification.
        4. Missing IT load values are not estimated.
        5. IT load is not equivalent to water consumption.
        6. Actual facility water withdrawal, consumption and WUE
           are not currently available.
        7. Screening priorities are rule-based, not ML predictions.
        8. A lower extraction ratio does not prove water abundance.
        """
    )

    st.markdown(
        """
        **Official CGWB reference:**
        https://cgwb.gov.in/en/ground-water-resource-assessment-0

        **India Data Centre Watch:**
        https://github.com/Ashwask/india-datacenter-watch
        """
    )


# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "Data Centre Water Sustainability Intelligence System | "
    "Tamil Nadu prototype | Decision support, not regulatory clearance"
)
