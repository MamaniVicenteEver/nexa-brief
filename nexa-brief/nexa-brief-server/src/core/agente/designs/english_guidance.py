"""Version-checked English guidance derived from the Spanish design documents.

The Spanish source remains authoritative. If it changes, return it with an
explicit warning instead of silently serving a stale translation.
"""
from __future__ import annotations

import hashlib

_AEM_RESEARCH_MEDIA = """### 1. Research and evidence
Research the topic with reliable sources and clear dates. Record one claim per row, a short identifier and the supporting source link. Distinguish facts, estimates and disputes. Do not reuse demo data. Names, figures, dates, borders and movements shown must be verifiably supported.

### 3. Media selection
Find photographs or documents related to the narrated fact. Submit an accurate description, author and license permitting use. Select only media with verifiable credit. Refer to an image in the visual plan by its available identifier; the engine adds its credit to the result."""

_AEM_VISUAL = """### 3. Visual plan
Submit one row for each segment and preserve its identifier and order. Assign a camera with a geographic center, zoom and moderate movement. Each segment needs a visual component from the available catalog. Anchor each component to a word heard in the transcript; if that word repeats, specify the occurrence. Images and documents must use only the identifier submitted with their credits. Use brief visible data supported by the ledger. The plan is validated for vertical and horizontal formats before review."""

_AEM_SCRIPT = """### 1. Narrative structure
Write one segment per narrative unit and preserve consecutive identifiers starting at s01. Each segment's text is what will be spoken; avoid camera directions and captions inside the narration. Follow the narrative contract provided with the request: include acts in the specified order, respect the opening intensity and use the allowed tones when defined. If an act lists no tones, choose one appropriate to its purpose.

### 2. Script delivery
Use a clear, rigorous and natural voice in Latin American Spanish. Distinguish confirmed facts from estimates and do not add figures, names or dates unsupported by the research. Adjust the number of segments and words to the limits supplied for the requested duration. Check that foreign names and abbreviations can be pronounced unambiguously. If the narrative requests an on-screen question, place it in the last segment of the indicated act, respect its word limit and end it with a question mark. Fact identifiers are optional; if provided, use only IDs available in the ledger. The micro-loop field is optional.

""" + _AEM_VISUAL

_MAP_RESEARCH = """### 1. Facts and sources
Order findings by narrative importance. Number each fact and link each row to a source in the final list. For each figure, border or date, prefer an official or primary source and confirm it with another independent source. Distinguish confirmed facts from provisional or disputed information.

### 2. Geographic context
Name places and regions in forms recognizable to the audience. Add coordinates only when a custom place does not appear in the design's known-place list. Verify that coordinates are longitude and latitude, in that order.

### 3. Currency
Record each source's publication and access dates. Look for changes from the last twelve months when the topic may have changed. If sources disagree, describe the difference and do not present an uncertain figure as fact."""

_MAP_SCRIPT = """### 1. Structure
Submit ordered voice segments with IDs `s01`, `s02` and so on. Each segment contains only its spoken text. Open with the fact that makes the topic relevant and progress from context to consequences.

### 2. Accuracy
Every figure, position, place and date must appear in the research. Use natural Latin American Spanish. Avoid generic phrases, undated data and causal links that the sources do not demonstrate.

### 3. Anchors
Clearly pronounce names that will later locate the map. Keep words and figures in the text as they should be heard. The visual plan is built after the transcript is generated."""

_MAP_MEDIA = """### 1. Selection
Submit real images related to the places, people or objects mentioned. Use only publishable media licensed as Public Domain, CC0, CC BY, CC BY-SA, Pexels or Pixabay. Do not use watermarks, television captures or images that contradict the narrative.

### 2. Registration
For each image submit a short identifier, direct link, description of what it shows, author, license and credit. At most 24 images are allowed, 12 per submission; clips are not supported. If no relevant image exists, do not replace it with a generic photograph.

### 3. Use on the map
When composing a photo layer, media window or satellite crop, reference only the identifier of an accepted image. Explain why it matches the narrated moment. The system resolves the file and preserves attribution; do not write paths or alter credits."""

_MAP_SCENES = """### 1. Plan per segment
Submit one segment for each script segment, in the same order. Use the original identifier or `s01`, `s02` and so on. Each contains a list of camera movements and a list of layers. Every movement and layer starts on an exact transcript phrase preceded by `@`; an exit may use another exact phrase.

### 2. Components and fields
The attached catalog for the chosen style defines available components, their fields, types, permitted values and examples. Use component identifiers exactly as listed. The server rejects unknown fields, incorrect types and components unsupported by the style. Do not invent parameters.

### 3. Geography
Declare new places as names and `[longitude, latitude]` coordinates. Declare new regions using forms supported by `map.region`: a polygon, a union or a clipped base region. Prefer places and countries already recognized by the design.

### 4. Visual style
Inherit the selected style. Keep labels readable, avoid overcrowding the frame with layers and limit framing changes to those that support the narrative. Each layer must represent a concrete fact from its segment.

### 5. Opening and captions
Opening and captions are optional. If included, choose `proto.intro` or `proto.captions` from the catalog and provide only their declared parameters. The video's category determines channel identity and publication tags.

### 6. Media, windows and satellite
A photo layer uses an accepted image identifier with credit and an allowed license. For satellite crops, use `satellites` (`satelites` in v1) with `piece: map.satellite` (`pieza` in v1), an accepted ID and `bounds: [west longitude, east longitude, south latitude, north latitude]`. The world is already the background; add crops only when they support the narrative.

Windows are optional. Use `windows` (`ventanas` in v1) with `piece: proto.media-window`; each `items` entry has an accepted ID, an exact `at` phrase, a duration from 0.5 to 30 seconds and, if needed, an aspect ratio (`16:9`, `4:5`, `9:16`, `1:1`, `3:2` or `2:3`) and a short caption. Only photos are supported. The server builds the path and credit from registered license data; do not include paths, URLs, manual credits or clips.

### 7. Verification
Use only anchors present in the transcript. Each camera movement and layer must serve the narrative. Before review, the server validates the plan against the style catalog and checks licenses, geographic bounds and media."""

_NEWS_RESEARCH = """### 1. Select the stories in the period
Use absolute dates: a weekly period lasts seven days ending on the requested date; a daily period covers the last 24–48 hours. Confirm today's date. Gather 12–20 candidates from reputable international news organizations, and use primary sources for official figures. Score each candidate from 0 to 3 for geopolitical importance, novelty within the window, verification by at least two independent sources, and whether it can be visualized as a place, person, figure or route.

Select 8–12 stories (6–9 for a daily summary): one lead, 3–5 important stories, 1–2 country stories with an arc and 2–3 short headlines. Reject rumors, speculation, entertainment gossip and stories supported by only one source. Treat an ongoing war as one narrative thread.

### 2. Evidence ledger
Record one row for each fact spoken or shown. Support each figure with at least two sources or an official source. Record disagreements in `note`; use a conservative qualified figure or omit it. Mark changing counts as provisional and attribute them in the script. Verify each person's current position on the relevant date, and label their portrait consistently. Attribute claims to the person or organization making them and use only quotations actually present in a source. Verify places' `lon` and `lat`; use recognized geographic identifiers for borders and label approximate control areas as such. Never reuse unverified demo facts."""

_NEWS_SCRIPT = """### 1. Interpret the request
An unspecified summary is weekly: use the seven days ending on the requested date; a daily summary covers 24–48 hours and has 6–9 stories. State the period rather than asking. Use the user's local date and time zone and record the absolute window. A weekly summary has 8–12 stories, generally 400–520 words and about 2:15–3:00 of audio, with the most important first and 2–3 short headlines at the end. Both formats use the same scene plan.

### 2. Newsreader voice and structure
Write in neutral Latin American Spanish, in third person, with no direct address, questions, opinions or unsupported value judgments. In each story give the fact first, its figure or effect second, and any context or next step third. Use past tense for events and future tense for announcements; speak dates relative to the broadcast, placing exact dates on screen. Write figures as digits for visual anchors; spell out each person's full name on first mention and use the surname afterwards. Vary transitions. Segments contain one story or part of one, 8–70 words in 1–3 short sentences. End with the last story's consequence, with no sign-off or call to action. Use `tone: "aceleración"`, `intensity: 0.5` and `voice: "Charon"`.

The opening is a separate segment: «Este es el resumen geopolítico de la semana.» For a daily edition use «del día»; for another subject change the adjective. Follow with the lead (up to three segments), then stories in decreasing importance grouped by region or thread. Include one country story as fact, mechanism and consequence over 2–3 segments. Introduce 2–3 final short headlines with «Y para finalizar, aquí van otros titulares.» Audio determines duration; do not pad it with silence.

### 3. Write for pictures
Plan one visual idea per sentence. Anchor images to unique nouns or figures; if an anchor repeats, identify its occurrence with `#2`. Plan a portrait for each person named with a position and show each place as a map point or highlighted region. State a figure's unit and scope in the same sentence. Avoid trailer language, unsupported superlatives or causal claims, speculation, unqualified provisional figures, repeated transitions, audience questions and references to the channel. Cover deaths and wars respectfully, without graphic imagery."""

_NEWS_MEDIA = """### 1. Media required per story
Provide a portrait for every protagonist named with a position, preferably an official recent photograph from Wikimedia Commons with a public-domain or Creative Commons license. Use a recognizable place or building photo for each 3–4 stories or when the location is itself the story. Show each place using the existing map and geographic data. Prefer existing vector icons for objects or events when appropriate.

When image capacity is limited prioritize protagonists' portraits, the lead story's key place, flags, then logos. Portraits should show the whole face, front or three-quarter view, on a clean background, with at least 600 pixels on the shorter side, no watermark or overlaid text, and preferably be at most two years old. Verify visually that the person is correct. Place photos should be horizontal for the 3:2 frames and avoid identifiable people in the foreground for sensitive subjects.

Do not present AI-generated images as real; do not use social-media screenshots, copyrighted press photos, fair-use material, or NC/ND licenses. If no free portrait exists, use a `portrait` without `src` for a silhouette and report it. Do not draw over the video."""

_NEWS_SCENES = """### 1. Visual quality and layout
Use 8–16 segments and 400–520 words, averaging at least four HUD pieces per segment and at least seven distinct piece types. Highlight each country or state relevant to a story, show narrated routes or attacks with arcs, supply a portrait or reported silhouette for every person named with a position, use one supporting photo per 3–4 stories and plan a camera pose for every story. Each spoken fact must be visually represented, not only written in a label. Use short text; label uncertain data as approximate and source every visual fact from the ledger.

Keep one `topic` per `slot` at a time. Place topics at the upper left, hemicycles and photos above, counters and chips in the lower center and captions near y=.9; do not obscure these zones or put other content below y=.8. Place portraits at most 2–3 at once, separated with opposite `dx`/`dy`; paired counters may use x=.27 and x=.73.

### 2. Story recipes
Choose catalog pieces that communicate the facts: a disaster may use `topic`, `city`, `pulse`, `range-ring`, `counter` and `timeline`; sanctions use `choropleth`, `bar-compare`, `delta` and optionally `route-icon`; an agreement uses `highlight`, `city`, `timeline`, an attributed `quote-card` and `counter`. Use `bar-compare` for comparisons, `line-series` and `delta` for trends, `ranking` for classifications, `stacked-bar` and `hemicycle` for distributions, and `ticker` for up to six market items. Identify countries or institutions with `flag-chip` or `logo-chip`, and use `icon-grid` for pictograms.

For elections combine country and state `highlight`, `topic`, chamber and senate `hemicycle` and party `chip`. For measures use a building `photo-frame` and icon chips; for a veto use the president's `portrait`, a document chip, hemicycles and counters. For attacks use country and territory highlights, cities, counters, `glow`, `arc` and relevant icon chips; a facility attack may use a city pulse and an arc. For summits combine host highlight, venue city, portraits, request chips and an agreement counter. For negotiation show country highlights, agenda topics, meeting city, dashed arcs and negotiator portrait. For a bloc request use its `region_union`, a glyph and a note. For scandals combine country, president, figures, event chips, note, vote, resignation topic and successor portrait. Short headlines may combine highlights, photo frames, chips and notes.

Data pieces use `t` and `steps` anchored to spoken phrases; each step inherits previous values and replaces arrays as a whole. `count` controls counting or drawing, `stagger` controls entry order, and `locale`, `decimals` and `unit` control numeric formatting. Use each component's catalog contract for exact fields.

### 3. Camera and placement
For the opening and headlines, frame the globe with `center: [-32, 14]`, `span` 125–200 and `pitch` 0–15. For a country use `focus: [lon, lat]`, `span` 40–62, `pitch` 50–58 and `dur` about 3 seconds; for a city or region use span 14–24 and pitch 48–58. Anchor a pose to each story's opening and use 2–3.6 seconds for the flight, adding a closer view when needed. Use `at` plus `dx`/`dy` in design pixels for a map-following piece; use frame-fraction `x`/`y` for fixed pieces. Topics sit near y=.10 in 9:16 and .155 in 16:9; hemicycles and photos near .21–.36; counters and chips near .52–.64; captions near .9."""

_GUIDANCE = {
    ("atlas-en-movimiento", "investigacion"): ("cadf701e3bac294374bfec5e8456949c7e0ceafa2fddcc76ee4a9a65af1fd7ec", _AEM_RESEARCH_MEDIA),
    ("atlas-en-movimiento", "medios"): ("cadf701e3bac294374bfec5e8456949c7e0ceafa2fddcc76ee4a9a65af1fd7ec", _AEM_RESEARCH_MEDIA),
    ("atlas-en-movimiento", "guion"): ("80a8082749d557d3045c30c5c0301bbce385b21357e12d80dc020467798ebb1b", _AEM_SCRIPT),
    ("atlas-en-movimiento", "escenas"): ("5d17c802c52632b17ddaa76d890c449bd7f7972f6d2afd6e8a14c064d9cad9ff", _AEM_VISUAL),
    ("mapas-satelitales", "investigacion"): ("a2a526f2b81ef8c54c47e4c2f700203003e9a8e5e899355d745296fbddf89630", _MAP_RESEARCH),
    ("mapas-satelitales", "guion"): ("be0620a50e6ec12463f2afb3922747385fd853c0e431863d778a38a109ae7b2d", _MAP_SCRIPT),
    ("mapas-satelitales", "medios"): ("ad89ff6c88e844bbbfb8fae41435103804b51dedc4c1a664417e727cc99e133d", _MAP_MEDIA),
    ("mapas-satelitales", "escenas"): ("6faf53f368cbeb619dd00759662876c9ddf2b587d6209629a73f7e6b607d43a7", _MAP_SCENES),
    ("noticiero", "investigacion"): ("ff1f0cd0fd762a59123ac5aeb91b7f536eba91251d2dcd80b7f1ce6a388c2b2f", _NEWS_RESEARCH),
    ("noticiero", "guion"): ("cb9e46e51c7f420417560ed77dfe9f06721e13f4106e008436e8c40b6da030f6", _NEWS_SCRIPT),
    ("noticiero", "medios"): ("6f48b4c7538da6f7dcb47a2d69d01555d76aab4b46e00a1a29404c4103a3af90", _NEWS_MEDIA),
    ("noticiero", "escenas"): ("4d2afc795abef6e50abf8e9be6937ba5c51101c0503941213b02ad80fa1b5cf4", _NEWS_SCENES),
}


def translate_guidance(design: str, stage: str, original: str) -> str:
    entry = _GUIDANCE.get((design, stage))
    if entry is None:
        return original
    expected, translated = entry
    if hashlib.sha256(original.encode("utf-8")).hexdigest() != expected:
        return "[English guidance requires an update; the current authoritative guidance follows.]\n\n" + original
    return translated
