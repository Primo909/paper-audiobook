# Paper Audiobook Project Context

- **GitHub Repo / Pages URL:** https://primo909.github.io/paper-audiobook/
- **RSS Feed URL (AntennaPod):** https://primo909.github.io/paper-audiobook/feed.xml
- **License:** Creative Commons Attribution 4.0 International (CC BY 4.0) — https://creativecommons.org/licenses/by/4.0/
- **Current Structure:**
  - `podcast.json`: Channel config (title, URLs, CC BY 4.0 description, copyright, cover image).
  - `generate_feed.py`: Scans `episodes/*/`, generates each episode's `chapters.json`, root `feed.xml`, and minimal zero-CSS `index.html`.
  - `feed.xml`: RSS 2.0 feed with iTunes, Podcasting 2.0 (`podcast:chapters`), and Podlove Simple Chapters (`psc:chapters`).
  - `index.html`: Minimal no-CSS page with title, RSS link, and AntennaPod subscribe link.
  - `paper-audiobook-cover.png`, `paper-audiobook-cover.svg`: Podcast cover art.
  - `episodes/2020_09_14_learning_to_simulate_complex_physics/`:
    - `metadata.json`: Episode metadata, chapters, figures, and Table 1 data.
    - `description.md`: Episode summary Markdown.
    - `chapters.json`: Generated Podcasting 2.0 chapter markers.
    - `figure-1.png`, `figure-2.png`: Extracted figures for arXiv:2002.09405v2 (v2 dated 2020-09-14).
- **Placeholder Audio:** https://dn710802.ca.archive.org/0/items/memory_rm_librivox/memoryhowtouseit_01_atkinson.mp3
- **Next Steps:**
  - Replace placeholder MP3 with Kokoro TTS (`af_heart`) 48 kbps mono MP3 with embedded ID3 chapter tags.
