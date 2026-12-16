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
from matplotlib.backends.backend_pdf import PdfPages
import ezdxf

COPYRIGHT_NOTICE = "© 2026 Sandeep.V.Kumar. All Rights Reserved."
REQUIRED_ROOM_COLS = ["Floor", "Room Name", "X (mm)", "Y (mm)", "Width X (mm)", "Length Y (mm)"]
REQUIRED_OPENING_COLS = ["Floor", "Type", "Wall", "Offset X/Y (mm)", "Width (mm)", "Height (mm)"]

# ---------------------------------------------------------
# PAGE CONFIG & SELF-HEALING SESSION STATE
# ---------------------------------------------------------
st.set_page_config(
    page_title="ASK-Design | Full Architectural BIM & CAD Suite",
    page_icon="🏛️",
    layout="wide"
)

def load_default_state():
    st.session_state.rooms_df = pd.DataFrame([
        {"Floor": 0, "Room Name": "Living / Dining", "X (mm)": 0, "Y (mm)": 0, "Width X (mm)": 6500, "Length Y (mm)": 5000},
        {"Floor": 0, "Room Name": "Kitchen", "X (mm)": 0, "Y (mm)": 5000, "Width X (mm)": 4000, "Length Y (mm)": 3000},
        {"Floor": 0, "Room Name": "Guest Bath / Laundry", "X (mm)": 4000, "Y (mm)": 5000, "Width X (mm)": 2500, "Length Y (mm)": 3000},
        {"Floor": 0, "Room Name": "Staircase & Foyer", "X (mm)": 6500, "Y (mm)": 5000, "Width X (mm)": 2500, "Length Y (mm)": 3000},
        {"Floor": 0, "Room Name": "Guest Bedroom", "X (mm)": 6500, "Y (mm)": 0, "Width X (mm)": 5500, "Length Y (mm)": 5000},
        {"Floor": 1, "Room Name": "Master Suite", "X (mm)": 0, "Y (mm)": 0, "Width X (mm)": 6500, "Length Y (mm)": 5000},
        {"Floor": 1, "Room Name": "Master Ensuite & WIR", "X (mm)": 0, "Y (mm)": 5000, "Width X (mm)": 4000, "Length Y (mm)": 3000},
        {"Floor": 1, "Room Name": "Upper Lounge", "X (mm)": 4000, "Y (mm)": 5000, "Width X (mm)": 5000, "Length Y (mm)": 3000},
        {"Floor": 1, "Room Name": "Bedroom 3", "X (mm)": 6500, "Y (mm)": 0, "Width X (mm)": 5500, "Length Y (mm)": 5000},
        {"Floor": 2, "Room Name": "Penthouse Studio", "X (mm)": 0, "Y (mm)": 0, "Width X (mm)": 8000, "Length Y (mm)": 6000},
        {"Floor": 2, "Room Name": "Sky Bathroom", "X (mm)": 8000, "Y (mm)": 0, "Width X (mm)": 4000, "Length Y (mm)": 6000},
    ])
    st.session_state.openings_df = pd.DataFrame([
        {"Floor": 0, "Type": "Entry Door", "Wall": "South", "Offset X/Y (mm)": 2200, "Width (mm)": 1200, "Height (mm)": 2400},
        {"Floor": 0, "Type": "Sliding Door", "Wall": "South", "Offset X/Y (mm)": 4200, "Width (mm)": 3000, "Height (mm)": 2400},
        {"Floor": 0, "Type": "Window", "Wall": "North", "Offset X/Y (mm)": 1500, "Width (mm)": 1800, "Height (mm)": 1200},
        {"Floor": 0, "Type": "Window", "Wall": "North", "Offset X/Y (mm)": 4800, "Width (mm)": 900, "Height (mm)": 900},
        {"Floor": 0, "Type": "Window", "Wall": "East", "Offset X/Y (mm)": 1800, "Width (mm)": 2000, "Height (mm)": 1400},
        {"Floor": 1, "Type": "Sliding Door", "Wall": "South", "Offset X/Y (mm)": 2000, "Width (mm)": 3000, "Height (mm)": 2400},
        {"Floor": 1, "Type": "Window", "Wall": "South", "Offset X/Y (mm)": 8000, "Width (mm)": 2400, "Height (mm)": 1500},
        {"Floor": 1, "Type": "Window", "Wall": "North", "Offset X/Y (mm)": 1500, "Width (mm)": 1200, "Height (mm)": 1000},
        {"Floor": 1, "Type": "Window", "Wall": "East", "Offset X/Y (mm)": 1800, "Width (mm)": 2000, "Height (mm)": 1400},
        {"Floor": 2, "Type": "Sliding Door", "Wall": "South", "Offset X/Y (mm)": 3000, "Width (mm)": 3600, "Height (mm)": 2400},
    ])

def ensure_valid_schema():
    if "rooms_df" not in st.session_state or not isinstance(st.session_state.rooms_df, pd.DataFrame):
        load_default_state()
        return
    if "openings_df" not in st.session_state or not isinstance(st.session_state.openings_df, pd.DataFrame):
        load_default_state()
        return
    if list(st.session_state.rooms_df.columns) != REQUIRED_ROOM_COLS or list(st.session_state.openings_df.columns) != REQUIRED_OPENING_COLS:
        load_default_state()

ensure_valid_schema()

st.title("🏛️ ASK-Design: Multi-Story Architectural CAD & BIM Suite")
st.caption(f"Multi-story buildings, L/U-shaped wings, modern parapet & tropical roofs, 2D fixture symbols, 3D glass glazing, multi-sheet PDFs & .DXF CAD. | **{COPYRIGHT_NOTICE}**")

# ---------------------------------------------------------
# SIDEBAR: ARCHITECTURAL STYLE, STORIES, WINGS & SAVE/LOAD
# ---------------------------------------------------------
with st.sidebar:
    st.header("1. Project Metadata")
    project_name = st.text_input("Project Title", "TROPICAL MODERN VILLA - LOT 14")
    client_name = st.text_input("Client / Site", "Denarau / Nadi, Fiji")
    drawing_prefix = st.text_input("Sheet Series Prefix", "A-10")

    st.header("2. Stories & Architectural Style")
    num_stories = st.radio("Number of Stories", [1, 2, 3], index=1, horizontal=True)
    arch_style = st.selectbox("Architectural Style", [
        "Modern Flat Parapet (Cantilevered)",
        "Tropical Pavilion (Hip Roof)",
        "Contemporary Gable",
        "Skillion (Mono-Pitch)"
    ])
    exterior_finish = st.selectbox("Exterior Wall Finish", [
        "Rendered White Concrete (#f4f6f7)",
        "Warm Cedar Timber (#c89d7c)",
        "Charcoal Architectural Cladding (#4a5568)",
        "Coastal Sand Stucco (#e8dec8)"
    ])
    wall_hex = exterior_finish.split("(")[1].replace(")", "")

    st.header("3. Main Building Footprint (mm)")
    L = float(st.number_input("Main Wing Length X (mm)", min_value=5000, max_value=30000, value=12000, step=500))
    W = float(st.number_input("Main Wing Width Y (mm)", min_value=5000, max_value=24000, value=8000, step=500))
    H = float(st.number_input("Floor-to-Ceiling Height (mm)", min_value=2400, max_value=4200, value=2900, step=100))
    foundation_elev = float(st.slider("Foundation / Stump Elevation (mm)", 150, 1500, 300, step=150))
    ew = float(st.selectbox("Exterior Wall Thickness (mm)", [150, 200, 250], index=1))
    iw = float(st.selectbox("Interior Wall Thickness (mm)", [100, 120, 150], index=0))

    st.header("4. L-Shape / U-Shape Wings & Decks")
    footprint_shape = st.selectbox("Building Footprint Shape", ["Rectangular", "L-Shape (East Wing)", "U-Shape (East & West Wings)"])

    wing_e_w, wing_e_l = 0.0, 0.0
    wing_w_w, wing_w_l = 0.0, 0.0
    if "L-Shape" in footprint_shape or "U-Shape" in footprint_shape:
        wing_e_w = float(st.slider("East Wing Width X (mm)", 3000, 8000, 4500, step=500))
        wing_e_l = float(st.slider("East Wing Projection South Y (mm)", 3000, 10000, 5000, step=500))
    if "U-Shape" in footprint_shape:
        wing_w_w = float(st.slider("West Wing Width X (mm)", 3000, 8000, 4500, step=500))
        wing_w_l = float(st.slider("West Wing Projection South Y (mm)", 3000, 10000, 5000, step=500))

    has_verandah = st.checkbox("Ground Verandah / Pool Deck (South)", value=True)
    verandah_depth = float(st.slider("Ground Deck Depth (mm)", 1500, 4500, 2500, step=250)) if has_verandah else 0.0

    has_balcony = st.checkbox("Upper Floor Cantilevered Balcony", value=(num_stories > 1)) if num_stories > 1 else False
    balcony_depth = float(st.slider("Upper Balcony Depth (mm)", 1200, 3000, 1800, step=200)) if has_balcony else 0.0

    st.header("5. Roof & Structural Specs")
    roof_pitch_deg = st.slider("Roof Pitch (Degrees)", 2, 35, 5 if "Flat" in arch_style else 22, step=1)
    eave_overhang_mm = st.slider("Eave / Parapet Overhang (mm)", 200, 1200, 600, step=100)
    stud_spacing_mm = st.selectbox("Wall Stud / Column Spacing (mm)", [400, 600], index=0)

    st.header("6. Save / Load Design (.JSON)")
    design_payload = {
        "project_name": project_name, "client_name": client_name,
        "num_stories": num_stories, "arch_style": arch_style,
        "L": L, "W": W, "H": H, "ew": ew, "iw": iw,
        "footprint_shape": footprint_shape,
        "rooms": st.session_state.rooms_df.to_dict(orient="records"),
        "openings": st.session_state.openings_df.to_dict(orient="records")
    }
    st.download_button(
        "💾 Save Full Design (.JSON)",
        data=json.dumps(design_payload, indent=2),
        file_name=f"{drawing_prefix}1_Full_Design.json",
        mime="application/json"
    )
    uploaded_json = st.file_uploader("📂 Load Design (.JSON)", type=["json"])
    if uploaded_json is not None:
        try:
            loaded = json.load(uploaded_json)
            df_r = pd.DataFrame(loaded.get("rooms", []))
            df_o = pd.DataFrame(loaded.get("openings", []))
            if set(REQUIRED_ROOM_COLS).issubset(df_r.columns) and set(REQUIRED_OPENING_COLS).issubset(df_o.columns):
                st.session_state.rooms_df = df_r[REQUIRED_ROOM_COLS]
                st.session_state.openings_df = df_o[REQUIRED_OPENING_COLS]
                st.success("Loaded multi-story design!")
            else:
                st.error("Uploaded file is from an older schema version.")
        except Exception as e:
            st.error(f"Could not read JSON file: {e}")

    if st.button("🔄 Reset Default Villa"):
        load_default_state()
        st.rerun()

    st.divider()
    st.caption(COPYRIGHT_NOTICE)

# ---------------------------------------------------------
# SAFE DATA SANITIZATION FOR LIVE EDITING
# ---------------------------------------------------------
def sanitize_rooms(df, max_stories):
    safe = df.copy()
    for col in REQUIRED_ROOM_COLS:
        if col not in safe.columns:
            safe[col] = 0 if col != "Room Name" else "Room"
    safe["Floor"] = pd.to_numeric(safe["Floor"], errors="coerce").fillna(0).astype(int)
    safe["Room Name"] = safe["Room Name"].fillna("New Room").astype(str)
    for num_col in ["X (mm)", "Y (mm)", "Width X (mm)", "Length Y (mm)"]:
        safe[num_col] = pd.to_numeric(safe[num_col], errors="coerce").fillna(0.0)
    safe = safe[(safe["Floor"] >= 0) & (safe["Floor"] < max_stories)]
    safe = safe[(safe["Width X (mm)"] > 0) & (safe["Length Y (mm)"] > 0)]
    return safe

def sanitize_openings(df, max_stories):
    safe = df.copy()
    for col in REQUIRED_OPENING_COLS:
        if col not in safe.columns:
            safe[col] = 0
    safe["Floor"] = pd.to_numeric(safe["Floor"], errors="coerce").fillna(0).astype(int)
    safe["Type"] = safe["Type"].fillna("Window").astype(str)
    safe["Wall"] = safe["Wall"].fillna("South").astype(str)
    for num_col in ["Offset X/Y (mm)", "Width (mm)", "Height (mm)"]:
        safe[num_col] = pd.to_numeric(safe[num_col], errors="coerce").fillna(0.0)
    safe = safe[(safe["Floor"] >= 0) & (safe["Floor"] < max_stories)]
    safe = safe[safe["Width (mm)"] > 0]
    return safe

# ---------------------------------------------------------
# 2D ARCHITECTURAL FIXTURE SYMBOL GENERATOR
# ---------------------------------------------------------
def draw_architectural_fixtures(ax, room_name, rx, ry, rw, rl):
    name_l = str(room_name).lower()
    cx, cy = rx + rw / 2.0, ry + rl / 2.0

    if "bed" in name_l or "master" in name_l or "studio" in name_l:
        bw, bl = min(1800, rw * 0.55), min(2100, rl * 0.55)
        bx, by = cx - bw / 2.0, ry + rl - bl - 250
        ax.add_patch(patches.Rectangle((bx, by), bw, bl, facecolor="#ebf5fb", edgecolor="#5d6d7e", linewidth=0.7, zorder=2))
        ax.add_patch(patches.Rectangle((bx + 150, by + bl - 450), bw/2 - 200, 320, facecolor="white", edgecolor="#5d6d7e", linewidth=0.6, zorder=3))
        ax.add_patch(patches.Rectangle((bx + bw/2 + 50, by + bl - 450), bw/2 - 200, 320, facecolor="white", edgecolor="#5d6d7e", linewidth=0.6, zorder=3))

    elif "bath" in name_l or "ensuite" in name_l or "wc" in name_l:
        sw = min(1000, rw * 0.45)
        ax.add_patch(patches.Rectangle((rx + 150, ry + rl - sw - 150), sw, sw, facecolor="#eaf2f8", edgecolor="#5d6d7e", linewidth=0.7, zorder=2))
        ax.plot([rx + 150, rx + 150 + sw], [ry + rl - sw - 150, ry + rl - 150], color="#85929e", linewidth=0.5, zorder=2)
        ax.add_patch(patches.Rectangle((rx + rw - 650, ry + rl - 500), 450, 220, facecolor="white", edgecolor="#5d6d7e", linewidth=0.6, zorder=2))
        ax.add_patch(patches.Ellipse((rx + rw - 425, ry + rl - 700), 380, 480, facecolor="white", edgecolor="#5d6d7e", linewidth=0.6, zorder=2))
        ax.add_patch(patches.Rectangle((rx + 150, ry + 150), min(1100, rw * 0.5), 500, facecolor="white", edgecolor="#5d6d7e", linewidth=0.6, zorder=2))

    elif "kitchen" in name_l:
        cd = 650
        ax.add_patch(patches.Rectangle((rx + 150, ry + rl - cd - 150), rw - 300, cd, facecolor="#fef9e7", edgecolor="#5d6d7e", linewidth=0.7, zorder=2))
        ax.add_patch(patches.Rectangle((rx + 500, ry + rl - cd - 50), 750, 450, facecolor="white", edgecolor="#5d6d7e", linewidth=0.6, zorder=3))
        ax.add_patch(patches.Rectangle((rx + rw - 1300, ry + rl - cd - 50), 650, 480, facecolor="#e5e7e9", edgecolor="#5d6d7e", linewidth=0.6, zorder=3))

    elif "stair" in name_l:
        st_w = min(1100, rw * 0.48)
        st_l = min(2600, rl * 0.85)
        sx, sy = rx + 200, ry + 200
        ax.add_patch(patches.Rectangle((sx, sy), st_w, st_l, facecolor="#f8f9f9", edgecolor="black", linewidth=0.8, zorder=2))
        num_treads = 11
        for t in range(1, num_treads):
            ty = sy + t * (st_l / num_treads)
            ax.plot([sx, sx + st_w], [ty, ty], color="black", linewidth=0.6, zorder=3)
        ax.annotate("", xy=(sx + st_w/2, sy + st_l - 150), xytext=(sx + st_w/2, sy + 150),
                    arrowprops=dict(arrowstyle="->", lw=1.0, color="black"), zorder=4)

# ---------------------------------------------------------
# 2D FLOOR PLAN RENDERER (PER FLOOR)
# ---------------------------------------------------------
def draw_floor_plan_on_axes(ax_plan, floor_idx, rooms_all, openings_all):
    ax_plan.set_aspect("equal")
    ax_plan.axis("off")

    floor_rooms = rooms_all[rooms_all["Floor"] == floor_idx]
    floor_openings = openings_all[openings_all["Floor"] == floor_idx]

    if floor_idx == 0 and has_verandah:
        ax_plan.add_patch(patches.Rectangle((0, -verandah_depth), L, verandah_depth, facecolor="#f8f9f9", edgecolor="black", linestyle="--", linewidth=1.0))
        ax_plan.text(L / 2.0, -verandah_depth / 2.0, f"GROUND DECK / VERANDAH ({(L * verandah_depth)/1e6:.1f} m²)", ha="center", va="center", fontsize=7, family="monospace")
    elif floor_idx > 0 and has_balcony:
        ax_plan.add_patch(patches.Rectangle((0, -balcony_depth), L, balcony_depth, facecolor="#ebf5fb", edgecolor="black", linestyle="--", linewidth=1.0))
        ax_plan.text(L / 2.0, -balcony_depth / 2.0, f"CANTILEVERED BALCONY ({(L * balcony_depth)/1e6:.1f} m²)", ha="center", va="center", fontsize=7, family="monospace")

    if wing_e_w > 0 and wing_e_l > 0:
        ax_plan.add_patch(patches.Rectangle((L - wing_e_w, -wing_e_l), wing_e_w, wing_e_l, facecolor="#d5dbdb", edgecolor="black", linewidth=1.4))
        ax_plan.add_patch(patches.Rectangle((L - wing_e_w + ew, -wing_e_l + ew), wing_e_w - 2*ew, wing_e_l - ew, facecolor="white", edgecolor="black", linewidth=1.0))
        ax_plan.text(L - wing_e_w/2.0, -wing_e_l/2.0, f"EAST WING\n{(wing_e_w * wing_e_l)/1e6:.1f} m²", ha="center", va="center", fontsize=7.5, fontweight="bold", family="monospace")

    if wing_w_w > 0 and wing_w_l > 0:
        ax_plan.add_patch(patches.Rectangle((0, -wing_w_l), wing_w_w, wing_w_l, facecolor="#d5dbdb", edgecolor="black", linewidth=1.4))
        ax_plan.add_patch(patches.Rectangle((ew, -wing_w_l + ew), wing_w_w - 2*ew, wing_w_l - ew, facecolor="white", edgecolor="black", linewidth=1.0))
        ax_plan.text(wing_w_w/2.0, -wing_w_l/2.0, f"WEST WING\n{(wing_w_w * wing_w_l)/1e6:.1f} m²", ha="center", va="center", fontsize=7.5, fontweight="bold", family="monospace")

    ax_plan.add_patch(patches.Rectangle((0, 0), L, W, facecolor="#d5dbdb", edgecolor="black", linewidth=1.5))
    ax_plan.add_patch(patches.Rectangle((ew, ew), L - 2*ew, W - 2*ew, facecolor="white", edgecolor="black", linewidth=1.2))

    for _, r in floor_rooms.iterrows():
        rx, ry, rw, rl = float(r["X (mm)"]), float(r["Y (mm)"]), float(r["Width X (mm)"]), float(r["Length Y (mm)"])
        if rx > 0 and rx < L:
            ax_plan.add_patch(patches.Rectangle((rx - iw/2, max(ew, ry)), iw, max(0, min(W - ew, ry + rl) - max(ew, ry)), facecolor="#d5dbdb", edgecolor="black", linewidth=1.0))
        if ry > 0 and ry < W:
            ax_plan.add_patch(patches.Rectangle((max(ew, rx), ry - iw/2), max(0, min(L - ew, rx + rw) - max(ew, rx)), iw, facecolor="#d5dbdb", edgecolor="black", linewidth=1.0))

        draw_architectural_fixtures(ax_plan, r["Room Name"], rx, ry, rw, rl)
        area_m2 = (rw * rl) / 1e6
        ax_plan.text(rx + rw/2.0, ry + rl*0.35, f"{str(r['Room Name']).upper()}\n{area_m2:.1f} m²", ha="center", va="center", fontsize=7, fontweight="bold", family="monospace",
                     bbox=dict(boxstyle="round,pad=0.15", facecolor="white", alpha=0.75, edgecolor="none"), zorder=5)

    for _, op in floor_openings.iterrows():
        otype, wall = str(op["Type"]), str(op["Wall"])
        off, ow = float(op["Offset X/Y (mm)"]), float(op["Width (mm)"])
        if wall == "South":
            ax_plan.add_patch(patches.Rectangle((off, -10), ow, ew + 20, facecolor="white", edgecolor="black" if otype=="Window" else "none", linewidth=0.9, zorder=4))
            if "Door" in otype:
                ax_plan.plot([off, off], [ew, ew + min(ow, 1000)], color="black", linewidth=1.1, zorder=5)
                ax_plan.add_patch(patches.Arc((off, ew), min(ow, 1000)*2, min(ow, 1000)*2, theta1=0, theta2=90, linestyle="--", linewidth=0.7, zorder=5))
            else:
                ax_plan.plot([off, off + ow], [ew/2, ew/2], color="black", linewidth=0.8, zorder=5)
        elif wall == "North":
            ax_plan.add_patch(patches.Rectangle((off, W - ew - 10), ow, ew + 20, facecolor="white", edgecolor="black", linewidth=0.9, zorder=4))
            ax_plan.plot([off, off + ow], [W - ew/2, W - ew/2], color="black", linewidth=0.8, zorder=5)
        elif wall == "East":
            ax_plan.add_patch(patches.Rectangle((L - ew - 10, off), ew + 20, ow, facecolor="white", edgecolor="black", linewidth=0.9, zorder=4))
            ax_plan.plot([L - ew/2, L - ew/2], [off, off + ow], color="black", linewidth=0.8, zorder=5)
        elif wall == "West":
            ax_plan.add_patch(patches.Rectangle((-10, off), ew + 20, ow, facecolor="white", edgecolor="black", linewidth=0.9, zorder=4))
            ax_plan.plot([ew/2, ew/2], [off, off + ow], color="black", linewidth=0.8, zorder=5)

    max_south_ext = max(verandah_depth if floor_idx == 0 else balcony_depth, wing_e_l, wing_w_l)
    dim_y = -max_south_ext - 850
    ax_plan.plot([0, L], [dim_y, dim_y], color="black", linewidth=0.8)
    ax_plan.plot([0, 0], [dim_y - 200, dim_y + 200], color="black", linewidth=0.8)
    ax_plan.plot([L, L], [dim_y - 200, dim_y + 200], color="black", linewidth=0.8)
    ax_plan.text(L / 2.0, dim_y + 150, f"MAIN LENGTH: {int(L)} mm", ha="center", fontsize=8, fontweight="bold", family="monospace")

    dim_x = -850
    ax_plan.plot([dim_x, dim_x], [0, W], color="black", linewidth=0.8)
    ax_plan.plot([dim_x - 200, dim_x + 200], [0, 0], color="black", linewidth=0.8)
    ax_plan.plot([dim_x - 200, dim_x + 200], [W, W], color="black", linewidth=0.8)
    ax_plan.text(dim_x - 180, W / 2.0, f"WIDTH: {int(W)} mm", ha="right", va="center", rotation=90, fontsize=8, fontweight="bold", family="monospace")

    ax_plan.set_xlim(-1800, L + 1000)
    ax_plan.set_ylim(-max_south_ext - 1800, W + 1000)

# ---------------------------------------------------------
# MULTI-STORY 3D ARCHITECTURAL MODEL (WITH GLASS GLAZING)
# ---------------------------------------------------------
def build_multi_story_3d(rooms_all, openings_all):
    fig = go.Figure()

    def add_box(x0, y0, z0, x1, y1, z1, color, name, opacity=0.92):
        x = [x0, x1, x1, x0, x0, x1, x1, x0]
        y = [y0, y0, y1, y1, y0, y0, y1, y1]
        z = [z0, z0, z0, z0, z1, z1, z1, z1]
        i = [7, 0, 0, 0, 4, 4, 6, 6, 4, 0, 3, 2]
        j = [3, 4, 1, 2, 5, 6, 5, 2, 0, 1, 6, 3]
        k = [0, 7, 2, 3, 6, 7, 1, 1, 5, 5, 7, 6]
        fig.add_trace(go.Mesh3d(x=x, y=y, z=z, i=i, j=j, k=k, color=color, opacity=opacity, name=name, showscale=False))

    slab_thick = 220.0
    add_box(-150, -150 - verandah_depth, 0, L + 150, W + 150, foundation_elev, "#7f8c8d", "Foundation Slab", 1.0)

    for fl in range(num_stories):
        z_base = foundation_elev + fl * (H + slab_thick)
        z_top = z_base + H

        if fl > 0:
            south_cantilever = -balcony_depth if has_balcony else -100
            add_box(-100, south_cantilever, z_base - slab_thick, L + 100, W + 100, z_base, "#95a5a6", f"Level {fl} Floor Slab", 1.0)
            if has_balcony:
                add_box(0, -balcony_depth, z_base, L, -balcony_depth + 40, z_base + 1050, "#5dade2", "Glass Balustrade", 0.45)

        if fl == 0 and has_verandah:
            for px in np.linspace(150, L - 150, max(3, int(L // 3000) + 1)):
                add_box(px - 75, -verandah_depth + 100, z_base, px + 75, -verandah_depth + 250, z_top, "#34495e", "Verandah Column", 1.0)
            if num_stories == 1:
                add_box(-eave_overhang_mm, -verandah_depth - 200, z_top, L + eave_overhang_mm, 0, z_top + 200, "#2c3e50", "Verandah Canopy", 0.6)

        if wing_e_w > 0 and wing_e_l > 0:
            add_box(L - wing_e_w, -wing_e_l, z_base, L, 0, z_top, wall_hex, f"East Wing L{fl}", 0.88)
        if wing_w_w > 0 and wing_w_l > 0:
            add_box(0, -wing_w_l, z_base, wing_w_w, 0, z_top, wall_hex, f"West Wing L{fl}", 0.88)

        add_box(0, 0, z_base, L, ew, z_top, wall_hex, f"South Wall L{fl}", 0.82)
        add_box(0, W - ew, z_base, L, W, z_top, wall_hex, f"North Wall L{fl}", 0.82)
        add_box(0, ew, z_base, ew, W - ew, z_top, wall_hex, f"West Wall L{fl}", 0.82)
        add_box(L - ew, ew, z_base, L, W - ew, z_top, wall_hex, f"East Wall L{fl}", 0.82)

        fl_rooms = rooms_all[rooms_all["Floor"] == fl]
        for _, r in fl_rooms.iterrows():
            rx, ry, rw, rl = float(r["X (mm)"]), float(r["Y (mm)"]), float(r["Width X (mm)"]), float(r["Length Y (mm)"])
            if rx > 0 and rx < L:
                add_box(rx - iw/2, max(ew, ry), z_base, rx + iw/2, min(W - ew, ry + rl), z_top, "#d5dbdb", "Interior Partition", 0.85)
            if ry > 0 and ry < W:
                add_box(max(ew, rx), ry - iw/2, z_base, min(L - ew, rx + rw), ry + iw/2, z_top, "#d5dbdb", "Interior Partition", 0.85)

        fl_ops = openings_all[openings_all["Floor"] == fl]
        for _, op in fl_ops.iterrows():
            otype, wall = str(op["Type"]), str(op["Wall"])
            off, ow, oh = float(op["Offset X/Y (mm)"]), float(op["Width (mm)"]), float(op["Height (mm)"])
            z0_op = z_base if "Door" in otype else z_base + 900.0
            z1_op = min(z_top - 100, z0_op + oh)
            glass_col = "#1f618d" if "Door" in otype else "#5dade2"

            if wall == "South":
                add_box(off, -25, z0_op, off + ow, ew + 25, z1_op, glass_col, otype, 0.65)
            elif wall == "North":
                add_box(off, W - ew - 25, z0_op, off + ow, W + 25, z1_op, glass_col, otype, 0.65)
            elif wall == "East":
                add_box(L - ew - 25, off, z0_op, L + 25, off + ow, z1_op, glass_col, otype, 0.65)
            elif wall == "West":
                add_box(-25, off, z0_op, ew + 25, off + ow, z1_op, glass_col, otype, 0.65)

    z_roof = foundation_elev + num_stories * (H + slab_thick) - slab_thick
    ov = eave_overhang_mm
    ridge_h = (W / 2.0) * math.tan(math.radians(roof_pitch_deg))

    if "Flat Parapet" in arch_style:
        add_box(-ov, -ov - balcony_depth, z_roof, L + ov, W + ov, z_roof + 250, "#ecf0f1", "Cantilevered Roof Slab", 0.95)
        add_box(-ov, -ov - balcony_depth, z_roof + 250, L + ov, W + ov, z_roof + 650, "#34495e", "Parapet Fascia", 0.9)
    elif "Skillion" in arch_style:
        skillion_rise = W * math.tan(math.radians(roof_pitch_deg))
        rx = [-ov, L+ov, L+ov, -ov, -ov, L+ov, L+ov, -ov]
        ry = [-ov, -ov, W+ov, W+ov, -ov, -ov, W+ov, W+ov]
        rz = [z_roof, z_roof, z_roof, z_roof, z_roof + 150, z_roof + 150, z_roof + skillion_rise, z_roof + skillion_rise]
        i = [7, 0, 0, 0, 4, 4, 6, 6, 4, 0, 3, 2]
        j = [3, 4, 1, 2, 5, 6, 5, 2, 0, 1, 6, 3]
        k = [0, 7, 2, 3, 6, 7, 1, 1, 5, 5, 7, 6]
        fig.add_trace(go.Mesh3d(x=rx, y=ry, z=rz, i=i, j=j, k=k, color="#2c3e50", opacity=0.55, name="Skillion Roof"))
    else:
        rx = [-ov, L+ov, L+ov, -ov, -ov if "Gable" in arch_style else L*0.2, L+ov if "Gable" in arch_style else L*0.8]
        ry = [-ov, -ov, W+ov, W+ov, W/2.0, W/2.0]
        rz = [z_roof, z_roof, z_roof, z_roof, z_roof + ridge_h, z_roof + ridge_h]
        ri = [0, 0, 3, 3, 0, 1]
        rj = [1, 5, 2, 4, 4, 2]
        rk = [5, 4, 4, 5, 3, 5]
        fig.add_trace(go.Mesh3d(x=rx, y=ry, z=rz, i=ri, j=rj, k=rk, color="#2c3e50", opacity=0.55, name=arch_style))

    fig.update_layout(
        scene=dict(
            xaxis=dict(title="Length X (mm)", backgroundcolor="#f8f9fa"),
            yaxis=dict(title="Width Y (mm)", backgroundcolor="#f8f9fa"),
            zaxis=dict(title="Height Z (mm)", backgroundcolor="#f8f9fa"),
            aspectmode="data"
        ),
        margin=dict(l=0, r=0, t=0, b=0),
        height=520
    )
    return fig

# ---------------------------------------------------------
# SPLIT-SCREEN WORKSPACE: EDITORS ON LEFT + LIVE PREVIEW ON RIGHT
# ---------------------------------------------------------
left_editor, right_preview = st.columns([1.05, 1.15])

with left_editor:
    st.subheader("1. Floor-by-Floor Room & Opening Editor")
    st.caption("Floor `0` = Ground Floor, `1` = First Floor, `2` = Second Floor. Click `+` to add rooms or doors/windows.")

    edited_rooms = st.data_editor(
        st.session_state.rooms_df,
        num_rows="dynamic",
        use_container_width=True,
        column_config={
            "Floor": st.column_config.NumberColumn("Floor (0-2)", min_value=0, max_value=2, step=1, default=0),
        },
        key="rooms_editor"
    )
    st.session_state.rooms_df = edited_rooms

    edited_openings = st.data_editor(
        st.session_state.openings_df,
        num_rows="dynamic",
        use_container_width=True,
        column_config={
            "Floor": st.column_config.NumberColumn("Floor (0-2)", min_value=0, max_value=2, step=1, default=0),
            "Type": st.column_config.SelectboxColumn("Type", options=["Entry Door", "Sliding Door", "Window"]),
            "Wall": st.column_config.SelectboxColumn("Wall", options=["South", "North", "East", "West"]),
        },
        key="openings_editor"
    )
    st.session_state.openings_df = edited_openings

rooms_clean = sanitize_rooms(st.session_state.rooms_df, num_stories)
openings_clean = sanitize_openings(st.session_state.openings_df, num_stories)

with right_preview:
    st.subheader("2. Live Architectural Preview")
    c_mode, c_fl = st.columns([1.4, 1.0])
    with c_mode:
        view_mode = st.radio("View Mode:", ["🧊 Live 3D Building", "📐 Live 2D Floor Plan"], horizontal=True)
    with c_fl:
        floor_names = {0: "Ground Floor (Level 0)", 1: "First Floor (Level 1)", 2: "Second Floor (Level 2)"}
        selected_floor = st.selectbox("Inspect 2D Floor:", list(range(num_stories)), format_func=lambda x: floor_names[x])

    if view_mode == "🧊 Live 3D Building":
        st.plotly_chart(build_multi_story_3d(rooms_clean, openings_clean), use_container_width=True)
    else:
        fig_live, ax_live = plt.subplots(figsize=(8, 6), dpi=150)
        draw_floor_plan_on_axes(ax_live, selected_floor, rooms_clean, openings_clean)
        st.pyplot(fig_live, use_container_width=True)
        plt.close(fig_live)

# ---------------------------------------------------------
# QUANTITY & STRUCTURAL CALCULATIONS (MULTI-STORY)
# ---------------------------------------------------------
st.divider()
wing_area_m2 = ((wing_e_w * wing_e_l) + (wing_w_w * wing_w_l)) / 1e6
single_floor_m2 = (L * W) / 1e6 + wing_area_m2
total_enclosed_m2 = single_floor_m2 * num_stories
decks_m2 = ((L * verandah_depth) / 1e6 if has_verandah else 0.0) + ((L * balcony_depth) / 1e6 if has_balcony else 0.0)
total_building_m2 = total_enclosed_m2 + decks_m2

ridge_rise = (W / 2.0) * math.tan(math.radians(roof_pitch_deg))
total_height_mm = foundation_elev + num_stories * (H + 220) + (650 if "Flat Parapet" in arch_style else ridge_rise)

int_wall_mm = sum(
    (float(r["Length Y (mm)"]) if float(r["X (mm)"]) > 0 else 0.0) +
    (float(r["Width X (mm)"]) if float(r["Y (mm)"]) > 0 else 0.0)
    for _, r in rooms_clean.iterrows()
)
ext_wall_m = (2 * (L + W) + 2 * (wing_e_l + wing_w_l)) / 1000.0 * num_stories
total_wall_m = ext_wall_m + (int_wall_mm / 1000.0)

stud_count = math.ceil((total_wall_m * 1000.0) / stud_spacing_mm) + (len(rooms_clean) * 6)
concrete_m3 = round((single_floor_m2 * 0.15) + ((num_stories - 1) * single_floor_m2 * 0.18), 2)
roof_area_m2 = round(((L + 2*eave_overhang_mm)/1000.0) * ((W + 2*eave_overhang_mm)/1000.0) / math.cos(math.radians(roof_pitch_deg)) + wing_area_m2, 2)
door_count = len(openings_clean[openings_clean["Type"].isin(["Entry Door", "Sliding Door"])])
win_count = len(openings_clean[openings_clean["Type"] == "Window"])

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Stories", f"{num_stories} Floor(s)")
k2.metric("Total Enclosed Area", f"{total_enclosed_m2:.1f} m²")
k3.metric("Total incl. Decks", f"{total_building_m2:.1f} m²")
k4.metric("Overall Ridge Height", f"{int(total_height_mm)} mm")
k5.metric("Wall Studs / Columns", f"{stud_count} pcs")

tab_boq, tab_export = st.tabs(["💰 Multi-Story BOQ & FJD Cost Estimator", "📥 Export Multi-Page PDF & AutoCAD (.DXF)"])

with tab_boq:
    default_boq = pd.DataFrame([
        {"Category": "Concrete & Slabs", "Item": f"Foundation & Suspended Floor Slabs ({num_stories} Levels)", "Unit": "m³", "Quantity": concrete_m3, "Unit Rate (FJD)": 450.0},
        {"Category": "Framing", "Item": f"Structural Studs & Columns ({stud_spacing_mm}mm O.C.)", "Unit": "pcs", "Quantity": float(stud_count), "Unit Rate (FJD)": 32.0},
        {"Category": "Envelope", "Item": f"Exterior Cladding / Finish ({exterior_finish.split(' (')[0]})", "Unit": "m²", "Quantity": round(ext_wall_m * (H/1000.0), 1), "Unit Rate (FJD)": 75.0},
        {"Category": "Roofing", "Item": f"Cyclone-Rated Roof System ({arch_style})", "Unit": "m²", "Quantity": roof_area_m2, "Unit Rate (FJD)": 68.0},
        {"Category": "Glazing & Doors", "Item": "Architectural Glass Sliding & Entry Doors", "Unit": "set", "Quantity": float(door_count), "Unit Rate (FJD)": 1250.0},
        {"Category": "Glazing & Doors", "Item": "Aluminum Architectural Windows", "Unit": "set", "Quantity": float(win_count), "Unit Rate (FJD)": 680.0},
        {"Category": "Interior", "Item": "Interior Doors, Hardware & Finishes", "Unit": "room", "Quantity": float(len(rooms_clean)), "Unit Rate (FJD)": 1400.0},
    ])
    edited_boq = st.data_editor(default_boq, use_container_width=True, hide_index=True)
    edited_boq["Total Cost (FJD)"] = edited_boq["Quantity"] * edited_boq["Unit Rate (FJD)"]
    grand_total_fjd = edited_boq["Total Cost (FJD)"].sum()
    st.metric("Estimated Construction Shell Cost (FJD)", f"${grand_total_fjd:,.2f} FJD")

# ---------------------------------------------------------
# MULTI-PAGE A3 VECTOR PDF GENERATOR (1 SHEET PER FLOOR)
# ---------------------------------------------------------
def build_multipage_pdf():
    pdf_buffer = io.BytesIO()
    with PdfPages(pdf_buffer) as pdf:
        for fl in range(num_stories):
            fig = plt.figure(figsize=(16.54, 11.69), dpi=300)
            fig.patch.set_facecolor("white")

            border_ax = fig.add_axes([0.02, 0.02, 0.96, 0.96])
            border_ax.set_xlim(0, 100)
            border_ax.set_ylim(0, 100)
            border_ax.axis("off")
            border_ax.add_patch(patches.Rectangle((0, 0), 100, 100, fill=False, edgecolor="black", linewidth=2.0))
            border_ax.add_patch(patches.Rectangle((0.6, 0.8), 98.8, 98.4, fill=False, edgecolor="black", linewidth=0.8))

            sheet_code = f"{drawing_prefix}{fl + 1}"
            border_ax.add_patch(patches.Rectangle((70, 0.8), 29.4, 19.5, fill=False, edgecolor="black", linewidth=1.2))
            border_ax.plot([70, 99.4], [15.5, 15.5], color="black", linewidth=0.8)
            border_ax.plot([70, 99.4], [10.8, 10.8], color="black", linewidth=0.8)
            border_ax.plot([70, 99.4], [5.5, 5.5], color="black", linewidth=0.8)
            border_ax.plot([88, 88], [5.5, 10.8], color="black", linewidth=0.8)

            border_ax.text(71, 17.0, f"PROJECT: {project_name}", fontsize=9, fontweight="bold", family="monospace")
            border_ax.text(71, 12.4, f"LEVEL: {floor_names[fl].upper()}", fontsize=8, fontweight="bold", family="monospace")
            border_ax.text(71, 7.4, f"DATE: {datetime.date.today().isoformat()}", fontsize=7.5, family="monospace")
            border_ax.text(89, 7.4, f"DWG: {sheet_code}", fontsize=10, fontweight="bold", family="monospace")
            border_ax.text(71, 2.3, COPYRIGHT_NOTICE, fontsize=7.5, fontweight="bold", family="monospace")

            ax_plan = fig.add_axes([0.06, 0.24, 0.56, 0.69])
            ax_plan.set_title(f"1. {floor_names[fl].upper()} PLAN (DIMENSIONS IN MM)", fontsize=11, fontweight="bold", family="monospace", pad=12)
            draw_floor_plan_on_axes(ax_plan, fl, rooms_clean, openings_clean)

            ax_elev = fig.add_axes([0.65, 0.56, 0.31, 0.35])
            ax_elev.set_aspect("equal")
            ax_elev.axis("off")
            ax_elev.set_title("2. SOUTH ELEVATION (ALL LEVELS)", fontsize=10, fontweight="bold", family="monospace", pad=10)
            ax_elev.plot([-1000, L + 1000], [0, 0], color="black", linewidth=1.8)
            for s in range(num_stories):
                zb = foundation_elev + s * (H + 220)
                ax_elev.add_patch(patches.Rectangle((0, zb), L, H, facecolor="#f4f6f7", edgecolor="black", linewidth=1.1))
            z_top_e = foundation_elev + num_stories * (H + 220) - 220
            ax_elev.add_patch(patches.Rectangle((-eave_overhang_mm, z_top_e), L + 2*eave_overhang_mm, 300 if "Flat" in arch_style else ridge_rise, facecolor="#d5dbdb", edgecolor="black", linewidth=1.2))
            ax_elev.text(L / 2.0, -700, f"MAX HEIGHT: {int(total_height_mm)} mm | {arch_style.upper()}", ha="center", fontsize=7, family="monospace")
            ax_elev.set_xlim(-1200, L + 1200)
            ax_elev.set_ylim(-1200, total_height_mm + 1000)

            ax_notes = fig.add_axes([0.65, 0.23, 0.31, 0.30])
            ax_notes.axis("off")
            notes_text = (
                "3. MULTI-STORY SPECIFICATIONS\n"
                "-----------------------------------------\n"
                f"• STORIES          : {num_stories} Level(s)\n"
                f"• ENCLOSED AREA    : {total_enclosed_m2:.2f} m²\n"
                f"• FOOTPRINT SHAPE  : {footprint_shape}\n"
                f"• ARCH. STYLE      : {arch_style}\n"
                f"• WALL FRAMING     : {ew}mm Ext / {iw}mm Int\n"
                f"• EST. SHELL COST  : ${grand_total_fjd:,.2f} FJD\n"
                "-----------------------------------------\n"
                "VERIFY ALL DIMENSIONS ON SITE PRIOR TO\n"
                "CONSTRUCTION. DO NOT SCALE FROM PRINT."
            )
            ax_notes.text(0.0, 0.98, notes_text, va="top", ha="left", fontsize=8, family="monospace", linespacing=1.45)

            pdf.savefig(fig)
            plt.close(fig)

    pdf_buffer.seek(0)
    return pdf_buffer

# ---------------------------------------------------------
# MULTI-FLOOR AUTOCAD .DXF EXPORTER
# ---------------------------------------------------------
def build_dxf_file():
    doc = ezdxf.new("R2010")
    doc.header["$LASTSAVEDBY"] = "Sandeep.V.Kumar"
    msp = doc.modelspace()

    for fl in range(num_stories):
        x_offset = fl * (L + 4000)
        layer_w = f"FLOOR_{fl}_WALLS"
        layer_t = f"FLOOR_{fl}_TEXT"
        doc.layers.add(layer_w, color=fl + 1)
        doc.layers.add(layer_t, color=7)

        msp.add_lwpolyline([(x_offset, 0), (x_offset + L, 0), (x_offset + L, W), (x_offset, W), (x_offset, 0)], dxfattribs={"layer": layer_w})
        msp.add_lwpolyline([(x_offset + ew, ew), (x_offset + L - ew, ew), (x_offset + L - ew, W - ew), (x_offset + ew, W - ew), (x_offset + ew, ew)], dxfattribs={"layer": layer_w})
        msp.add_text(f"LEVEL {fl} PLAN", dxfattribs={"layer": layer_t, "height": 350}).set_placement((x_offset, W + 500))

        fl_rooms = rooms_clean[rooms_clean["Floor"] == fl]
        for _, r in fl_rooms.iterrows():
            rx, ry, rw, rl = float(r["X (mm)"]), float(r["Y (mm)"]), float(r["Width X (mm)"]), float(r["Length Y (mm)"])
            if rx > 0 and rx < L:
                msp.add_lwpolyline([(x_offset + rx - iw/2, max(ew, ry)), (x_offset + rx + iw/2, max(ew, ry)), (x_offset + rx + iw/2, min(W - ew, ry + rl)), (x_offset + rx - iw/2, min(W - ew, ry + rl)), (x_offset + rx - iw/2, max(ew, ry))], dxfattribs={"layer": layer_w})
            if ry > 0 and ry < W:
                msp.add_lwpolyline([(x_offset + max(ew, rx), ry - iw/2), (x_offset + min(L - ew, rx + rw), ry - iw/2), (x_offset + min(L - ew, rx + rw), ry + iw/2), (x_offset + max(ew, rx), ry + iw/2), (x_offset + max(ew, rx), ry - iw/2)], dxfattribs={"layer": layer_w})
            msp.add_text(f"{r['Room Name']} ({(rw*rl)/1e6:.1f} m2)", dxfattribs={"layer": layer_t, "height": 220}).set_placement((x_offset + rx + rw/2.0, ry + rl/2.0))

    msp.add_text(COPYRIGHT_NOTICE, dxfattribs={"layer": "FLOOR_0_TEXT", "height": 220}).set_placement((0, -1500))
    text_stream = io.StringIO()
    doc.write(text_stream)
    return text_stream.getvalue().encode("utf-8")

with tab_export:
    c1, c2 = st.columns(2)
    with c1:
        st.download_button(
            f"📄 Download {num_stories}-Sheet Vector Blueprint Set (.PDF)",
            data=build_multipage_pdf(),
            file_name=f"{drawing_prefix}1_{project_name.replace(' ', '_')}.pdf",
            mime="application/pdf"
        )
    with c2:
        st.download_button(
            "📐 Download Multi-Floor AutoCAD File (.DXF)",
            data=build_dxf_file(),
            file_name=f"{drawing_prefix}1_{project_name.replace(' ', '_')}.dxf",
            mime="application/dxf"
        )

st.divider()
st.markdown(f"<div style='text-align: center; color: gray; font-size: 0.85em;'>{COPYRIGHT_NOTICE}</div>", unsafe_allow_html=True)
