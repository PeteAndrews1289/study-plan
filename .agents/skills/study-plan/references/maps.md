# Teach with an interactive map

Use a map when the learner can answer a question by locating, comparing or grouping real places. Identify the relationship, let the learner predict an outcome and change one comparison. If the goal is to remember names or follow a sequence, a retrieval question or [timeline](explorers.md#timeline) may be enough.

## Find and check places

1. From the installed skill folder, run `python scripts/atlas.py London` or `python scripts/atlas.py London --country Canada`. This prints candidate source records. Use exact names and country or area labels from the result. The search accepts fragments when there is no exact name. A lesson accepts only a full match, ignoring case, accent marks and spacing.
2. Check the area, region and point against the intended place. Include the record's decimal string `id` to resolve namesakes. The compiler checks all supplied identifiers together. If a place is missing or uncertain, use another suitable example or teach in text. Never invent an identifier, approximate a missing place with another city or send coordinates, URLs, HTML, code or geometry.
3. The offline atlas contains 7,342 representative Natural Earth place points, including towns, cities and a few stations and historic places. The country field is the source's area label. Names, administrative regions and political status can change. Verify relevant names, dates, historical boundaries and all other lesson claims using the [source guide](source-guide.md). A location match says nothing about the accuracy of a lesson note. Label fictional situations clearly.
4. A tutor restricted to a review packet must work only with supplied evidence and the offered schema. Use known place references or keep the original. Skip the map if you lack evidence. A chat-only tutor can give a text comparison from verified records and ask for a prediction. Do not claim to have checked a file or rendered an interaction without doing so.

## Author a map

This example uses a fictional book exchange. Ask which reader is closer to the dispatch desk and what changes if it moves. Put the object in `visual` on an ungraded [trace](workbook.md) with 1–12 text rows or as a one-stage [teaching option](adaptive-visuals.md). Budget the exploration, and reserve time for an unfamiliar check without the map.

```json
{
  "version": 2,
  "type": "map",
  "title": "A book between three readers",
  "description": "Three fictional readers exchange one book. Start in Osaka. Compare the distances to the other two cities, then choose another starting city.",
  "places": [
    {"name": "Osaka", "country": "Japan", "detail": "Aki has the book this week."},
    {"name": "Seoul", "country": "South Korea", "detail": "Ji has asked to read the book."},
    {"name": "Tokyo", "country": "Japan", "detail": "Ren will pass the book along after reading it."}
  ]
}
```

- Follow [the shared schema](visual.schema.json). Use 2–12 distinct records. Title length is at most 96 characters. Description and each detail are at most 360. Name and country are at most 96 each. Keep questions and answer keys out of the map.
- The first place is the initial distance origin. Selecting a marker or list row reveals its note. **Distance from** changes the origin for every row. Zoom follows the selected point. Mouse or touch dragging and arrow keys pan the zoomed map. **Fit** restores the full view. **Reset** also restores the original selection and origin.
- Give a text route through the same reasoning. The list supplies latitude, longitude and distance. The source disclosure includes all notes and record IDs. On dense maps use the list to select overlapping places. If the question depends on subtle differences, avoid rounded ties.
- Run `python scripts/visual_engine.py visual.json --stages 3` using the actual trace length. Then inspect the map, text notes and answer key. Keep any factual assessment linked to its own evidence. Interactions are temporary and ungraded. Assess a fresh task without the map, and check recall later when practical.

## Know the limits

The bundled public-domain [Natural Earth v5.1.2 release](https://github.com/nvkelso/natural-earth-vector/releases/tag/v5.1.2) supplies 1:10 million populated places and generalized 1:50 million land. The builder checks the atlas digest, projects WGS84 points onto a north-up cylindrical map and wraps the shortest longitude span. Small islands and detailed shoreline features may be absent. The display has no political boundaries. Distances are approximate great-circle kilometres between representative points on a sphere of radius 6,371 km. Read the numbers instead of measuring the display. Street locations, legal boundaries, travel times and navigation require other data and tools.
