import io
import json
import math
import datetime
import numpy as np
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import ezdxf

COPYRIGHT_NOTICE = "© 2026 Sandeep.V.Kumar. All Rights Reserved."

# ---------------------------------------------------------
# PAGE CONFIG & INITIAL SESSION STATE
# ---------------------------------------------------------
st.set_page_config(
    page_title="ASK-Design | Custom Parametric House CAD",
    page_icon="🏛️",
    layout="wide"
)

def load_default_state():
    st.session_state.rooms_df = pd.DataFrame([
        {"Room Name": "Living / Dining", "X (mm)": 0, "Y (mm)": 0, "Width X (mm)": 6500, "Length Y (mm)": 5000},
        {"Room Name": "Kitchen", "X (mm)": 0, "Y (mm)": 5000, "Width X (mm)": 4000, "Length Y (mm)": 3000},
        {"Room Name": "Bathroom / Laundry", "X (mm)": 4000, "Y (mm)": 5000, "Width X (mm)": 2500, "Length Y (mm)": 3000},
        {"Room Name": "Master Bedroom", "X (mm)": 6500, "Y (mm)": 4000, "Width X (mm)": 5500, "Length Y (mm)": 4000},
        {"Room Name": "Bedroom 2", "X (mm)": 6500, "Y (mm)": 0, "Width X (mm)": 5500, "Length Y (mm)": 4000},
    ])
    st.session_state.openings_df = pd.DataFrame([
        {"Type": "Entry Door", "Wall": "South", "Offset X/Y (mm)": 2500, "Width (mm)": 1000, "Height (mm)": 2100},
        {"Type": "Sliding Door", "Wall": "South", "Offset X/Y (mm)": 4500, "Width (mm)": 2400, "Height (mm)": 2100},
        {"Type": "Window", "Wall": "North", "Offset X/Y (mm)": 2000, "Width (mm)": 1500, "Height (mm)": 1200},
        {"Type": "Window", "Wall": "North", "Offset X/Y (mm)": 5200, "Width (mm)": 900, "Height (mm)": 900},
        {"Type": "Window", "Wall": "North", "Offset X/Y (mm)": 9000, "Width (mm)": 1800, "Height (mm)": 1200},
        {"Type": "Window", "Wall": "East", "Offset X/Y (mm)": 2000, "Width (mm)": 1800, "Height (mm)": 1200},
        {"Type": "Window", "Wall": "East", "Offset X/Y (mm)": 6000, "Width (mm)": 1800, "Height (mm)": 1200},
    ])

if "rooms_df" not in st.session_state:
    load_default_state()

st.title("🏛️ ASK-Design: Freeform Parametric House CAD")
st.caption(f"Add/remove rooms, customize walls, attach verandahs or carports, and export construction PDFs, AutoCAD (.DXF), and FJD Costed BOQs. | **{COPYRIGHT_NOTICE}**")

# ---------------------------------------------------------
# SIDEBAR: GLOBAL BUILDING ENVELOPE, WINGS & SAVE/LOAD
# ---------------------------------------------------------
with st.sidebar:
    st.header("1. Project & Drawing Info")
    project_name = st.text_input("Project Title", "CUSTOM RESIDENCE - LOT 14")
    client_name = st.text_input("Client / Location", "Nadi, Fiji")
    drawing_no = st.text_input("Sheet Number", "A-101")

    st.header("2. Main House Footprint (mm)")
    L = float(st.number_input("Total Building Length X (mm)", min_value=4000, max_value=30000, value=12000, step=500))
    W = float(st.number_input("Total Building Width Y (mm)", min_value=4000, max_value=24000, value=8000, step=500))
    H = float(st.number_input("Wall Stud Height (mm)", min_value=2400, max_value=4200, value=2700, step=100))
    ew = float(st.selectbox("Exterior Wall Thickness (mm)", [150, 200, 250], index=1))
    iw = float(st.selectbox("Interior Wall Thickness (mm)", [100, 120, 150], index=0))

    st.header("3. Roof & Cyclone Specs")
    roof_type = st.selectbox("Roof Style", ["Gable Roof", "Hip Roof", "Skillion (Mono-Pitch)"])
    roof_pitch_deg = st.slider("Roof Pitch (Degrees)", 5, 35, 20, step=1)
    eave_overhang_mm = st.slider("Eave Overhang (mm)", 300, 1200, 600, step=100)
    stud_spacing_mm = st.selectbox("Wall Stud Spacing (mm)", [400, 600], index=0)

    st.header("4. Add-On Architectural Wings")
    has_verandah = st.checkbox("Add Front Verandah / Deck (South)", value=True)
    verandah_depth = float(st.slider("Verandah Depth (mm)", 1500, 4500, 2500, step=250)) if has_verandah else 0.0

    has_carport = st.checkbox("Add Attached Carport / Garage (West)", value=False)
    carport_width = float(st.slider("Carport Width (mm)", 3000, 7000, 3600, step=200)) if has_carport else 0.0

    st.header("5. Save / Load Design File")
    design_payload = {
        "project_name": project_name, "client_name": client_name,
        "L": L, "W": W, "H": H, "ew": ew, "iw": iw,
        "roof_type": roof_type, "roof_pitch_deg": roof_pitch_deg,
        "has_verandah": has_verandah, "verandah_depth": verandah_depth,
        "has_carport": has_carport, "carport_width": carport_width,
        "rooms": st.session_state.rooms_df.to_dict(orient="records"),
        "openings": st.session_state.openings_df.to_dict(orient="records")
    }
    st.download_button(
        "💾 Save Design (.JSON)",
        data=json.dumps(design_payload, indent=2),
        file_name=f"{drawing_no}_Design.json",
        mime="application/json"
    )
    uploaded_json = st.file_uploader("📂 Load Saved Design (.JSON)", type=["json"])
    if uploaded_json is not None:
        loaded = json.load(uploaded_json)
        st.session_state.rooms_df = pd.DataFrame(loaded["rooms"])
        st.session_state.openings_df = pd.DataFrame(loaded["openings"])
        st.success("Loaded rooms & openings from file!")

    if st.button("🔄 Reset to Default Layout"):
        load_default_state()
        st.rerun()

    st.divider()
    st.caption(COPYRIGHT_NOTICE)

# ---------------------------------------------------------
# WORKSPACE TABS: DESIGN STUDIO, 3D VIEW, BOQ & EXPORTS
# ---------------------------------------------------------
tab_studio, tab_3d, tab_boq, tab_export = st.tabs([
    "✏️ 1. Interactive Floor Plan Designer",
    "🧊 2. Live 3D Architectural View",
    "💰 3. BOQ & FJD Cost Estimator",
    "📥 4. Export Blueprints (PDF & .DXF)"
])

with tab_studio:
    st.subheader("Custom Room Layout & Openings Editor")
    st.info("💡 **How to customize:** Click any cell to change room sizes or positions. Click **+** at the bottom of a table to add new rooms/windows, or select a row and press **Delete** to remove it.")

    col_r, col_o = st.columns([1.15, 1.0])
    with col_r:
        st.markdown("**A. Rooms & Partitions (Coordinates in mm from Bottom-Left `0,0`)**")
        edited_rooms = st.data_editor(
            st.session_state.rooms_df,
            num_rows="dynamic",
            use_container_width=True,
            key="rooms_editor"
        )
        st.session_state.rooms_df = edited_rooms

    with col_o:
        st.markdown("**B. Doors & Exterior Windows**")
        edited_openings = st.data_editor(
            st.session_state.openings_df,
            num_rows="dynamic",
            use_container_width=True,
            column_config={
                "Type": st.column_config.SelectboxColumn("Type", options=["Entry Door", "Sliding Door", "Window"]),
                "Wall": st.column_config.SelectboxColumn("Wall", options=["South", "North", "East", "West"]),
            },
            key="openings_editor"
        )
        st.session_state.openings_df = edited_openings

# Clean numeric dataframes safely
rooms = st.session_state.rooms_df.dropna(subset=["Width X (mm)", "Length Y (mm)"]).copy()
openings = st.session_state.openings_df.dropna(subset=["Width (mm)"]).copy()

# ---------------------------------------------------------
# CORE GEOMETRY & QUANTITY CALCULATIONS
# ---------------------------------------------------------
ridge_rise = (W / 2.0) * math.tan(math.radians(roof_pitch_deg)) if roof_type != "Skillion (Mono-Pitch)" else W * math.tan(math.radians(roof_pitch_deg))
total_building_h = H + ridge_rise
rafter_len = ((W / 2.0) + eave_overhang_mm) / math.cos(math.radians(roof_pitch_deg)) if roof_type != "Skillion (Mono-Pitch)" else (W + 2*eave_overhang_mm) / math.cos(math.radians(roof_pitch_deg))

gross_house_m2 = (L * W) / 1e6
verandah_m2 = (L * verandah_depth) / 1e6 if has_verandah else 0.0
carport_m2 = (carport_width * W) / 1e6 if has_carport else 0.0
total_covered_m2 = gross_house_m2 + verandah_m2 + carport_m2

# Calculate interior wall length from room boundaries
int_wall_mm = 0.0
for _, r in rooms.iterrows():
    rx, ry, rw, rl = float(r["X (mm)"]), float(r["Y (mm)"]), float(r["Width X (mm)"]), float(r["Length Y (mm)"])
    if rx > 0:
        int_wall_mm += rl
    if ry > 0:
        int_wall_mm += rw

ext_perimeter_m = 2 * (L + W) / 1000.0
int_wall_len_m = int_wall_mm / 1000.0
total_wall_len_m = ext_perimeter_m + int_wall_len_m

stud_count = math.ceil((total_wall_len_m * 1000.0) / stud_spacing_mm) + (len(rooms) * 6)
top_bottom_plates_m = round(total_wall_len_m * 3, 1)
concrete_slab_m3 = round((gross_house_m2 + verandah_m2 + carport_m2) * 0.12, 2)
roof_area_m2 = round(((L + 2*eave_overhang_mm + carport_width)/1000.0) * ((W + verandah_depth + 2*eave_overhang_mm)/1000.0) / math.cos(math.radians(roof_pitch_deg)), 2)
ext_cladding_m2 = round((ext_perimeter_m * (H / 1000.0)) + (W/1000.0 * (ridge_rise/1000.0)), 2)

door_count = len(openings[openings["Type"].isin(["Entry Door", "Sliding Door"])])
win_count = len(openings[openings["Type"] == "Window"])

# KPI Ribbon
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Enclosed House Area", f"{gross_house_m2:.1f} m²")
k2.metric("Total Covered Area", f"{total_covered_m2:.1f} m²")
k3.metric("Total Rooms", f"{len(rooms)}")
k4.metric("Wall Studs Est.", f"{stud_count} pcs")
k5.metric("Roof Area", f"{roof_area_m2:.1f} m²")

# ---------------------------------------------------------
# FUNCTION 1: 3D INTERACTIVE MODEL (PLOTLY)
# ---------------------------------------------------------
def build_3d_model():
    fig = go.Figure()

    def add_box(x0, y0, z0, x1, y1, z1, color, name, opacity=0.9):
        x = [x0, x1, x1, x0, x0, x1, x1, x0]
        y = [y0, y0, y1, y1, y0, y0, y1, y1]
        z = [z0, z0, z0, z0, z1, z1, z1, z1]
        i = [7, 0, 0, 0, 4, 4, 6, 6, 4, 0, 3, 2]
        j = [3, 4, 1, 2, 5, 6, 5, 2, 0, 1, 6, 3]
        k = [0, 7, 2, 3, 6, 7, 1, 1, 5, 5, 7, 6]
        fig.add_trace(go.Mesh3d(x=x, y=y, z=z, i=i, j=j, k=k, color=color, opacity=opacity, name=name, showscale=False))

    # Main Concrete Slab
    add_box(-100, -100 - verandah_depth, -150, L + 100, W + 100, 0, "#7f8c8d", "Concrete Slab", 1.0)

    # Attached Carport Slab & Posts (West side)
    if has_carport:
        add_box(-carport_width, 0, -150, -100, W, 0, "#95a5a6", "Carport Slab", 1.0)
        for py in [200, W - 200]:
            add_box(-carport_width + 150, py - 75, 0, -carport_width + 300, py + 75, H, "#34495e", "Carport Post", 1.0)
        add_box(-carport_width, -200, H, 0, W + 200, H + 200, "#2980b9", "Carport Roof", 0.45)

    # Verandah Posts & Roof (South side)
    if has_verandah:
        num_posts = max(3, int(L // 3000) + 1)
        for px in np.linspace(150, L - 150, num_posts):
            add_box(px - 60, -verandah_depth + 100, 0, px + 60, -verandah_depth + 220, H, "#34495e", "Verandah Post", 1.0)
        add_box(-eave_overhang_mm, -verandah_depth - 200, H, L + eave_overhang_mm, 0, H + 180, "#2980b9", "Verandah Roof", 0.45)

    # Exterior Walls
    add_box(0, 0, 0, L, ew, H, "#ecf0f1", "South Wall", 0.85)
    add_box(0, W - ew, 0, L, W, H, "#ecf0f1", "North Wall", 0.85)
    add_box(0, ew, 0, ew, W - ew, H, "#ecf0f1", "West Wall", 0.85)
    add_box(L - ew, ew, 0, L, W - ew, H, "#ecf0f1", "East Wall", 0.85)

    # Dynamic Interior Room Partitions
    for _, r in rooms.iterrows():
        rx, ry, rw, rl = float(r["X (mm)"]), float(r["Y (mm)"]), float(r["Width X (mm)"]), float(r["Length Y (mm)"])
        if rx > 0:
            add_box(rx - iw/2, max(ew, ry), 0, rx + iw/2, min(W - ew, ry + rl), H, "#bdc3c7", f"{r['Room Name']} Wall", 0.9)
        if ry > 0:
            add_box(max(ew, rx), ry - iw/2, 0, min(L - ew, rx + rw), ry + iw/2, H, "#bdc3c7", f"{r['Room Name']} Wall", 0.9)

    # Main Roof Geometry
    ov = eave_overhang_mm
    if roof_type == "Skillion (Mono-Pitch)":
        rx = [-ov, L+ov, L+ov, -ov, -ov, L+ov, L+ov, -ov]
        ry = [-ov, -ov, W+ov, W+ov, -ov, -ov, W+ov, W+ov]
        rz = [H, H, H, H, H + 150, H + 150, total_building_h, total_building_h]
        i = [7, 0, 0, 0, 4, 4, 6, 6, 4, 0, 3, 2]
        j = [3, 4, 1, 2, 5, 6, 5, 2, 0, 1, 6, 3]
        k = [0, 7, 2, 3, 6, 7, 1, 1, 5, 5, 7, 6]
        fig.add_trace(go.Mesh3d(x=rx, y=ry, z=rz, i=i, j=j, k=k, color="#2980b9", opacity=0.35, name="Skillion Roof"))
    else:
        rx = [-ov, L+ov, L+ov, -ov, -ov, L+ov]
        ry = [-ov, -ov, W+ov, W+ov, W/2.0, W/2.0]
        rz = [H, H, H, H, total_building_h, total_building_h]
        ri = [0, 0, 3, 3, 0, 1]
        rj = [1, 5, 2, 4, 4, 2]
        rk = [5, 4, 4, 5, 3, 5]
        fig.add_trace(go.Mesh3d(x=rx, y=ry, z=rz, i=ri, j=rj, k=rk, color="#2980b9", opacity=0.35, name=roof_type))

    fig.update_layout(
        scene=dict(
            xaxis=dict(title="Length X (mm)", backgroundcolor="#f8f9fa"),
            yaxis=dict(title="Width Y (mm)", backgroundcolor="#f8f9fa"),
            zaxis=dict(title="Height Z (mm)", backgroundcolor="#f8f9fa"),
            aspectmode="data"
        ),
        margin=dict(l=0, r=0, t=10, b=0),
        height=550
    )
    return fig

with tab_3d:
    st.plotly_chart(build_3d_model(), use_container_width=True)

# ---------------------------------------------------------
# TAB 3: BOQ & FJD COST ESTIMATOR
# ---------------------------------------------------------
with tab_boq:
    st.subheader("Automated Bill of Quantities & FJD Cost Estimator")
    st.write("Edit the **Unit Rate (FJD)** column below to match your local supplier quotes in Fiji.")

    default_boq = pd.DataFrame([
        {"Category": "Substructure", "Item": "Reinforced Concrete Slab (120mm, 25MPa)", "Unit": "m³", "Quantity": concrete_slab_m3, "Unit Rate (FJD)": 420.0},
        {"Category": "Framing", "Item": f"Treated Timber / Steel Studs ({stud_spacing_mm}mm O.C.)", "Unit": "pcs", "Quantity": float(stud_count), "Unit Rate (FJD)": 28.0},
        {"Category": "Framing", "Item": "Top & Bottom Wall Plates (Linear)", "Unit": "m", "Quantity": top_bottom_plates_m, "Unit Rate (FJD)": 12.5},
        {"Category": "Envelope", "Item": "Exterior Cladding & Weatherboard", "Unit": "m²", "Quantity": ext_cladding_m2, "Unit Rate (FJD)": 65.0},
        {"Category": "Roofing", "Item": f"Cyclone-Rated Roofing Iron & Sarking ({roof_type})", "Unit": "m²", "Quantity": roof_area_m2, "Unit Rate (FJD)": 58.0},
        {"Category": "Openings", "Item": "Exterior & Sliding Doors (Installed)", "Unit": "set", "Quantity": float(door_count), "Unit Rate (FJD)": 950.0},
        {"Category": "Openings", "Item": "Interior Hollow-Core Doors", "Unit": "set", "Quantity": float(max(1, len(rooms) - 1)), "Unit Rate (FJD)": 380.0},
        {"Category": "Openings", "Item": "Aluminum Sliding Windows (Glazed)", "Unit": "set", "Quantity": float(win_count), "Unit Rate (FJD)": 620.0},
    ])

    edited_boq = st.data_editor(default_boq, use_container_width=True, hide_index=True)
    edited_boq["Total Cost (FJD)"] = edited_boq["Quantity"] * edited_boq["Unit Rate (FJD)"]
    grand_total_fjd = edited_boq["Total Cost (FJD)"].sum()

    st.metric("Estimated Material & Shell Cost (FJD)", f"${grand_total_fjd:,.2f} FJD")
    st.download_button(
        "⬇️ Download Costed BOQ (.CSV)",
        data=edited_boq.to_csv(index=False).encode("utf-8"),
        file_name=f"{drawing_no}_Costed_BOQ.csv",
        mime="text/csv"
    )

# ---------------------------------------------------------
# FUNCTION 2: GENERATE SCALED VECTOR BLUEPRINT PDF (MATPLOTLIB)
# ---------------------------------------------------------
def build_blueprint_pdf():
    fig = plt.figure(figsize=(16.54, 11.69), dpi=300)
    fig.patch.set_facecolor("white")

    border_ax = fig.add_axes([0.02, 0.02, 0.96, 0.96])
    border_ax.set_xlim(0, 100)
    border_ax.set_ylim(0, 100)
    border_ax.axis("off")
    border_ax.add_patch(patches.Rectangle((0, 0), 100, 100, fill=False, edgecolor="black", linewidth=2.0))
    border_ax.add_patch(patches.Rectangle((0.6, 0.8), 98.8, 98.4, fill=False, edgecolor="black", linewidth=0.8))

    # Title Block with Copyright
    border_ax.add_patch(patches.Rectangle((70, 0.8), 29.4, 19.5, fill=False, edgecolor="black", linewidth=1.2))
    border_ax.plot([70, 99.4], [15.5, 15.5], color="black", linewidth=0.8)
    border_ax.plot([70, 99.4], [10.8, 10.8], color="black", linewidth=0.8)
    border_ax.plot([70, 99.4], [5.5, 5.5], color="black", linewidth=0.8)
    border_ax.plot([88, 88], [5.5, 10.8], color="black", linewidth=0.8)

    border_ax.text(71, 17.0, f"PROJECT: {project_name}", fontsize=9, fontweight="bold", family="monospace")
    border_ax.text(71, 12.4, f"SITE/CLIENT: {client_name}", fontsize=8, family="monospace")
    border_ax.text(71, 7.4, f"DATE: {datetime.date.today().isoformat()}", fontsize=7.5, family="monospace")
    border_ax.text(89, 7.4, f"DWG: {drawing_no}", fontsize=10, fontweight="bold", family="monospace")
    border_ax.text(71, 2.3, COPYRIGHT_NOTICE, fontsize=7.5, fontweight="bold", family="monospace")

    # SUBPLOT 1: DYNAMIC FLOOR PLAN
    ax_plan = fig.add_axes([0.06, 0.24, 0.56, 0.69])
    ax_plan.set_aspect("equal")
    ax_plan.axis("off")
    ax_plan.set_title("1. ARCHITECTURAL FLOOR PLAN (ALL DIMENSIONS IN MM)", fontsize=11, fontweight="bold", family="monospace", pad=12)

    # Optional Verandah & Carport Outlines
    if has_verandah:
        ax_plan.add_patch(patches.Rectangle((0, -verandah_depth), L, verandah_depth, facecolor="#f8f9f9", edgecolor="black", linestyle="--", linewidth=1.0))
        ax_plan.text(L / 2.0, -verandah_depth / 2.0, f"VERANDAH / DECK\n({verandah_m2:.1f} m²)", ha="center", va="center", fontsize=7.5, family="monospace")

    if has_carport:
        ax_plan.add_patch(patches.Rectangle((-carport_width, 0), carport_width, W, facecolor="#f8f9f9", edgecolor="black", linestyle="--", linewidth=1.0))
        ax_plan.text(-carport_width / 2.0, W / 2.0, f"CARPORT\n({carport_m2:.1f} m²)", ha="center", va="center", fontsize=7.5, family="monospace")

    # Exterior Walls
    ax_plan.add_patch(patches.Rectangle((0, 0), L, W, facecolor="#d5dbdb", edgecolor="black", linewidth=1.5))
    ax_plan.add_patch(patches.Rectangle((ew, ew), L - 2*ew, W - 2*ew, facecolor="white", edgecolor="black", linewidth=1.2))

    # Draw Custom Rooms & Partitions
    for _, r in rooms.iterrows():
        rx, ry, rw, rl = float(r["X (mm)"]), float(r["Y (mm)"]), float(r["Width X (mm)"]), float(r["Length Y (mm)"])
        if rx > 0:
            ax_plan.add_patch(patches.Rectangle((rx - iw/2, max(ew, ry)), iw, min(W - ew, ry + rl) - max(ew, ry), facecolor="#d5dbdb", edgecolor="black", linewidth=1.0))
        if ry > 0:
            ax_plan.add_patch(patches.Rectangle((max(ew, rx), ry - iw/2), min(L - ew, rx + rw) - max(ew, rx), iw, facecolor="#d5dbdb", edgecolor="black", linewidth=1.0))
        area_m2 = (rw * rl) / 1e6
        ax_plan.text(rx + rw/2.0, ry + rl/2.0, f"{r['Room Name'].upper()}\n{area_m2:.1f} m²", ha="center", va="center", fontsize=7.5, fontweight="bold", family="monospace")

    # Draw Custom Doors & Windows
    for _, op in openings.iterrows():
        otype, wall = op["Type"], op["Wall"]
        off, ow = float(op["Offset X/Y (mm)"]), float(op["Width (mm)"])
        if wall == "South":
            ax_plan.add_patch(patches.Rectangle((off, -10), ow, ew + 20, facecolor="white", edgecolor="black" if otype=="Window" else "none", linewidth=0.9, zorder=3))
            if "Door" in otype:
                ax_plan.plot([off, off], [ew, ew + min(ow, 1000)], color="black", linewidth=1.1, zorder=4)
                ax_plan.add_patch(patches.Arc((off, ew), min(ow, 1000)*2, min(ow, 1000)*2, theta1=0, theta2=90, linestyle="--", linewidth=0.7, zorder=4))
            else:
                ax_plan.plot([off, off + ow], [ew/2, ew/2], color="black", linewidth=0.8, zorder=4)
        elif wall == "North":
            ax_plan.add_patch(patches.Rectangle((off, W - ew - 10), ow, ew + 20, facecolor="white", edgecolor="black", linewidth=0.9, zorder=3))
            ax_plan.plot([off, off + ow], [W - ew/2, W - ew/2], color="black", linewidth=0.8, zorder=4)
        elif wall == "East":
            ax_plan.add_patch(patches.Rectangle((L - ew - 10, off), ew + 20, ow, facecolor="white", edgecolor="black", linewidth=0.9, zorder=3))
            ax_plan.plot([L - ew/2, L - ew/2], [off, off + ow], color="black", linewidth=0.8, zorder=4)
        elif wall == "West":
            ax_plan.add_patch(patches.Rectangle((-10, off), ew + 20, ow, facecolor="white", edgecolor="black", linewidth=0.9, zorder=3))
            ax_plan.plot([ew/2, ew/2], [off, off + ow], color="black", linewidth=0.8, zorder=4)

    # Overall Dimensions
    dim_y = -verandah_depth - 850
    ax_plan.plot([0, L], [dim_y, dim_y], color="black", linewidth=0.8)
    ax_plan.plot([0, 0], [dim_y - 200, dim_y + 200], color="black", linewidth=0.8)
    ax_plan.plot([L, L], [dim_y - 200, dim_y + 200], color="black", linewidth=0.8)
    ax_plan.text(L / 2.0, dim_y + 150, f"OVERALL LENGTH: {int(L)} mm", ha="center", fontsize=8, fontweight="bold", family="monospace")

    dim_x = -carport_width - 850
    ax_plan.plot([dim_x, dim_x], [0, W], color="black", linewidth=0.8)
    ax_plan.plot([dim_x - 200, dim_x + 200], [0, 0], color="black", linewidth=0.8)
    ax_plan.plot([dim_x - 200, dim_x + 200], [W, W], color="black", linewidth=0.8)
    ax_plan.text(dim_x - 180, W / 2.0, f"WIDTH: {int(W)} mm", ha="right", va="center", rotation=90, fontsize=8, fontweight="bold", family="monospace")

    ax_plan.set_xlim(-carport_width - 1800, L + 1000)
    ax_plan.set_ylim(-verandah_depth - 1800, W + 1000)

    # SUBPLOT 2: FRONT ELEVATION
    ax_elev = fig.add_axes([0.65, 0.56, 0.31, 0.35])
    ax_elev.set_aspect("equal")
    ax_elev.axis("off")
    ax_elev.set_title("2. SOUTH ELEVATION (FRONT)", fontsize=10, fontweight="bold", family="monospace", pad=10)

    ax_elev.plot([-carport_width - 1000, L + 1000], [0, 0], color="black", linewidth=1.8)
    ax_elev.add_patch(patches.Rectangle((0, 0), L, H, facecolor="#f4f6f7", edgecolor="black", linewidth=1.2))
    ax_elev.add_patch(patches.Rectangle((-eave_overhang_mm, H), L + 2*eave_overhang_mm, 180, facecolor="#d5dbdb", edgecolor="black", linewidth=1.0))
    ax_elev.add_patch(patches.Rectangle((-eave_overhang_mm, H + 180), L + 2*eave_overhang_mm, ridge_rise, facecolor="#eaecee", edgecolor="black", linewidth=1.2))
    ax_elev.text(L / 2.0, -550, f"RIDGE: {int(total_building_h)} mm | {roof_type.upper()} ({roof_pitch_deg}°)", ha="center", fontsize=7.5, family="monospace")
    ax_elev.set_xlim(-carport_width - 1200, L + 1200)
    ax_elev.set_ylim(-1000, total_building_h + 800)

    # SUBPLOT 3: TECHNICAL NOTES
    ax_notes = fig.add_axes([0.65, 0.23, 0.31, 0.30])
    ax_notes.axis("off")
    notes_text = (
        "3. ARCHITECTURAL & STRUCTURAL NOTES\n"
        "-----------------------------------------\n"
        f"• ENCLOSED AREA    : {gross_house_m2:.2f} m²\n"
        f"• TOTAL COVERED    : {total_covered_m2:.2f} m²\n"
        f"• ROOM COUNT       : {len(rooms)} Rooms\n"
        f"• WALL FRAMING     : {ew}mm Ext / {iw}mm Int\n"
        f"• STUD SPACING     : {stud_spacing_mm}mm O.C.\n"
        f"• ROOF SYSTEM      : {roof_type} @ {roof_pitch_deg}°\n"
        f"• EST. SHELL COST  : ${grand_total_fjd:,.2f} FJD\n"
        "-----------------------------------------\n"
        "VERIFY ALL DIMENSIONS ON SITE PRIOR TO\n"
        "CONSTRUCTION. DO NOT SCALE FROM PRINT."
    )
    ax_notes.text(0.0, 0.98, notes_text, va="top", ha="left", fontsize=8, family="monospace", linespacing=1.45)

    pdf_buffer = io.BytesIO()
    fig.savefig(pdf_buffer, format="pdf")
    plt.close(fig)
    pdf_buffer.seek(0)
    return pdf_buffer

# ---------------------------------------------------------
# FUNCTION 3: NATIVE AUTOCAD .DXF EXPORTER (EZDXF)
# ---------------------------------------------------------
def build_dxf_file():
    doc = ezdxf.new("R2010")
    doc.header["$LASTSAVEDBY"] = "Sandeep.V.Kumar"
    msp = doc.modelspace()

    doc.layers.add("WALLS", color=7)
    doc.layers.add("WINGS_DECKS", color=4)
    doc.layers.add("TEXT_NOTES", color=2)

    # Outer & inner walls
    msp.add_lwpolyline([(0, 0), (L, 0), (L, W), (0, W), (0, 0)], dxfattribs={"layer": "WALLS"})
    msp.add_lwpolyline([(ew, ew), (L-ew, ew), (L-ew, W-ew), (ew, W-ew), (ew, ew)], dxfattribs={"layer": "WALLS"})

    if has_verandah:
        msp.add_lwpolyline([(0, 0), (L, 0), (L, -verandah_depth), (0, -verandah_depth), (0, 0)], dxfattribs={"layer": "WINGS_DECKS"})
    if has_carport:
        msp.add_lwpolyline([(-carport_width, 0), (0, 0), (0, W), (-carport_width, W), (-carport_width, 0)], dxfattribs={"layer": "WINGS_DECKS"})

    # Dynamic Rooms & Partitions
    for _, r in rooms.iterrows():
        rx, ry, rw, rl = float(r["X (mm)"]), float(r["Y (mm)"]), float(r["Width X (mm)"]), float(r["Length Y (mm)"])
        if rx > 0:
            msp.add_lwpolyline([(rx - iw/2, max(ew, ry)), (rx + iw/2, max(ew, ry)), (rx + iw/2, min(W - ew, ry + rl)), (rx - iw/2, min(W - ew, ry + rl)), (rx - iw/2, max(ew, ry))], dxfattribs={"layer": "WALLS"})
        if ry > 0:
            msp.add_lwpolyline([(max(ew, rx), ry - iw/2), (min(L - ew, rx + rw), ry - iw/2), (min(L - ew, rx + rw), ry + iw/2), (max(ew, rx), ry + iw/2), (max(ew, rx), ry - iw/2)], dxfattribs={"layer": "WALLS"})
        area_m2 = (rw * rl) / 1e6
        msp.add_text(f"{r['Room Name']} ({area_m2:.1f} m2)", dxfattribs={"layer": "TEXT_NOTES", "height": 220}).set_placement((rx + rw/2.0, ry + rl/2.0))

    msp.add_text(COPYRIGHT_NOTICE, dxfattribs={"layer": "TEXT_NOTES", "height": 200}).set_placement((0, -verandah_depth - 1000))

    text_stream = io.StringIO()
    doc.write(text_stream)
    return text_stream.getvalue().encode("utf-8")

# ---------------------------------------------------------
# TAB 4: EXPORT BLUEPRINTS & CAD
# ---------------------------------------------------------
with tab_export:
    st.subheader("Download Full Construction Package")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**1. Scaled Vector Blueprint Sheet (A3 PDF)**")
        st.write("Generates your custom rooms, doors, windows, verandah/carport wings, front elevation, and FJD cost summary.")
        st.download_button(
            "📄 Download Vector Blueprint (.PDF)",
            data=build_blueprint_pdf(),
            file_name=f"{drawing_no}_{project_name.replace(' ', '_')}.pdf",
            mime="application/pdf"
        )
    with c2:
        st.markdown("**2. Native AutoCAD Drawing File (.DXF)**")
        st.write("Exports separated CAD layers (`WALLS`, `WINGS_DECKS`, `TEXT_NOTES`) for AutoCAD, Revit, or BricsCAD.")
        st.download_button(
            "📐 Download AutoCAD File (.DXF)",
            data=build_dxf_file(),
            file_name=f"{drawing_no}_{project_name.replace(' ', '_')}.dxf",
            mime="application/dxf"
        )

st.divider()
st.markdown(f"<div style='text-align: center; color: gray; font-size: 0.85em;'>{COPYRIGHT_NOTICE}</div>", unsafe_allow_html=True)
