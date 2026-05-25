# Yuun v2 — Methods

This document specifies how every metric is computed and what each
metric does and does not mean. Every metric below uses a named,
established computer-vision or image-science method. None of these
metrics are diagnostic.

## Posture (read this first)

Yuun is **methodologically grounded but not clinically validated and
not a diagnostic device.** It estimates and tracks visible skin
features over time on an uncontrolled home camera. The product does
not diagnose anything, does not detect disease, is not medical, and
its outputs are not clinical findings. The product UI and code
deliberately avoid the words *diagnose, diagnosis, clinical, proven,
medical, treat,* and *detect disease.*

Two design choices reinforce this posture:

- The **capture-quality gate** (Section 6 of the build manifest) refuses
  to score images that are too dark, blurry, unevenly lit, or without
  a clear frontal face, and tells the user exactly why.
- Every metric is paired with a **confidence value (0–1)** derived from
  capture quality and how well that metric's facial region was
  resolved. Low-confidence readings are muted in the UI so noise never
  looks like a real change in the user's skin.

The dashboard frames meaningful change over **weeks / 90 days**, never
"today vs. yesterday." A baseline scan plus a 90-day re-scan is the
intended unit of comparison.

## Metric set (v2)

v1 tracked redness, dryness, and hydration. Those features vary too
heavily with day-to-day lighting and camera state to be reliable on
an uncontrolled home camera, so they are **removed in v2**. v2 tracks
only slow-moving, visually stable features.

Each metric returns:

- `score` — 0–100, where 100 is the "least concern" end of the scale.
- `percentile` — position vs. the 10,000-profile synthetic reference
  population (matched on Fitzpatrick band and age band).
- `confidence` — 0–1; capture quality × per-metric region quality.
- `label` — plain-language, non-diagnostic short string.

### 1. Fine lines & wrinkles

- **Method:** texture / edge analysis on the periorbital (crow's-feet),
  forehead, and nasolabial regions defined by **MediaPipe Face Mesh**
  landmarks. Within each ROI we apply a **Gabor filter bank** at
  multiple orientations and a **Frangi (Hessian-based) ridge filter**
  from `scikit-image` to enhance linear ridge structures. Score is a
  normalized ridge-density / line-energy aggregate across the three
  regions.
- **Returns:** score, region breakdown, confidence.
- **Known limitations:**
  - Smile lines visible in the source frame inflate periorbital and
    nasolabial ridge density. The capture-quality gate enforces a
    neutral expression; if the gate is bypassed, expect noise.
  - Heavy makeup smooths microtexture and depresses the score
    (favorably). This is an honest measurement of *visible* lines,
    not a measurement of underlying skin.
  - Side lighting exaggerates ridge contrast and inflates the score.
    The capture-time screen flash (Section 5) mitigates this; the
    quality gate's evenness sub-score detects residual shadow.

### 2. Skin laxity / sagging

- **Method:** geometric analysis of **MediaPipe Face Mesh** landmarks
  along the jawline and mid-face contours. We compute jawline angle
  bins, jawline curvature, and mid-face landmark distances, then
  track deviation from the **user's own baseline geometry** across
  sessions. The baseline is fixed from the first three quality-gated
  sessions.
- **Returns:** score (relative to user baseline), confidence.
- **Known limitations:**
  - Head pitch and yaw change the apparent jawline silhouette. The
    quality gate requires a roughly frontal face; small residual pose
    differences are smoothed by per-user baselining.
  - Weight change alters mid-face geometry independently of skin
    laxity. The plain-language label deliberately avoids implying
    causality.
  - First three sessions have low confidence on this metric (baseline
    not yet established) and are styled as such in the UI.

### 3. Hyperpigmentation / dark spots

- **Method:** convert the face ROI to **CIELAB** colour space. Build a
  local skin model from the median L\* and b\* within a face-skin
  mask (excluding eyes, mouth, brows). Identify **discrete regions**
  with significant L\* deficit and / or b\* surplus relative to that
  local model. Score is a normalized aggregate of region count × area
  × deviation depth.
- **Tonal only — never chromatic.** Redness / erythema is explicitly
  excluded; this metric does not consider the a\* (red-green) channel.
- **Returns:** score, spot count, confidence.
- **Known limitations:**
  - Shadows from uneven lighting can mimic dark spots. The quality
    gate's evenness sub-score is the first line of defence; the
    Frangi step is not used here to avoid mis-classifying linear
    shadows as spots.
  - Freckles, moles, and nevi are counted as discrete tonal regions.
    The metric measures visible tonal variation, not pathology.
  - Calibrated and validated on the synthetic reference population
    across Fitzpatrick I–VI; per-Fitzpatrick distribution sanity
    check is logged in `build-log.md` (see CP4).

### 4. Facial vascularity (visible veins)

- **Method:** **Frangi vesselness** filter (Hessian eigenvalue ratio
  tuned for linear, tubular structures) on the face skin mask,
  followed by **Hough line / curve detection** on the vesselness
  response for spider- or thread-like vessels.
- **Returns:** **graded category** — *not prominent / mild / prominent*
  — and a confidence. Reported as a category, **not** a 0–100 number,
  to avoid false precision on a feature most users have very little of.
- **Known limitations:**
  - Periorbital and temple regions dominate signal; vessels elsewhere
    are noisier.
  - Cool ambient temperatures briefly dilate superficial vessels and
    inflate the reading. Trend-over-weeks framing absorbs single-day
    swings.
  - Eyebrows and hair near the temples generate false positives in
    the Hough step; they are excluded by the face skin mask but
    edge effects remain.

### 5. Facial symmetry & proportion

- **Method:** **midline-reflection symmetry** computed on MediaPipe
  Face Mesh landmarks. We pair left/right landmark groups (eyes,
  brows, cheek apex, mouth corners, jaw points), reflect across the
  inter-pupillary midline, and compute pairwise landmark-distance
  deltas. Composite score combines symmetry residual + classical
  proportion ratios (e.g. eye-spacing-to-eye-width, lower-face
  thirds).
- **Returns:** score, asymmetry breakdown (which region pairs deviate
  most), confidence.
- **Known limitations:**
  - Head yaw of more than ~10° invalidates midline reflection; the
    quality gate enforces a near-frontal pose.
  - Resting facial asymmetry is a baseline trait, not a problem; the
    UI frames this metric as *stability* over time and does not
    suggest that asymmetry is undesirable.

### 6. Hairline / hair density — **EXPERIMENTAL**

- **Method:** **hairline boundary segmentation** at the top of the
  face frame (hair-vs-skin classification by colour clustering +
  edge gradient), plus **texture-based density estimation** in a
  band along the hairline. Track recession / thinning vs. the
  user's baseline.
- **Returns:** score (relative to user baseline), recession-band
  measurement, confidence.
- **Tagged EXPERIMENTAL in the UI and here.** This is the hardest of
  the six to make reliable rule-based and the metric most likely to
  produce noisy readings. Do not overstate.
- **Known limitations:**
  - Hairstyle changes (swept-back, slicked, hat) dominate the signal.
    Trend reads only when the user captures consistently.
  - Lighting at the top of the frame is the most uneven part of the
    capture; the per-metric confidence reflects this.
  - Bangs, fringe, and curls confound the boundary segmentation.

## Confidence — how it's computed

For every captured frame:

1. The **capture-quality gate** scores brightness, lighting evenness,
   face detection and frontality, sharpness (variance of Laplacian),
   and resolution into a single `capture_quality` ∈ [0, 100].
2. For each metric, a **region-quality** score ∈ [0, 1] is computed
   from the face landmarks actually resolved in that metric's ROI
   plus local sharpness / shadow within the ROI.
3. The per-metric `confidence` = `(capture_quality / 100) * region_quality`.

Low-confidence metrics are muted in the dashboard and labelled with
the reason ("face partly out of frame", "shadow on left cheek",
"hairline at frame edge"). Trend charts visually distinguish
high-confidence from low-confidence sessions so noise does not look
like a real change.

## What this product never says

- *diagnose / diagnosis*
- *clinical / clinically*
- *medical*
- *proven*
- *treat / treats / treatment*
- *detect disease*

The grep on these forbidden tokens runs as part of CP7 and CP12.

## Reference population

10,000 synthetic skin profiles are generated for the v2 six-metric
schema with an even spread across **Fitzpatrick I–VI**, age bands
18–66+, and balanced gender presentation. Per-Fitzpatrick score
distributions are logged to `build-log.md`; any metric whose
distribution diverges sharply by Fitzpatrick type is treated as a
calibration bug and fixed before CP6 is signed off.
