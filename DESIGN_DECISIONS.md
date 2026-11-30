# DATA-SCOPE DESIGN DECISIONS
## Editorial Engineering & Architectural Design Rationale
**Product:** Data-Scope — Dataset Explorer & Comparator  
**Version:** 2.0  
**Design Philosophy:** Rigorous Editorial Analytics, Zero Childish Elements, Intentional Layout

---

### 1. Visual Identity & Anti-Template Principles

#### 1.1 Rejection of Generic AI Visual Patterns
Generic AI web generation tools frequently rely on superficial visual tropes:
- Repetitive floating circular badges with meaningless checkmarks.
- Decorative cartoon emojis in technical navigation bars (`🔍`, `⚖️`).
- Low-contrast glassmorphic panels and excessive neon border glows.
- Exaggerated neumorphism and heavy drop shadows that reduce data readability.

#### 1.2 The Data-Scope Editorial Aesthetic
Data-Scope adopts a purposeful visual language inspired by mature analytical platforms (Observable, Metabase, and Datawrapper):
- **Deep Signature Teal (`#064E49`):** Conveys structural stability, precision, and focus.
- **Ivory & Mint Surface Hierarchy:** Layer 1 (Canvas: `#DCE9E5`), Layer 2 (Cards: `#F4F5EF`), Layer 3 (High-density tables and metrics).
- **Outline SVG Iconography:** Functional, geometric 24x24 SVG vectors with 1.8px stroke width; zero decorative emoji in product controls.
- **Clean Typographic Scale:** Plus Jakarta Sans for headings, Inter for high-legibility UI labels, and JetBrains Mono for record IDs and numerical values.

---

### 2. Dual-Theme System Architecture

#### 2.1 Design Tokens

```
=============================================================================
TOKEN                  LIGHT THEME                 DARK THEME
=============================================================================
--ds-bg-canvas         #DCE9E5 (Pale Mint)         #0B1715 (Deep Obsidian)
--ds-surface-card      #F4F5EF (Ivory Paper)       #142A25 (Spruce Surface)
--ds-surface-subtle    #E8F0EB (Subtle Mint)       #1B3831 (Elevated Slate)
--ds-text-primary      #183532 (Deep Forest)       #EAF3EF (Crisp Ivory)
--ds-text-secondary    #42635E (Sage Slate)        #B0C8BE (Muted Sage)
--ds-brand-teal        #064E49 (Heritage Teal)     #10B981 (Luminous Emerald)
--ds-border            #C9DED6 (Mint Outline)      #2D4F46 (Spruce Border)
--ds-delta-good        #059669 (Emerald Green)     #34D399 (Mint Green)
--ds-delta-bad         #DC2626 (Crimson Red)       #F87171 (Light Coral)
--ds-delta-neutral     #64748B (Slate Gray)        #94A3B8 (Cool Slate)
=============================================================================
```

#### 2.2 Theme Persistence & State Integrity
- Theme selection is stored in `st.session_state["app_theme"]` (`"light"` or `"dark"`).
- Changing themes recalculates dynamic CSS variables injected into the DOM without mutating or clearing uploaded file buffers.
- Charts adapt color palettes automatically to ensure WCAG 2.2 AA contrast in both modes.

---

### 3. Component Architecture & Information Hierarchy

#### 3.1 Header & Navigation Bar
- Compact horizontal navbar pinned cleanly below Streamlit's native header with `5.5rem` top margin.
- Contains:
  1. **Brand Identity:** Data-Scope outline database mark, bold wordmark, and tagline (`EXPLORE · INSPECT · COMPARE`).
  2. **Mode Switcher:** Segmented selector (`Single Dataset Explorer` vs `Compare Datasets (BEFORE vs AFTER)`) with outline SVG icons.
  3. **Theme & Help Utilities:** Instant Light/Dark toggle and Privacy/About modal trigger.

#### 3.2 Single Dataset Explorer Workflow
1. **Upload & Settings:** Explicit delimiter selector (Comma vs Semicolon), file uploader with hard 5 MB limit display.
2. **Metadata Card:** Shows file name, size, delimiter, and row/column count immediately upon upload.
3. **Overview Metrics:** 5-card grid (Rows, Columns, Empty/NaN Cells, Space-Only Cells, Duplicate Rows).
4. **Data Preview:** Searchable table with instant filter buttons:
   - Full dataset
   - Show only space-only rows
   - Show duplicated rows
5. **Column Quality Inspection:** Comprehensive table of data types, missing counts, percentages, and whitespace counts.
6. **Numeric & Categorical Deep Dives:**
   - Interactive column selector for numeric statistics (Count, Mean, Std, Min, 25%, 50%, 75%, Max, IQR outlier count).
   - Altair distribution histogram.
   - Categorical aggregation using `groupby.sum(min_count=1)`.

#### 3.3 Compare Datasets (BEFORE vs AFTER) Workflow
1. **Side-by-Side Ingestion:** BEFORE (Old/Baseline) and AFTER (New/Modified) upload cards.
2. **Direction Indicator:** Unmistakable `BEFORE (file_A.csv) → AFTER (file_B.csv)` banner.
3. **Summary Dashboard:** 3 core cards (Rows, Columns, Missing Cells) with deltas (`AFTER − BEFORE`).
   - Missing cell deltas use inverse logic: Increase = Red, Decrease = Green.
4. **Schema Comparison:** Visual listing of Added columns, Removed columns, and Common columns.
5. **Missing-Value Analysis:** Aligned table of common columns showing baseline vs modified missing counts and shift.
6. **Record Matching Engine:**
   - Dropdown for common ID column.
   - Validation checks (presence, non-blank, non-whitespace, 100% uniqueness in both datasets).
   - If invalid: descriptive warning banner explaining exact root cause while keeping structural comparison active.
   - If valid: exact string matching (preserving leading zeros, non-positional).
   - 4-metric record summary: Added, Removed, Changed, Unchanged.
   - Filterable record comparison table with semantic status badges.
   - True identical dataset banner (`No Changes Detected`) when schema, row data, and missing values match exactly.

---

### 4. Data Integrity & Security Rationale

1. **Zero Mutation Guarantee:** Raw file bytes are read once and parsed into immutable string dataframes (`dtype=str`, `keep_default_na=False`). The application performs zero imputation, zero silent stripping, and zero disk writes.
2. **Missing-Value Strict Taxonomy:**
   - Empty/NaN: Empty strings `""` or `None`.
   - Whitespace: `"   "` (cells with 1+ space characters).
   - Valid data: `"0"`, `0`, `"NA"`, `"null"`.
3. **Local Privacy:** All operations happen within the local Python process. No telemetry or external cloud APIs are invoked.
