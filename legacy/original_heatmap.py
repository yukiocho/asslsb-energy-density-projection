import numpy as np
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, Normalize

# === Set global font and size ===
plt.rcParams['font.family'] = 'Arial'
plt.rcParams['axes.labelsize'] = 7
plt.rcParams['xtick.labelsize'] = 6
plt.rcParams['ytick.labelsize'] = 6

# === Define global physical parameters ===
VOLTAGE = 1.7  # V
SULFUR_SPECIFIC_CAPACITY = 1675*0.9  # mAh/g
POUCH_LENGTH = 10  # cm
POUCH_WIDTH = 5    # cm
POUCH_AREA = POUCH_LENGTH * POUCH_WIDTH  # cm²
NC = 40   # Number of cathode layers
NA = NC
NSSE = NC
NP = 2
ANODE_NP_RATIO = 1.5
LITHIUM_SPECIFIC_CAPACITY = 3860  # mAh/g
ELECTROLYTE_DENSITY = 1.64  # g/cm³
ELECTROLYTE_LENGTH = 10.2  # cm
ELECTROLYTE_WIDTH = 5.2    # cm
FOIL_AREA = 5.2 * 10.2  # cm²
CU_DENSITY = 8.96  # g/cm³
AL_DENSITY = 2.7   # g/cm³
POUCH_DENSITY = 1.576  # g/cm³
CU_THICKNESS = 6e-4  # cm
AL_THICKNESS = 1e-3  # cm
POUCH_THICKNESS = 88e-4  # cm

# === Energy Density Calculation Function ===
def compute_Z(t, p, x):
    energy_content = VOLTAGE * (SULFUR_SPECIFIC_CAPACITY / 1000) * (x / 1000) * p * POUCH_AREA * NC
    cathode_mass = x * POUCH_AREA / 1000 * NC
    anode_mass = (x * POUCH_AREA / 1000) * p * SULFUR_SPECIFIC_CAPACITY / LITHIUM_SPECIFIC_CAPACITY * ANODE_NP_RATIO * NA
    electrolyte_volume_cm3 = ELECTROLYTE_LENGTH * ELECTROLYTE_WIDTH * (t / 10000)
    electrolyte_mass = ELECTROLYTE_DENSITY * electrolyte_volume_cm3 * NSSE
    cu_mass = CU_DENSITY * FOIL_AREA * CU_THICKNESS * NA / 2
    al_mass = AL_DENSITY * FOIL_AREA * AL_THICKNESS * (NC / 2 + 1)
    pouch_mass = POUCH_DENSITY * FOIL_AREA * POUCH_THICKNESS * NP
    total_mass = cathode_mass + anode_mass + electrolyte_mass + cu_mass + al_mass + pouch_mass
    return (energy_content / total_mass) * 1000  # Wh/kg

# === Grid ===
p_vals = np.linspace(0.15, 0.8, 500) * 100  # Y-axis in percentage
x_vals = np.linspace(0, 40, 500)
X, P = np.meshgrid(x_vals, p_vals)
Z = compute_Z(50, P / 100, X)

# === Custom 'hot punch' colormap ===
hot_punch = LinearSegmentedColormap.from_list(
    'hot_punch',
    [
        (0.00, '#fdf2f2'),  # near-white pink
        (0.40, '#fca5a5'),  # light red
        (0.65, '#f43f5e'),  # vivid rose-red
        (0.85, '#dc2626'),  # strong red
        (1.00, '#b91c1c')   # deep saturated red
    ]
)

# === Color normalization (updated range) ===
norm = Normalize(vmin=-200, vmax=1300)

# === Plot ===
fig, ax = plt.subplots(figsize=(2.45, 2.355))  # 2 x 2 inch figure
# Filled background using hot_punch
cp = ax.contourf(X, P, Z, levels=1000, cmap=hot_punch, norm=norm)

# Isocontours at 300, 400, 500 Wh/kg
contour_levels = [300, 400, 500]
contour_colors = ['#6c91bf', '#487ca0', '#2d5d73']
label_positions = [(15, 30), (17.5, 32.5), (20, 35)]  # custom label positions for 300, 400, 500 Wh/kg

for level, color, pos in zip(contour_levels, contour_colors, label_positions):
    contour = ax.contour(X, P, Z, levels=[level], colors=color, linewidths=1.0)
    ax.clabel(contour,
              fmt=f'%d Wh/kg' % level,
              colors=color,
              fontsize=6,
              manual=[pos])  # <-- manual label position

from scipy.interpolate import interp1d

# Extract the 500 Wh/kg contour
contour_500 = ax.contour(X, P, Z, levels=[500], colors='none')  # invisible for now

# Get the first contour path (could be multiple disconnected segments)
paths = contour_500.collections[0].get_paths()
contour_coords = None
for path in paths:
    verts = path.vertices
    xs, ys = verts[:, 0], verts[:, 1]
    # Check if the sulfur ratios we're interested in fall within this path
    if ys.min() <= 60 and ys.max() >= 33:
        contour_coords = (xs, ys)
        break

if contour_coords is not None:
    xs, ys = contour_coords
    # Interpolate x as a function of y (we want x at specific y values)
    f_interp = interp1d(ys, xs, bounds_error=False)
    y_targets = [60, 45, 33]
    x_targets = f_interp(y_targets)
    # Plot the white stars
    ax.plot(x_targets, y_targets, marker='*', color='white', linestyle='None',
            markersize=6)
    # Print the corresponding cathode loading values
    for y_val, x_val in zip(y_targets, x_targets):
        print(f"Sulfur ratio = {y_val:.0f}%, Total cathode loading = {x_val:.2f} mg/cm²")
else:
    print("Could not find contour segment covering all requested sulfur ratios.")

# === Axis formatting ===
ax.set_xlabel('Total cathode loading (mg/cm²)', fontsize=7, labelpad=4)
ax.set_ylabel('Sulfur weight ratio (%)', fontsize=7, labelpad=7)
ax.tick_params(labelsize=6, direction='in', width=0.5)
ax.tick_params(axis='x', which='both', pad=3)
ax.tick_params(axis='y', which='both', pad=2)

# Minor ticks every 5 units
from matplotlib.ticker import MultipleLocator
ax.xaxis.set_minor_locator(MultipleLocator(5))
ax.yaxis.set_minor_locator(MultipleLocator(5))
ax.tick_params(axis='both', which='minor', direction='in', width=0.5, length=2)

# Thinner spines and ticks
for spine in ax.spines.values():
    spine.set_linewidth(0.5)
ax.tick_params(width=0.5, direction='in')

# Add white text in the top-right corner, no box
ax.text(
    0.98, 0.97,
    "Sulfur utilization = 90%",
    ha='right', va='top',
    fontsize=7,
    color='white',
    transform=ax.transAxes
)

# Save and show
plt.tight_layout()
fig.savefig("energy_density_plot.png", dpi=600)
plt.show()
