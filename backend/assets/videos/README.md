# Pre-Baked NotebookLM Video Overviews

Drop `.mp4` Video Overviews exported from Google NotebookLM into this folder (`backend/assets/videos/`) and register keyword mappings in `manifest.json`.

- Any **preset syllabus node** whose title matches a keyword in `manifest.json` (and whose `.mp4` exists here) streams the NotebookLM video directly in the studio.
- Any **dynamic or remedial node** automatically falls back to the **Explainer Agent**, generating live Mermaid + Concept Slide Walkthroughs in real time.
