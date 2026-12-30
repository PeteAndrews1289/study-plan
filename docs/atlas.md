# Where the map data comes from

Study Plan ships an [offline atlas](../.agents/skills/study-plan/assets/atlas.json) derived from [Natural Earth Vector v5.1.2](https://github.com/nvkelso/natural-earth-vector/releases/tag/v5.1.2). The [Natural Earth terms](https://www.naturalearthdata.com/about/terms-of-use/) place the map data in the public domain. The workbook needs no tile service, API key or location permission.

| Layer | Pinned input | Contents |
| --- | --- | --- |
| Populated places, 1:10 million | [GeoJSON](https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/ne_10m_populated_places.geojson) · [version 5.1.2](https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/10m_cultural/ne_10m_populated_places.VERSION.txt) | 7,342 named points, including some historic places and research stations |
| Land, 1:50 million | [GeoJSON](https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/ne_50m_land.geojson) · [version 4.1.0](https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/50m_physical/ne_50m_land.VERSION.txt) | 1,421 exterior rings and one interior ring for the Caspian Sea |

## Choose the intended place

From the repository root, run the [lookup tool](../.agents/skills/study-plan/scripts/atlas.py) to inspect matching locations.

```sh
python .agents/skills/study-plan/scripts/atlas.py London
python .agents/skills/study-plan/scripts/atlas.py London --country "United Kingdom"
```

Check the name, area, region and coordinates before copying the record ID into the lesson. The atlas includes several Londons. Even a full name and region can be ambiguous. Natural Earth has two nearby records for Bandar Lampung, Indonesia. If the choice affects the lesson and cannot be resolved, choose a different example or omit the map.

## What the atlas can establish

- **Location.** Each key is a Natural Earth `NE_ID`. Values follow the order `[NAME, ADM0NAME, ADM1NAME or "", longitude, latitude]`. The coordinates come from each GeoJSON point's WGS 84 geometry in longitude-first order (CRS84). Separate coordinate attributes can differ from that geometry. The build uses them only to detect gross extraction errors.
- **Area labels.** The workbook field `country` carries the source's area label. It can refer to a territory or disputed area. Region names may be dated or inaccurate. For example, the source lists Wellington, New Zealand under Manawatu-Wanganui, while the [regional council](https://ltp.gw.govt.nz/our-plan-2/our-region/) includes the city in Greater Wellington. One explicit correction applies to Wanaka, ID `1159151731`. The builder checks the record and replaces the typo `Necw Zealand` with its `SOV0NAME` value, `New Zealand`. Other labels are preserved as published. At lookup time the compiler removes an invisible trailing left-to-right mark from the two Granada names so both match ordinary typed text.
- **Scale.** Use these representative points and generalized coastlines for regional or world comparisons. A small island can be missing, and a coastal point can appear offshore. The display uses an equirectangular projection with a standard parallel chosen for the view. Distance estimates follow the shortest arc on a 6,371 km sphere between the source points, rounded to the nearest kilometre. The calculation uses the original coordinates, independent of zoom or map scale. Use dedicated sources for street locations, navigation, travel times and precise measurements.
- **Lesson claims.** A matching ID verifies which source point was used. Check historical events, current names, boundaries, administrative status and subject-specific assertions separately against appropriate sources. Map position alone cannot establish them.

## Reproduce the atlas

The [builder](../tools/build_atlas.py) uses the Python standard library. To compare the shipped file against a fresh download of the two pinned inputs, run the following command.

```sh
python tools/build_atlas.py --download --check
```

For an offline check, save both linked GeoJSON files unchanged in the same directory, retaining their original filenames.

```sh
python tools/build_atlas.py --sources path/to/geojson --check
```

Omit `--check` to rebuild the bundled file, or add `--output path/to/atlas.json` to write a separate copy. The builder checks each source's SHA-256 before parsing, verifies coordinate order and bounds, rejects duplicate place IDs, and checks that the land rings close without jumping across the antimeridian. The atlas preserves all points and ring vertices. Its compact UTF-8 JSON ends with one LF.

The bundled file's SHA-256 is `3cf8af865ac5051c6bda0a7976dea45a0d56f92999e5a2265f32a8d27e08d0d7`. The compiler checks that fingerprint before using the atlas. For a new release, review changes to IDs, coordinates, area labels, versions and spelling corrections before updating the pins. Rebuild affected workbooks and verify their maps and answer keys.
