# Add a language edition to a Nexa design

Use this guide for a request such as “Add Brazilian Portuguese to NodeAtlas / Resumen geopolítico.” The deliverable is a language edition that Nexa can discover, prepare, and open for review from the web and the MCP. Each design owns its editorial identity. Nexa shares the market registry, preflight, background execution, revision storage, and review workflow across designs.

## Reference implementation · NodeTech / Rough

NodeTech's Prototipo is registered as `rough` in `src/designs/nodetech/prototype-rough/`. Its original is Latin American Spanish (`es-419`). Its flow declares four additional editions.

| Edition | Locale and web label | Rough voice and configured pace | Editorial direction |
| --- | --- | --- | --- |
| US English | `en-US` · EN | Iapetus · 140–160 words/min | A curious, precise technology narrator with a neutral US accent and restrained energy. Explain the consequence through a concrete example. |
| Brazilian Portuguese | `pt-BR` · PT | Orus · 130–150 words/min | Conversational Brazilian Portuguese, clear diction, and brief pauses between ideas. Keep technical terms and numbers intelligible. |
| Mandarin with Simplified Chinese | `zh-CN` · 简体 | Sadaltager · profile range 250–290 | Standard Mandarin with a warm, curious delivery. Use Simplified Chinese for captions, graphics, and the Mainland China package. |
| Mandarin with Traditional Chinese | `zh-TW` · 繁體 | Sadaltager · profile range 250–290 | Traditional Chinese for Taiwan in visible text and metadata. Keep the captions faithful to the spoken Mandarin, including when the take is shared. |

The Mandarin profiles use the same pace setting and the narration pipeline counts Mandarin spoken units. These are profile settings. Use the actual audio and timestamps when reviewing the finished take. The market registry passes `en`, `pt`, and `zh` to Whisper respectively, and uses the `zh-CN` synthesis locale for both Mandarin profiles.

The Rough English and Portuguese profiles list `gemini-3.8-flash-tts` first, followed by `gemini-3.8-flash-lite-tts` and `gemini-3.1-flash-tts-preview`. Both Mandarin profiles list `gemini-3.8-flash-tts`. These are configured model IDs. Verify the effective provider and available model in the target environment before production. Whisper large-v3 uses the configured transcription provider. For Mandarin, a configured `NEXA_MANDARIN_WHISPER_MODEL_DIR` selects an accessible local model directory.

### Repository tree

Paths in the tree are relative to `nexa-brief-server/`.

```text
src/
├── core/
│   ├── markets/markets.json                     # Canonical locale, aliases, TTS and ASR
│   ├── agente/unified_catalog.py                # Language capabilities advertised by design
│   └── explainer/editions/
│       ├── resolver.py                          # Resolves persona, market and format
│       ├── service.py                           # Preflight, production and revision activation
│       ├── external_editorial.py                 # Editorial contract and original attribution
│       └── mandarin_audio.py                     # Verified Mandarin audio reuse and captions
├── editorial/
│   ├── edition_scope.py                         # Single edition or zh-both
│   ├── edition_batches.py                       # Persistent all_supported request
│   └── requests.py                              # Dispatch and track editorial work
├── skills/explainer/strategies/                 # Shared strategies and market-specific layers
└── designs/
    ├── nodetech/prototype-rough/
    │   ├── design.json                           # localization_dir points to localization/
    │   ├── profiles/narration.json
    │   └── localization/
    │       ├── SKILL.md
    │       ├── flow.json                         # en-US, pt-BR, zh-CN, zh-TW
    │       ├── formats.json
    │       ├── localizable.json                  # Editable fields and protected storyboard data
    │       ├── localizable-defaults.json
    │       ├── agents/edition.md
    │       ├── identity/
    │       │   ├── persona.json                  # Shared Rough identity
    │       │   └── markets/
    │       │       ├── es-419.json                # Original profile
    │       │       ├── en-US.json
    │       │       ├── pt-BR.json
    │       │       ├── zh-CN.json
    │       │       └── zh-TW.json
    │       └── extras/lexicon/
    │           ├── en-US.json
    │           ├── pt-BR.json
    │           └── zh-CN.json                    # Also referenced by zh-TW
    └── nodeatlas/atlas-news/
        ├── design.json
        ├── profiles/voices.json                 # Original Spanish news voice
        ├── adapter/localization.py               # Localizes and retimes native scene.json
        └── localization/
            ├── flow.json                         # en-US, pt-BR
            ├── formats.json
            ├── localizable.json
            ├── agents/edition.md
            ├── identity/
            │   ├── persona.json
            │   └── markets/
            │       ├── es-419.json
            │       ├── en-US.json                # Charon, 165–175 words/min
            │       └── pt-BR.json                # Charon, 155–170 words/min
            └── extras/lexicon/
                ├── en-US.json
                └── pt-BR.json
```

### Adaptation examples by market

These example headlines illustrate localized editorial copy for an episode about QR codes. The episode's approved research, names, facts, and units control the final wording.

| Locale | Illustrative headline | What to check |
| --- | --- | --- |
| `en-US` | How QR Codes Work | Use natural US English. Check speech for “QR,” acronyms, names, and technical units. Give captions and titles their own line breaks. |
| `pt-BR` | Como funciona um código QR | Use Brazilian vocabulary and the design's pronunciation lexicon. Check decimal punctuation, abbreviations, and spacing around units. |
| `zh-CN` | 二维码是怎么工作的？ | Use Mainland Chinese terminology in the visible edition. Check Simplified glyphs, names, figures, and where captions break across lines. |
| `zh-TW` | QR Code 是怎麼運作的？ | Use Taiwan terminology and Traditional glyphs in titles, graphics, and metadata. When the voice is shared, the captions keep the wording heard in the audio. |

For Rough, the Simplified edition also prepares Bilibili metadata with a title, description, category label, and tags. Nexa preserves sources, media credits, and the AI content declaration in that package. The Traditional edition prepares its YouTube metadata in Traditional Chinese. Each edition keeps its own A/B/C thumbnails and publication copy. Publishing is a separate stage with its own authorization.

### How the two Mandarin editions share audio

- Request `zh-CN` for Simplified Chinese, `zh-TW` for Traditional Chinese, or `zh-both` for both. `zh-both` is a request scope. The saved editions still use their individual locale codes.
- When both editions are prepared together in the background, the Simplified script supplies the common spoken master. Nexa converts the Traditional script, narration cues, and narration-dependent text to the corresponding writing system and validates both editions. Regional titles, thumbnails, and other visible copy retain their own wording.
- Reuse requires a match on the episode and source revision, normalized spoken segment IDs and text, voice configuration, lexicon, transcription settings, and spoken closing. The service checks the saved audio before reuse. If a spoken adaptation changes vocabulary, review the two takes as separate audio outputs.
- The Mandarin path keeps punctuation-driven delivery and shortens excessive silence. Review the beginning and end of phrases as well as any joins in a longer take. Verify that the Traditional captions preserve word timing while rendering the correct glyphs. Compare SHA-256 hashes of the final MP3s when both editions are expected to share a take.

## Add an edition to another design

1. **Identify the registered design and the source episode.** Resolve the design ID through `design.json`. Designs shared across categories use the same package. Choose a source episode in the authorized profile with research, a transcript, and a complete A/B/C package. Keep the review rules for its engine. Use the [flow index](README.md) to find the existing contracts.
2. **Register or reuse the market.** Reuse the canonical locale in `src/core/markets/markets.json` when available. For a new market, add the locale, label, aliases, TTS and transcription settings. Check the configured provider, model, glyph coverage, punctuation, and line breaking in the target engine.
3. **Write the design's market profile.** Add the profile under `localization/identity/markets/`. Inherit the design's persona and define a market-appropriate voice, model, pace, direction, style, channel, and closing. Add a pronunciation lexicon where needed. Use the optional `transcription_prompt` for a design-specific hint when the configured transcription worker accepts an initial prompt. The market registry still supplies the TTS and Whisper language codes. A declared draft profile is discoverable. Its editorial approval is independent of the review status for each episode.
4. **Connect the design's visual contract.** List editable text, protected values, and limits in `localizable.json`. Declare valid formats in `formats.json`. Preserve facts, units, names, media references, coordinates, and component IDs. For a native engine, declare its localization adapter and test the extracted text, original anchors, retimed scenes, and preview.
5. **Complete the editorial and publication contract.** Update `localization/agents/edition.md`. Resolve the market layers under `src/skills/explainer/strategies/`. Explain how the design's tone applies to shared strategies when their defaults differ. Check title lengths, localized descriptions, credits, the pinned comment, and all three title and thumbnail pairs against the edition itself.
6. **Expose the capability through the design.** Declare `"localization_dir": "localization"` in `design.json`. For a native package using its localization adapter, declare `"localization_adapter": true`. Add the canonical locale to `localization/flow.json` when the technical checks pass. Web and MCP capability discovery read the design's declarations and the backend validates each episode at preflight.

### Worked example · Brazilian Portuguese for Atlas

Atlas / Resumen geopolítico is the `nodeatlas/atlas-news` package with design ID `sandbox-a476d9552a6cf43f01c78eb8`. It uses native `scene.json` with maps, camera positions, regions, and timed labels. The English edition uses Charon with a 165–175 words/min target.

The Atlas `pt-BR` profile adapts the `atlas-newsroom` persona to Brazilian Portuguese. Charon targets 155–170 words/min with a steady delivery, short transitions between stories, and a factual ending. The lexicon expands `UE` and `EUA` for narration. The editorial instructions cover Brazilian place names and dates, decimal commas, the accuracy of figures and attribution, and sober headlines, descriptions, and thumbnail copy.

The native adapter exposes lower-third lines and chart labels, including labels inside timed chart steps. It retimes those steps on the new audio and follows the translated label when highlighting a bar. Numeric values, styles, media, coordinates, and routes stay intact. When onboarding another design, inspect the actual episode and its most complex scene types. A preview can start successfully while some nested text still needs an explicit rule in `localizable.json`.

## Verify preparation and persistence

### Web

- In **Plantillas**, open an episode and check the languages offered for its design. For Atlas, select **PT**, open **Adaptar con MCP**, choose the configured agent, and select **Preparar**. The legacy **Crear versión en portugués** action has its own executor check. The managed MCP path and the external handoff have a separate preflight. See [edition operator workflow](../../src/skills/editions/SKILL.md) for status, recovery, and an external MCP submission.
- Open the finished edition and review its narration, captions, scene labels, title, description, and three thumbnails. Compare the desktop and mobile stages.
- In **Crear video** or **Programación**, select preparation via MCP and **Todas las ediciones compatibles** for a supported design. For an existing episode, use the same option in its video modal.
- Close and reopen the view. The modal selects the original by default. Select the target language again and confirm that it reloads the same request or revision.

### MCP

Use the identifiers returned by discovery. The design registry ID identifies the repository package. The public MCP catalog returns a `tpl_…` alias, and ownership-scoped episodes use a `job_…` ID.

| Intent | Tool sequence |
| --- | --- |
| Discover a design or a finished episode | `v2_list_designs` or `v2_find_videos`. Inspect the declared editions. |
| Prepare only English, Brazilian Portuguese, or one Mandarin writing system | Call `v2_get_language_context` with `en-US`, `pt-BR`, `zh-CN`, or `zh-TW`. Submit with `v2_submit_language_edition` using the returned revision, hash, and output schema. Follow with `v2_get_language_edition`. |
| Prepare both Mandarin writing systems | Use `locale: "zh-both"`. Follow the returned context and deliver an `output.editions` object keyed by the requested locale codes. Follow with `v2_get_language_edition` using the same scope. |
| Prepare a new original and all its editions | Call `v2_create_video` with `editions: "all_supported"` and the selected design and topic. Follow with `v2_get_edition_batch_status`. |
| Prepare all editions of an existing MCP-owned episode | Call `v2_prepare_all_language_editions`, then `v2_get_edition_batch_status`. |
| Hand off a Studio episode to an external MCP agent | In its language panel, use **Encargar a un agente externo**. Use the scoped handoff from the modal with `v2_get_studio_edition_context`, then call `v2_submit_studio_edition` and `v2_get_studio_edition_status`. |

### Backend and regression checks

- Check that preflight rejects an undeclared language and names the reason when an original lacks research, the A/B/C package, or a supported visual contract.
- Confirm that Nexa saves the original's revision and the requested edition list. Repeating the request through the web and MCP should return the same batch for that revision. Matching editions should be reused. Changes to the original require a fresh revision check.
- Confirm that the shared executor keeps working after the client disconnects. Check the per-edition state through editorial adaptation, production, and review. Test recovery from an interrupted task and inspect the state of each edition independently.
- For A/B/C, use one to five words per thumbnail. A supports up to three lines with its highlight contained in one line. C's accent must occur in its main text. On rejection, use the reported field and rule to correct the editorial submission before starting audio.
- For a numeric rejection, compare the original and the adapted sentence first. Where a spoken amount and its subunit are parsed separately, keep the exact value in Brazilian notation, such as `20,57 bolivianos por litro`. Keep the currency, unit, date, and attribution in the sentence. Verify how the voice reads the value and how the captions display it.
- On the authorized profile, inspect `languages/<locale>/active.json` and `languages/<locale>/revisions/<revision>/`. Check the script, transcript, audio, visuals, publishing data, and captured thumbnails. Atlas stores its native `scene.json` alongside the common edition files.
- Run the applicable server tests, including `test_edition_batches.py`, `test_mandarin_editions.py`, and `test_atlas_language_editions.py`. Run the MCP `test_language_editions.py` suite and the web `EditionBatch.test.tsx` and localization tests when changing those interfaces.
- Listen to a representative episode with a fluent reviewer. Compare the raw transcription with the aligned captions. Check pacing, abrupt pauses, names, figures, subtitle readability, and scene synchronization at every supported aspect ratio. Record the evidence, which transcription provider actually ran, and the approval state for the identity.
- Check the effective publication metadata in the modal after Nexa appends attribution. Its YouTube validation measures UTF-8 bytes. If the source and credit block alone exceeds the limit, keep the full attribution and leave publication blocked until the package has an approved way to accommodate it.

## Reference verification and handoff

In development, the Rough episode **Cómo funciona un código QR** reused its English and Brazilian Portuguese editions and produced both Mandarin editions. The two Mandarin revisions reached review with A/B/C thumbnails and byte-identical final MP3s. Atlas's English **Noticias de hoy, 25 de noviembre de 2026** reached review with Charon narration, localized scenes, and three thumbnails. The horizontal preview selected the English track and rendered a map frame.

For the same Atlas episode, the Brazilian Portuguese preflight and submission were tested in the web modal. Reopening the modal and selecting PT resumed tracking without submitting another language edition. The first run used the private Whisper worker. Its corrective revision, `rev-002`, reached review with Charon and Gemini TTS, local Whisper large-v3, a 147.57-second scene, and A/B/C covers. Both chart highlights follow the localized labels, and the map coordinates and camera centers match the original. The desktop and mobile previews loaded the Portuguese revision. The independent review found no final alignment discrepancies. It flagged names in the raw transcript for listening review and a 7,205-byte YouTube description against Nexa's 5,000-byte limit. The full sources and credits remain in the review package.

When handing the work to another chat, include the registered design ID, target locale, changed contracts, review status, effective voice and transcription provider, and links to the test revisions. State which checks used real audio and which used fixtures. Treat a public MCP deployment as a separate environment and verify its installed tools before reporting availability there.
