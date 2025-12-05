#final code
#check



import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import sys

# --------------------------------------------------------
# USER SETTINGS
# --------------------------------------------------------
input_excel = "Input_data_crosssection.xlsx"
output_excel = "Output_cross_sections_interpolated_new.xlsx"
interval = 1.0       # interpolation spacing
elev_tolerance = 1.0  # allowable deviation within triplets (Light filtering)
# --------------------------------------------------------

df = pd.read_excel(input_excel)

# ----- helper -----
def between(a, b, c):
    """Return True if b lies between a and c (inclusive)."""
    lo, hi = min(a, c), max(a, c)
    return lo - 1e-9 <= b <= hi + 1e-9

errors = []
sections = []

num_cols = len(df.columns)
if num_cols % 2 != 0:
    raise ValueError("Input Excel must have EVEN number of columns (Chainage, Elevation pairs).")

# --------------------------------------------------------
# MAIN LOOP – READ COLUMN PAIRS
# --------------------------------------------------------
for i in range(0, num_cols, 2):

    ch_col = df.columns[i]
    el_col = df.columns[i + 1]

    data = df[[ch_col, el_col]].dropna()
    data[ch_col] = pd.to_numeric(data[ch_col], errors="coerce")
    data[el_col] = pd.to_numeric(data[el_col], errors="coerce")
    data = data.dropna().reset_index(drop=True)

    if len(data) < 2:
        errors.append((ch_col, "Not enough valid points (need ≥ 2)."))
        continue

    ch_arr = data[ch_col].to_numpy(float)
    el_arr = data[el_col].to_numpy(float)

    # --------------------------------------------------------
    # CHECK 1 : Chainage strict monotonic consistency
    # --------------------------------------------------------
    for j in range(1, len(ch_arr) - 1):
        a, b, c = ch_arr[j - 1], ch_arr[j], ch_arr[j + 1]
        if not between(a, b, c):
            errors.append(
                (ch_col, f"Chainage triplet error at index {j}: {a}, {b}, {c}")
            )

    # --------------------------------------------------------
    # CHECK 2 : Elevation light-blunder detection
    # --------------------------------------------------------
    for j in range(1, len(el_arr) - 1):
        a, b, c = el_arr[j - 1], el_arr[j], el_arr[j + 1]

        # CASE A — clear blunder: sign flip or extreme jump
        if abs(b - a) > elev_tolerance * 20 or abs(b - c) > elev_tolerance * 20:
            errors.append(
                (ch_col, f"Elevation possible-blunder at index {j}: {a}, {b}, {c}")
            )
            continue

        # CASE B — sign reversal at mid-point (not normal)
        if np.sign(b - a) != np.sign(c - b) and abs(b - a) > elev_tolerance and abs(c - b) > elev_tolerance:
            errors.append(
                (ch_col, f"Elevation possible-blunder at index {j}: {a}, {b}, {c}")
            )
            continue

        # CASE C — mid-point far outside expected ridge/valley limits (> ±1 m)
        lo = min(a, c)
        hi = max(a, c)
        if not (lo - elev_tolerance <= b <= hi + elev_tolerance):
            errors.append(
                (ch_col, f"Elevation possible-blunder at index {j}: {a}, {b}, {c}")
            )
            continue

    # store sorted arrays for later interpolation
    sort_idx = np.argsort(ch_arr)
    sections.append((ch_col, el_col, ch_arr[sort_idx], el_arr[sort_idx]))

# --------------------------------------------------------
# STOP IF ANY ERRORS FOUND
# --------------------------------------------------------
if errors:
    print("\n⚠ ERRORS FOUND — PLEASE CORRECT THE INPUT DATA:\n")
    for sec, msg in errors:
        print(f"[{sec}] {msg}")
    sys.exit(1)

# ============================================================
# 6️⃣  PERFORM INTERPOLATION & MERGE WITH ORIGINAL DATA
# ============================================================
result_dfs = []
plt.figure(figsize=(10, 6))

for ch_col, el_col, chainage, elevation in sections:

    min_ch = chainage.min()
    max_ch = chainage.max()

    # 1. Generate Interpolated Points
    new_chainage = np.arange(min_ch, max_ch + interval, interval)
    new_elevation = np.interp(new_chainage, chainage, elevation)

    interp_df = pd.DataFrame({
        "Chainage": new_chainage,
        "Elevation": np.round(new_elevation, 3)
    })

    # 2. Create DataFrame for Original Points
    original_df = pd.DataFrame({
        "Chainage": chainage,
        "Elevation": np.round(elevation, 3)
    })

    # 3. Merge, Drop Duplicates (Prioritizing Original), and Sort
    # Concatenate original data first, then interpolated data.
    # drop_duplicates(keep='first') keeps the first row if Chainages match exactly,
    # ensuring the original point's elevation is used over the interpolated one.
    merged_df = pd.concat([original_df, interp_df], ignore_index=True)
    merged_df = merged_df.drop_duplicates(subset=["Chainage"], keep='first')

    # Sort the combined data by Chainage
    merged_df = merged_df.sort_values(by="Chainage").reset_index(drop=True)

    # 4. Final Formatting (using _Interp column names to maintain downstream compatibility)
    final_df = pd.DataFrame({
        f"{ch_col}_Interp": merged_df["Chainage"],
        f"{el_col}_Interp": merged_df["Elevation"]
    })

    result_dfs.append(final_df)

    # Plot the combined data
    plot_chainage = final_df[f"{ch_col}_Interp"].to_numpy()
    plot_elevation = final_df[f"{el_col}_Interp"].to_numpy()

    plt.plot(plot_chainage, plot_elevation, label=ch_col.replace("_Chainage", ""))

# Merge all into one sheet
merged_df = pd.concat(result_dfs, axis=1)
merged_df.to_excel(output_excel, index=False)

plt.title("Cross Section Profiles (Combined & Sorted)")
plt.xlabel("Chainage (m)")
plt.ylabel("Elevation (m)")
plt.grid(True, linestyle="--", alpha=0.6)
plt.legend()
plt.tight_layout()
plt.show()

print(f"\n✅ DONE. Output saved to '{output_excel}'.")


# ============================================================
# 7️⃣  GENERATE AUTOCAD SCRIPT WITH VERTICAL ELEVATION LABELS
# ============================================================

scr_output = "elevation_labels_new1.scr"

# Offsets where labels must be extracted (in meters)
label_offsets = [-50, -40, -30, -20, -10, 0, 10, 20, 30, 40, 50] # ADDED 50

text_height = 2.50      # AutoCAD text height for labels
rotation = 90           # vertical text (90 degrees)
y_spacing = 100         # Vertical spacing between cross-sections (Adjust as needed)
y_base = 0              # Base Y-coordinate

# Settings for the section header
header_height = 5.0    # Larger height for the section header
header_offset_x = -60  # Place header slightly to the left of the -50 label
header_offset_y = -10  # Place header slightly below the label line

with open(scr_output, "w") as f:
    # Initial setup commands
    f.write("OSMODE 0\n")
    f.write("CMDECHO 0\n") # Turn off command echoing for stability
    # f.write("TEXTSTYLE ARIAL\n") # Removed STYLE definition and set to STANDARD
    f.write("TEXTSTYLE STANDARD\n")

    for idx, (ch_col, el_col, chainage, elevation) in enumerate(sections):
        if chainage is None:
            continue

        interp_df = result_dfs[idx]
        ch_vals = interp_df[f"{ch_col}_Interp"].to_numpy()
        el_vals = interp_df[f"{el_col}_Interp"].to_numpy()

        y_offset = y_base + idx * y_spacing
        section_name = ch_col.replace("_Chainage", "") # Clean up the column name for the label

        # 1. WRITE SECTION HEADER (e.g., "Section 1 (CH_0+000)")
        f.write("TEXT\n")
        f.write(f"{header_offset_x:.3f},{y_offset + header_offset_y:.3f},0\n") # Insertion point (X,Y,Z)
        f.write(f"{header_height}\n") # Text height
        f.write("0\n") # Rotation (horizontal text)
        f.write(f"Chainage {idx+1} ({section_name})\n") # Header text

        # The subsequent TEXT command acts as the required final <Enter> for the header.

        # 2. WRITE ELEVATION LABELS (Vertical Text)
        for offset in label_offsets:
            # Find the nearest elevation in the combined data
            i = (np.abs(ch_vals - offset)).argmin()
            label_elev = el_vals[i]

            x = offset
            y = y_offset

            # This is the 5-line sequence that works for your environment:
            f.write("TEXT\n")
            f.write(f"{x:.3f},{y:.3f},0\n") # Insertion point
            f.write(f"{text_height}\n")     # Text height
            f.write(f"{rotation}\n")        # Rotation (90 degrees)
            f.write(f"{label_elev:.3f}\n")  # Label text (NO extra \n)

        # The last elevation label is terminated by the next command.
        # Ensure an extra TEXTSTYLE command is written to cleanly terminate the final TEXT command
        # of the current section before the next section starts, matching the structure you provided.
        f.write("TEXTSTYLE STANDARD\n")

    f.write("CMDECHO 1\n") # Restore command echoing
    f.write("\n")

print(f"✅ AutoCAD script generated: {scr_output}")
print("👉 Load in AutoCAD using SCRIPT command.")

# ============================================================
# 8️⃣  GENERATE AUTOCAD SCRIPT TO DRAW POLYLINES
# ============================================================

scr_output_pl = "section_polylines_new1.scr"

# Reuse spacing variables from Section 7 for alignment
polyline_y_spacing = 100
polyline_y_base = 0

# New label height for closer aesthetic
label_height_pl = 3.0
# Vertical offset is fixed at -50.0 units below the first polyline point
label_vertical_snap_offset = -50.0

with open(scr_output_pl, "w") as f:
    f.write("OSMODE 0\n")
    f.write("CMDECHO 0\n")
    f.write("TEXTSTYLE STANDARD\n") # Reverted to STANDARD

    # Optional: Change Layer or Color for Polylines here if needed
    # f.write(".-LAYER\nS\nPROFILE\nC\nBLUE\n\n\n")

    for idx, (ch_col, el_col, chainage, elevation) in enumerate(sections):
        if chainage is None:
            continue

        interp_df = result_dfs[idx]
        ch_vals = interp_df[f"{ch_col}_Interp"].to_numpy()
        el_vals = interp_df[f"{el_col}_Interp"].to_numpy()

        # Calculate the base Y-coordinate for this polyline
        y_offset = polyline_y_base + idx * polyline_y_spacing
        section_name = ch_col.replace("_Chainage", "")

        # --- Calculate Snap Point (Logic preserved from previous fix) ---
        start_ch = ch_vals[0] # Chainage of the first point

        # 1. Calculate the ABSOLUTE Y-coordinate of the first point on the polyline
        start_el_absolute = el_vals[0] + y_offset

        # 2. FIX: Label Y is 50 units BELOW the ABSOLUTE Y-coordinate of the first point.
        label_insert_x = start_ch
        label_insert_y = start_el_absolute + label_vertical_snap_offset # = start_el_absolute - 50.0
        # ----------------------------

        # 1. WRITE SECTION CHAINAGE LABEL at the new snap point
        f.write("TEXT\n")
        f.write(f"{label_insert_x:.3f},{label_insert_y:.3f},0\n") # Insertion point (X,Y,Z)
        f.write(f"{label_height_pl}\n") # Text height (3.0)
        f.write("0\n") # Rotation (horizontal text)
        f.write(f"Section {idx+1} ({section_name})\n") # Label text

        # The subsequent _PLINE command acts as the required final <Enter> for the TEXT command.

        # 2. START POLYLINE COMMAND
        f.write("_PLINE\n")

        # 3. WRITE ALL VERTICES
        for ch, el in zip(ch_vals, el_vals):
            # Calculate the final Y coordinate (Elevation + Offset)
            final_y = el + y_offset

            # Format X (Chainage) as an integer string (no decimal point)
            x_str = f"{ch:.0f}"

            # Format Y (Elevation + Offset) to 3 decimal places, then strip trailing zeros/dot
            y_str = f"{final_y:.3f}"
            y_str = y_str.rstrip('0').rstrip('.')

            # Output format: X,Y (no Z)
            f.write(f"{x_str},{y_str}\n")

        # 4. CRITICAL: End the PLINE command with an empty line (Enter/Return)
        f.write("\n")

        # Ensure the next block starts cleanly
        f.write("TEXTSTYLE STANDARD\n")

    f.write("CMDECHO 1\n")
    f.write("\n")

print(f"✅ AutoCAD Polyline script generated: {scr_output_pl}")
print("👉 Load in AutoCAD using SCRIPT command (e.g., SCRIPT section_polylines.scr).")