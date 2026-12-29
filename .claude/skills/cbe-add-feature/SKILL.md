---
name: cbe-add-feature
description: Add a new kind of detail to CBE characters (a new face slider, hair style, garment, accessory, skin mark or profile word) across schema, profile vocabulary, Blender and tests. Use when changing the engine itself, not when making a character.
---

# Add a character feature

Each feature lives in one module, and each layer only talks to the next:

| Layer | File | Add |
| --- | --- | --- |
| Words | `src/authoring/vocab.cjs` | the phrase and the numbers it means |
| Background → profile | `src/authoring/profile.cjs` | when the feature is chosen, with a `reasons` line |
| Profile → character | `src/authoring/generate.cjs` | the mapping to character fields |
| Fields | `src/features/<area>.cjs` (face, figure, grooming, outfit) | the default, the range and the error text in `normalise` |
| Blender: painted | `blender/people.py` | a masked colour layer in rest space |
| Blender: geometry | `blender/wear.py` | an object parented or rigid to the rig |

## Rules
- **Defaults draw nothing new.** A feature at its default must add no shader nodes and no objects, and `look()` strips it. That way `ace`, `juno` and `rook` keep their look hashes and approvals. Check with `node scripts/cbe.cjs list`.
- MakeHuman targets come from the installed MPFB: `<mpfb>/data/targets/<group>/<name>.target.gz`. Name only targets that exist.
- Every new field gets a default, a range, error text, a README line and a test in `tests/authoring.test.cjs` or `tests/schema.test.cjs`.
- If existing characters would change, raise `LOOK_VERSION`; every character then needs a new draft and approval.
- Draft one character that uses the feature and look at the sheet before calling it done. Update `docs/ARCHITECTURE.md` when a flow or file changes.
