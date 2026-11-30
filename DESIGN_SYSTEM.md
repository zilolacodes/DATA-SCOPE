# DATA-SCOPE DESIGN SYSTEM SPECIFICATION
## Semantic Tokens, Component Standards & Accessibility Guidelines
**Version:** 2.0  
**Compliance Target:** WCAG 2.2 Level AA  

---

### 1. Typography & Hierarchy

- **Font Families:**
  - Display & Headings: `'Plus Jakarta Sans', system-ui, -apple-system, sans-serif`
  - Body & Form Controls: `'Inter', -apple-system, BlinkMacSystemFont, sans-serif`
  - Monospace Data / IDs / Code: `'JetBrains Mono', 'SF Mono', Consolas, monospace`

- **Type Scale:**
  - **Brand Title:** `1.45rem` (23.2px), weight 800, letter-spacing `-0.015em`
  - **Workspace Header:** `1.15rem` (18.4px), weight 700, letter-spacing `-0.01em`
  - **Section Heading:** `0.85rem` (13.6px), weight 700, uppercase, letter-spacing `0.06em`
  - **Body Text:** `0.92rem` (14.7px), weight 400, line-height 1.55
  - **Caption / Meta:** `0.76rem` (12.2px), weight 500, letter-spacing `0.02em`
  - **Metric Numbers:** `1.85rem` (29.6px), weight 800, letter-spacing `-0.02em`

---

### 2. Color Palette & Contrast Matrix

#### 2.1 Light Theme (Editorial Mint Canvas)
| Role | Hex | Usage | Contrast vs Canvas |
| :--- | :--- | :--- | :---: |
| Canvas Background | `#DCE9E5` | Root page background | — |
| Primary Card Surface | `#F4F5EF` | Form containers, metric cards, table frames | 1.15:1 (with 1px `#C9DED6` border) |
| Elevated Surface | `#FFFFFF` | Input fields, active toggles, table rows | 1.3:1 (with 1px border) |
| Deep Signature Teal | `#064E49` | Header banner, primary buttons, brand accents | 6.8:1 (WCAG AAA) |
| Primary Text | `#183532` | Body headings, metric values, table content | 8.2:1 (WCAG AAA) |
| Secondary Text | `#42635E` | Sublabels, helper text, table column headers | 4.8:1 (WCAG AA) |
| Border / Outline | `#C9DED6` | Card borders, dividers, table grid lines | 1.4:1 structural definition |

#### 2.2 Dark Theme (Obsidian Spruce Canvas)
| Role | Hex | Usage | Contrast vs Canvas |
| :--- | :--- | :--- | :---: |
| Canvas Background | `#0B1715` | Root page background | — |
| Primary Card Surface | `#142A25` | Form containers, metric cards, table frames | 1.3:1 (with 1px `#2D4F46` border) |
| Elevated Surface | `#1B3831` | Input fields, active toggles, table rows | 1.8:1 (with 1px border) |
| Luminous Emerald | `#10B981` | Brand accents, active highlights, key CTA | 8.5:1 (WCAG AAA) |
| Primary Text | `#EAF3EF` | Body headings, metric values, table content | 13.5:1 (WCAG AAA) |
| Secondary Text | `#B0C8BE` | Sublabels, helper text, table column headers | 7.9:1 (WCAG AAA) |
| Border / Outline | `#2D4F46` | Card borders, dividers, table grid lines | 2.1:1 structural definition |

#### 2.3 Semantic Status Palette
- **Added / Success / Decreased Missing:**
  - Light: `#059669` (Dark Mint Green), background `#ECFDF5`
  - Dark: `#34D399` (Luminous Mint), background `#064E3B`
- **Removed / Danger / Increased Missing:**
  - Light: `#DC2626` (Crimson), background `#FEF2F2`
  - Dark: `#F87171` (Light Coral), background `#7F1D1D`
- **Changed / Warning:**
  - Light: `#D97706` (Amber Orange), background `#FFFBEB`
  - Dark: `#FBBF24` (Golden Amber), background `#78350F`
- **Unchanged / Neutral:**
  - Light: `#64748B` (Cool Slate), background `#F1F5F9`
  - Dark: `#94A3B8` (Soft Slate), background `#1E293B`

---

### 3. Icon System (Outline SVGs)

All icons are rendered as precise inline SVG graphics:
1. **Brand Mark:** 3-layer database cylinder with emerald spark.
2. **Single Dataset Explorer:** Concentric target / inspect reticle icon.
3. **Compare Datasets:** Side-by-side comparative split scale icon.
4. **Upload:** Clean tray with upward arrow.
5. **Table / Matrix:** Grid data layout icon.
6. **Analytics / Chart:** Metric bar histogram icon.
7. **Filter / Search:** Clean funnel and loupe icons.
8. **Theme:** Sun (Light) and Moon (Dark) vector toggles.

---

### 4. Layout & Spacing Rules

- **Container Constraint:** Max width `1240px` centered with auto margins.
- **Top Offset:** Fixed `5.5rem` top padding to prevent overlap with Streamlit app toolbar.
- **Card Spacing:** `1.25rem` (20px) gap between grid elements.
- **Card Geometry:** `16px` border-radius with `1px solid var(--ds-border)`.
- **Responsive Breakpoint (`768px`):**
  - Columns collapse to stacked 1-column layouts.
  - Tables maintain container bounds via `overflow-x: auto;`.
  - Navbar collapses brand and controls into vertical flow with touch targets `>= 44px`.
