import io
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
# PAGE CONFIG & STYLING
# ---------------------------------------------------------
st.set_page_config(
    page_title="Parametric Architectural CAD & Blueprint Engine",
    page_icon="📐",
    layout="wide"
)

st.title("📐 Parametric Architectural CAD & Blueprint Generator")
st.caption(f"Configure dimensions to generate live 3D massing, construction-grade vector blueprints (PDF), AutoCAD files (.DXF), and a Bill of Quantities. | **{COPYRIGHT_NOTICE}**")

# ---------------------------------------------------------
# SIDEBAR: ARCHITECTURAL & STRUCTURAL PARAMETERS
# ---------------------------------------------------------
with st.sidebar:
    st.header("1. Project Metadata")
    project_name = st.text_input("Project Title", "MODULAR RESIDENCE - TYPE A")
    client_name = st.text_input("Client / Site", "Lot 14, Nadi Bay")
    drawing_no = st.text_input("Drawing Number", "A-101")

    st.header("2. Building Envelope (mm)")
    length_mm = st.slider("Overall Length (X-Axis, mm)", 6000, 20000, 12000, step=500)
    width_mm = st.slider("Overall Width (Y-Axis, mm)", 4000, 14000, 8000, step=500)
    wall_height_mm = st.slider("Stud Wall Height (mm)", 2400, 3600, 2700, step=100)
    ext_wall_thick = st.selectbox("Exterior Wall Thickness (mm)", [150, 200, 250], index=1)
    int_wall_thick = st.selectbox("Interior Partition Thickness (mm)", [100, 120, 150], index=0)

    st.header("3. Interior Layout Split")
    living_ratio = st.slider("Living/Kitchen Zone Ratio (%)", 40, 70, 55, step=5)
    bed1_ratio = st.slider("Bedroom 1 vs Bedroom 2 Split (%)", 35, 65, 50, step=5)

    st.header("4. Roof & Structural Specs")
    roof_pitch_deg = st.slider("Gable Roof Pitch (Degrees)", 10, 35, 20, step=1)
    eave_overhang_mm = st.slider("Eave Overhang (mm)", 300, 900, 600, step=100)
    stud_spacing_mm = st.selectbox("Timber/Steel Stud Spacing (mm)", [400, 600], index=1)

    st.header("5. Openings (Standard Sizes)")
    front_door_w = st.selectbox("Entry Door Width (mm)", [900, 1000, 1200], index=1)
    win_w = st.selectbox("Standard Window Width (mm)", [1200, 1500, 1800, 2400], index=2)
    win_h = st.selectbox("Standard Window Height (mm)", [1200, 1500], index=0)

    st.divider()
    st.caption(COPYRIGHT_NOTICE)

# ---------------------------------------------------------
# CORE GEOMETRY & QUANTITY CALCULATIONS (SINGLE SOURCE OF TRUTH)
# ---------------------------------------------------------
L = float(length_mm)
W = float(width_mm)
H = float(wall_height_mm)
ew = float(ext_wall_thick)
iw = float(int_wall_thick)

# Room partition coordinates (mm from bottom-left 0,0)
split_x = round((L * (living_ratio / 100.0)) / 100) * 100
split_y = round((W * (bed1_ratio / 100.0)) / 100) * 100

# Roof geometry
ridge_rise = (W / 2.0) * math.tan(math.radians(roof_pitch_deg))
total_building_h = H + ridge_rise
rafter_len = ((W / 2.0) + eave_overhang_mm) / math.cos(math.radians(roof_pitch_deg))

# Net internal areas (m2)
living_area = ((split_x - ew - iw/2) * (W - 2*ew)) / 1e6
bed1_area = ((L - split_x - ew - iw/2) * (W - split_y - ew - iw/2)) / 1e6
bed2_area = ((L - split_x - ew - iw/2) * (split_y - ew - iw/2)) / 1e6
gross_floor_area = (L * W) / 1e6

# Openings positions (center coordinates)
entry_door_x = split_x / 2.0
win1_x = split_x * 0.25
win2_x = split_x * 0.75
win3_y = split_y + (W - split_y) / 2.0
win4_y = split_y / 2.0

# Bill of Quantities (BOQ) Engine
ext_perimeter_m = 2 * (L + W) / 1000.0
int_wall_len_m = (W - 2*ew + (L - split_x - ew)) / 1000.0
total_wall_len_m = ext_perimeter_m + int_wall_len_m

stud_count = math.ceil((total_wall_len_m * 1000.0) / stud_spacing_mm) + 18
top_bottom_plates_m = total_wall_len_m * 3
concrete_slab_m3 = round((L/1000.0) * (W/1000.0) * 0.12, 2)
roof_area_m2 = round(2 * (rafter_len / 1000.0) * ((L + 2*eave_overhang_mm) / 1000.0), 2)
ext_cladding_m2 = round((ext_perimeter_m * (H / 1000.0)) + (W/1000.0 * (ridge_rise/1000.0)), 2)

boq_df = pd.DataFrame([
    {"Category": "Substructure", "Item": "Concrete Floor Slab (120mm, 25MPa)", "Unit": "m³", "Quantity": concrete_slab_m3},
    {"Category": "Framing", "Item": f"Wall Studs ({stud_spacing_mm}mm centers)", "Unit": "pcs", "Quantity": stud_count},
    {"Category": "Framing", "Item": "Top & Bottom Wall Plates (Linear)", "Unit": "m", "Quantity": round(top_bottom_plates_m, 1)},
    {"Category": "Envelope", "Item": "Exterior Wall Cladding (incl. Gables)", "Unit": "m²", "Quantity": ext_cladding_m2},
    {"Category": "Roofing", "Item": "Roof Sheeting & Underlay", "Unit": "m²", "Quantity": roof_area_m2},
    {"Category": "Openings", "Item": f"Exterior Entry Door ({front_door_w}x2100mm)", "Unit": "set", "Quantity": 1},
    {"Category": "Openings", "Item": "Interior Hollow-Core Doors (820x2040mm)", "Unit": "set", "Quantity": 2},
    {"Category": "Openings", "Item": f"Aluminum Sliding Windows ({win_w}x{win_h}mm)", "Unit": "set", "Quantity": 4},
])

# ---------------------------------------------------------
# FUNCTION 1: GENERATE 3D INTERACTIVE MODEL (PLOTLY)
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

    add_box(-100, -100, -150, L+100, W+100, 0, "#7f8c8d", "Concrete Slab", 1.0)
    add_box(0, 0, 0, L, ew, H, "#ecf0f1", "South Wall", 0.85)
    add_box(0, W-ew, 0, L, W, H, "#ecf0f1", "North Wall", 0.85)
    add_box(0, ew, 0, ew, W-ew, H, "#ecf0f1", "West Wall", 0.85)
    add_box(L-ew, ew, 0, L, W-ew, H, "#ecf0f1", "East Wall", 0.85)

    add_box(split_x - iw/2, ew, 0, split_x + iw/2, W - ew, H, "#bdc3c7", "Main Partition", 0.9)
    add_box(split_x + iw/2, split_y - iw/2, 0, L - ew, split_y + iw/2, H, "#bdc3c7", "Bedroom Partition", 0.9)

    ov = eave_overhang_mm
    rx = [-ov, L+ov, L+ov, -ov, -ov, L+ov]
    ry = [-ov, -ov, W+ov, W+ov, W/2.0, W/2.0]
    rz = [H, H, H, H, total_building_h, total_building_h]
    ri = [0, 0, 3, 3, 0, 1]
    rj = [1, 5, 2, 4, 4, 2]
    rk = [5, 4, 4, 5, 3, 5]
    fig.add_trace(go.Mesh3d(x=rx, y=ry, z=rz, i=ri, j=rj, k=rk, color="#2980b9", opacity=0.35, name="Gable Roof"))

    fig.update_layout(
        scene=dict(
            xaxis=dict(title="Length (mm)", backgroundcolor="#f8f9fa"),
            yaxis=dict(title="Width (mm)", backgroundcolor="#f8f9fa"),
            zaxis=dict(title="Height (mm)", backgroundcolor="#f8f9fa"),
            aspectmode="data"
        ),
        margin=dict(l=0, r=0, t=10, b=0),
        height=520
    )
    return fig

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

    # Title Block (Bottom Right) with Copyright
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

    # -----------------------------------------------------
    # SUBPLOT 1: DIMENSIONED ARCHITECTURAL FLOOR PLAN
    # -----------------------------------------------------
    ax_plan = fig.add_axes([0.06, 0.25, 0.56, 0.68])
    ax_plan.set_aspect("equal")
    ax_plan.axis("off")
    ax_plan.set_title("1. GROUND FLOOR PLAN (ALL DIMENSIONS IN MM)", fontsize=11, fontweight="bold", family="monospace", pad=12)

    ax_plan.add_patch(patches.Rectangle((0, 0), L, W, facecolor="#d5dbdb", edgecolor="black", linewidth=1.5))
    ax_plan.add_patch(patches.Rectangle((ew, ew), L - 2*ew, W - 2*ew, facecolor="white", edgecolor="black", linewidth=1.2))

    ax_plan.add_patch(patches.Rectangle((split_x - iw/2, ew), iw, W - 2*ew, facecolor="#d5dbdb", edgecolor="black", linewidth=1.0))
    ax_plan.add_patch(patches.Rectangle((split_x + iw/2, split_y - iw/2), L - split_x - ew - iw/2, iw, facecolor="#d5dbdb", edgecolor="black", linewidth=1.0))

    dx0 = entry_door_x - front_door_w / 2.0
    ax_plan.add_patch(patches.Rectangle((dx0, -10), front_door_w, ew + 20, facecolor="white", edgecolor="none", zorder=3))
    ax_plan.plot([dx0, dx0], [ew, ew + front_door_w], color="black", linewidth=1.2, zorder=4)
    swing = patches.Arc((dx0, ew), front_door_w*2, front_door_w*2, angle=0, theta1=0, theta2=90, linestyle="--", linewidth=0.8, zorder=4)
    ax_plan.add_patch(swing)

    id_w = 820
    dy1 = split_y + 300
    ax_plan.add_patch(patches.Rectangle((split_x - iw/2 - 10, dy1), iw + 20, id_w, facecolor="white", edgecolor="none", zorder=3))
    ax_plan.plot([split_x + iw/2, split_x + iw/2 + id_w], [dy1, dy1], color="black", linewidth=1.0, zorder=4)
    ax_plan.add_patch(patches.Arc((split_x + iw/2, dy1), id_w*2, id_w*2, angle=0, theta1=0, theta2=90, linestyle="--", linewidth=0.7, zorder=4))

    dy2 = split_y - 300 - id_w
    ax_plan.add_patch(patches.Rectangle((split_x - iw/2 - 10, dy2), iw + 20, id_w, facecolor="white", edgecolor="none", zorder=3))
    ax_plan.plot([split_x + iw/2, split_x + iw/2 + id_w], [dy2 + id_w, dy2 + id_w], color="black", linewidth=1.0, zorder=4)
    ax_plan.add_patch(patches.Arc((split_x + iw/2, dy2 + id_w), id_w*2, id_w*2, angle=0, theta1=270, theta2=360, linestyle="--", linewidth=0.7, zorder=4))

    def draw_window_h(cx, y_pos, width):
        ax_plan.add_patch(patches.Rectangle((cx - width/2, y_pos), width, ew, facecolor="white", edgecolor="black", linewidth=1.0, zorder=3))
        ax_plan.plot([cx - width/2, cx + width/2], [y_pos + ew/2, y_pos + ew/2], color="black", linewidth=0.8, zorder=4)

    def draw_window_v(x_pos, cy, width):
        ax_plan.add_patch(patches.Rectangle((x_pos, cy - width/2), ew, width, facecolor="white", edgecolor="black", linewidth=1.0, zorder=3))
        ax_plan.plot([x_pos + ew/2, x_pos + ew/2], [cy - width/2, cy + width/2], color="black", linewidth=0.8, zorder=4)

    draw_window_h(win1_x, W - ew, win_w)
    draw_window_h(win2_x, W - ew, win_w)
    draw_window_v(L - ew, win3_y, win_w)
    draw_window_v(L - ew, win4_y, win_w)

    ax_plan.text(split_x / 2.0, W / 2.0, f"LIVING / KITCHEN\n{living_area:.1f} m²", ha="center", va="center", fontsize=8.5, fontweight="bold", family="monospace")
    ax_plan.text(split_x + (L - split_x)/2.0, split_y + (W - split_y)/2.0, f"BEDROOM 1\n{bed1_area:.1f} m²", ha="center", va="center", fontsize=8, fontweight="bold", family="monospace")
    ax_plan.text(split_x + (L - split_x)/2.0, split_y / 2.0, f"BEDROOM 2\n{bed2_area:.1f} m²", ha="center", va="center", fontsize=8, fontweight="bold", family="monospace")

    def draw_dim_h(x1, x2, y):
        ax_plan.plot([x1, x2], [y, y], color="black", linewidth=0.7)
        ax_plan.plot([x1, x1], [y - 180, y + 180], color="black", linewidth=0.7)
        ax_plan.plot([x2, x2], [y - 180, y + 180], color="black", linewidth=0.7)
        ax_plan.text((x1 + x2)/2.0, y + 120, f"{int(abs(x2 - x1))}", ha="center", va="bottom", fontsize=7.5, family="monospace")

    def draw_dim_v(y1, y2, x):
        ax_plan.plot([x, x], [y1, y2], color="black", linewidth=0.7)
        ax_plan.plot([x - 180, x + 180], [y1, y1], color="black", linewidth=0.7)
        ax_plan.plot([x - 180, x + 180], [y2, y2], color="black", linewidth=0.7)
        ax_plan.text(x - 140, (y1 + y2)/2.0, f"{int(abs(y2 - y1))}", ha="right", va="center", rotation=90, fontsize=7.5, family="monospace")

    draw_dim_h(0, split_x, -650)
    draw_dim_h(split_x, L, -650)
    draw_dim_h(0, L, -1350)

    draw_dim_v(0, split_y, -650)
    draw_dim_v(split_y, W, -650)
    draw_dim_v(0, W, -1350)

    ax_plan.set_xlim(-2000, L + 800)
    ax_plan.set_ylim(-2000, W + 800)

    # -----------------------------------------------------
    # SUBPLOT 2: FRONT ELEVATION (SOUTH VIEW)
    # -----------------------------------------------------
    ax_elev = fig.add_axes([0.65, 0.56, 0.31, 0.35])
    ax_elev.set_aspect("equal")
    ax_elev.axis("off")
    ax_elev.set_title("2. SOUTH ELEVATION (FRONT)", fontsize=10, fontweight="bold", family="monospace", pad=10)

    ax_elev.plot([-1200, L + 1200], [0, 0], color="black", linewidth=1.8)
    ax_elev.add_patch(patches.Rectangle((0, 0), L, H, facecolor="#f4f6f7", edgecolor="black", linewidth=1.2))
    ax_elev.add_patch(patches.Rectangle((dx0, 0), front_door_w, 2100, facecolor="white", edgecolor="black", linewidth=1.0))
    ax_elev.add_patch(patches.Rectangle((-eave_overhang_mm, H), L + 2*eave_overhang_mm, 180, facecolor="#d5dbdb", edgecolor="black", linewidth=1.0))
    ax_elev.add_patch(patches.Rectangle((-eave_overhang_mm, H + 180), L + 2*eave_overhang_mm, ridge_rise, facecolor="#eaecee", edgecolor="black", linewidth=1.2))

    ax_elev.text(L / 2.0, -550, f"RIDGE HEIGHT: {int(total_building_h)} mm | PITCH: {roof_pitch_deg}°", ha="center", fontsize=7.5, family="monospace")
    ax_elev.set_xlim(-1500, L + 1500)
    ax_elev.set_ylim(-1000, total_building_h + 800)

    # -----------------------------------------------------
    # SUBPLOT 3: SCHEDULES & TECHNICAL NOTES
    # -----------------------------------------------------
    ax_notes = fig.add_axes([0.65, 0.23, 0.31, 0.30])
    ax_notes.axis("off")
    notes_text = (
        "3. SCHEDULE & STRUCTURAL NOTES\n"
        "-----------------------------------------\n"
        f"• GROSS FLOOR AREA : {gross_floor_area:.2f} m²\n"
        f"• EXTERIOR WALLS   : {ext_wall_thick}mm Insulated Frame\n"
        f"• INTERIOR WALLS   : {int_wall_thick}mm Partition Frame\n"
        f"• STUD SPACING     : {stud_spacing_mm}mm O.C.\n"
        f"• SLAB SPEC        : 120mm Reinforced 25MPa\n"
        f"• ENTRY DOOR (D1)  : {front_door_w} x 2100mm Solid\n"
        f"• INT. DOORS (D2)  : 820 x 2040mm Hollow\n"
        f"• WINDOWS (W1-W4)  : {win_w} x {win_h}mm Alum.\n"
        "-----------------------------------------\n"
        "VERIFY ALL DIMENSIONS ON SITE PRIOR TO\n"
        "FABRICATION. DO NOT SCALE FROM PRINT."
    )
    ax_notes.text(0.0, 0.98, notes_text, va="top", ha="left", fontsize=8, family="monospace", linespacing=1.45)

    pdf_buffer = io.BytesIO()
    fig.savefig(pdf_buffer, format="pdf")
    plt.close(fig)
    pdf_buffer.seek(0)
    return pdf_buffer

# ---------------------------------------------------------
# FUNCTION 3: GENERATE NATIVE AUTOCAD .DXF FILE (EZDXF)
# ---------------------------------------------------------
def build_dxf_file():
    doc = ezdxf.new("R2010")
    doc.header["$LASTSAVEDBY"] = "Sandeep.V.Kumar"
    msp = doc.modelspace()

    doc.layers.add("WALLS", color=7)
    doc.layers.add("DOORS_WINDOWS", color=3)
    doc.layers.add("TEXT_NOTES", color=2)

    msp.add_lwpolyline([(0, 0), (L, 0), (L, W), (0, W), (0, 0)], dxfattribs={"layer": "WALLS"})
    msp.add_lwpolyline([(ew, ew), (L-ew, ew), (L-ew, W-ew), (ew, W-ew), (ew, ew)], dxfattribs={"layer": "WALLS"})

    msp.add_lwpolyline([
        (split_x - iw/2, ew), (split_x + iw/2, ew),
        (split_x + iw/2, W - ew), (split_x - iw/2, W - ew),
        (split_x - iw/2, ew)
    ], dxfattribs={"layer": "WALLS"})

    msp.add_lwpolyline([
        (split_x + iw/2, split_y - iw/2), (L - ew, split_y - iw/2),
        (L - ew, split_y + iw/2), (split_x + iw/2, split_y + iw/2),
        (split_x + iw/2, split_y - iw/2)
    ], dxfattribs={"layer": "WALLS"})

    msp.add_text(f"LIVING/KITCHEN ({living_area:.1f} m2)", dxfattribs={"layer": "TEXT_NOTES", "height": 250}).set_placement((split_x/2, W/2))
    msp.add_text(f"BEDROOM 1 ({bed1_area:.1f} m2)", dxfattribs={"layer": "TEXT_NOTES", "height": 250}).set_placement((split_x + (L-split_x)/2, split_y + (W-split_y)/2))
    msp.add_text(f"BEDROOM 2 ({bed2_area:.1f} m2)", dxfattribs={"layer": "TEXT_NOTES", "height": 250}).set_placement((split_x + (L-split_x)/2, split_y/2))
    msp.add_text(COPYRIGHT_NOTICE, dxfattribs={"layer": "TEXT_NOTES", "height": 200}).set_placement((0, -800))

    text_stream = io.StringIO()
    doc.write(text_stream)
    return text_stream.getvalue().encode("utf-8")

# ---------------------------------------------------------
# MAIN WORKSPACE TABS
# ---------------------------------------------------------
kpi1, kpi2, kpi3, kpi4 = st.columns(4)
kpi1.metric("Gross Floor Area", f"{gross_floor_area:.2f} m²")
kpi2.metric("Ridge Height", f"{int(total_building_h)} mm")
kpi3.metric("Wall Studs Required", f"{stud_count} pcs")
kpi4.metric("Roof Surface Area", f"{roof_area_m2} m²")

tab_3d, tab_boq, tab_export = st.tabs(["🧊 3D Structural Preview", "📋 Automated Bill of Quantities", "📥 Export Blueprints & CAD"])

with tab_3d:
    st.plotly_chart(build_3d_model(), use_container_width=True)

with tab_boq:
    st.subheader("Live Material & Quantity Take-Off")
    st.dataframe(boq_df, use_container_width=True, hide_index=True)
    csv_data = boq_df.to_csv(index=False).encode("utf-8")
    st.download_button("⬇️ Download BOQ (.CSV)", data=csv_data, file_name=f"{drawing_no}_BOQ.csv", mime="text/csv")

with tab_export:
    st.subheader("Download Construction Package")
    col_pdf, col_dxf = st.columns(2)

    with col_pdf:
        st.markdown("**1. Scaled Vector Architectural Sheet (A3 PDF)**")
        st.write("Includes dimensioned floor plan, room areas, front elevation, door swings, and structural notes.")
        pdf_bytes = build_blueprint_pdf()
        st.download_button(
            label="📄 Download Blueprint Set (.PDF)",
            data=pdf_bytes,
            file_name=f"{drawing_no}_{project_name.replace(' ', '_')}.pdf",
            mime="application/pdf"
        )

    with col_dxf:
        st.markdown("**2. Native AutoCAD Drawing File (.DXF)**")
        st.write("Includes separated CAD layers (`WALLS`, `TEXT_NOTES`) ready for AutoCAD, Revit, or BricsCAD.")
        dxf_bytes = build_dxf_file()
        st.download_button(
            label="📐 Download CAD File (.DXF)",
            data=dxf_bytes,
            file_name=f"{drawing_no}_{project_name.replace(' ', '_')}.dxf",
            mime="application/dxf"
        )

st.divider()
st.markdown(f"<div style='text-align: center; color: gray; font-size: 0.85em;'>{COPYRIGHT_NOTICE}</div>", unsafe_allow_html=True)
