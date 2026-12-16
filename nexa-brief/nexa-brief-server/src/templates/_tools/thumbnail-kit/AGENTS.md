# Thumbnail authoring for Nexa Brief

Apply this guide when authoring thumbnail recipes inside this kit.

## Start with the assigned scope

1. Read the recipe, variant, or example schema in `schemas/` and one example from the assigned collection.
2. Look up the canonical category and design IDs in Nexa. For example, Archive 35 uses category `node_history` and design `pelicula`.
3. Open the selected base, its guide, and the target identity. Consult the renderer only when the requested artwork needs a drawing capability outside the current layer types.

Use English for module filenames, code identifiers and schema keys. Keep established Nexa IDs stable. Titles and other visible copy use the episode language.

## Choose what to add

| Request | Authoring change |
| --- | --- |
| Use a composition with different text or images | Add example or episode inputs for the existing recipe. |
| Apply a channel's colors, fonts, or brand mark | Reference its identity. Add a design identity override when the design needs distinct defaults. |
| Move, add or remove layers for one category | Add a category-scoped variant under the existing base. |
| Apply layout changes to a single design | Add a variant scoped to both the canonical category and design. |
| Create a new composition | Add a base, a guide and a working example. Reuse supported layer types. |

## Add a category

1. Add `data/collections/<category_id>.json` and register the recipe in `data/index.json` using the registered category ID. Set the default identity, the visibility of shared recipes for selection, and the option count. Start with two options unless the product configuration calls for three.
2. Add `data/identities/<category_id>.json` with the palette, font roles and brand mark. Reference the established style and resources for the category.
3. Register the first useful recipe by reference. A category-wide variant belongs at `data/recipes/<base_id>/variants/<category_id>/default.json`.
4. Supply a matching sample in `data/examples/<category_id>/`. Give it a stable reference to the selected recipe and use resource IDs for its media.
5. Validate the compiled catalog for that category and render the sample at its declared aspect ratio.

## Extend a design inside a category

1. Reuse the category identity when it fits. A design that needs its own colors or fonts can add an override in the category identity file.
2. For a layout change, write `data/recipes/<base_id>/variants/<category_id>/<design_id>.json`. Reference a specific base revision and patch layers by stable ID. Supply a guide override if the variant requires different inputs.
3. Add the sample to `data/examples/<category_id>/<design_id>/`. The variant scope determines which design sees it. Use the existing design definition for an optional explicit recipe preference.
4. Check discovery in the intended design and another design in the category. A design-scoped variant is available in its declared scope. Category-wide and shared recipes follow the collection's selection policy.

The effective recipe combines a versioned base, the category and design identity, one selected variant, and validated episode inputs. The catalog and resolved recipes come from the authoring files. From the server root, run `PYTHONPATH=. .venv/bin/python scripts/build_thumbnail_previews.py` to verify authoring and prepare missing preview images. Preserve existing recipe IDs and alias imported IDs when normalizing older packages.

For automatic selection of a recipe family, prefer the design-scoped variant, then the category-scoped variant, then the shared base when the collection permits it. An explicit recipe ID takes priority after scope and format validation.

## Deliver and verify

- Provide the recipe or variant, its guide, one valid example, and the resource references it needs. Resolve examples against registered demos or approved resources. Use the active profile for private media and draft resources.
- Confirm that the catalog returns the recipe, scope, supported formats, and required fields. Confirm that a replacement headline or asset renders through the same component.
- Inspect the example at full size and at 320 px wide. Check cropping, text overflow, contrast and image attribution. Compare a migrated design with its approved reference using the same renderer, fonts and assets.
- Check that a video with two proposals can preview and select A or B. When testing an enabled third option, verify that C uses the same flow. Verify that the selected preview is the image retained for the recording package.
- Record the changed files, the recipe and base revisions, and the previews used for verification. End the authoring task with the validated component and sample.
