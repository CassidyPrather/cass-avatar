# Textures for `cass-rigged-clothes.blend`

The Blender file links these by relative path instead of packing them, so the
.blend stays small and Git can diff the images.

| Files | Used by | Source |
| --- | --- | --- |
| `Shorts_Baked_Color.png`, `shorts_*_v8.png` | the shorts (baked colour, AO and shading; the stitching and pocket overlays from `blender/scripts/make_shorts_overlays.py`) | made for Cass |
| `cotton_jersey_*`, `ribbed_corduroy_*`, `denim_fabric_03_*`, `gingham_check_*` | sweater, socks, skirt, denim | Poly Haven, CC0 |
| `Cloth_*`, `Body_*` | boots | CoatSet (Shimae WorkShop), CC0. `Cloth_MetalMask.png` was re-saved losslessly (100 MB to 0.3 MB) |
| `hair_highlights.png`, `texture_V*` | hair, ears, tail | made for Cass |
| `head_reference_*` | reference images only | made for Cass |

The body atlas (`cass-atlas*.png`) is not duplicated here: the file points at
`Packages/net.wirenook.cass/Textures/`.
