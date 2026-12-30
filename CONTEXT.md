# Paper Audiobook Project Context

- **GitHub Repo / Pages URL:** https://primo909.github.io/paper-audiobook/
- **RSS Feed URL (AntennaPod):** https://primo909.github.io/paper-audiobook/feed.xml
- **Current Structure:**
  - `feed.xml`: RSS 2.0 feed with iTunes, Podcasting 2.0 (`podcast:chapters`), and Podlove Simple Chapters (`psc:chapters`).
  - `chapters.json`: Podcasting 2.0 chapter markers (`Intro` 0%, `Body` 15%, `End` 75% on illustrative 20:00 track).
  - `index.html`: Static webpage with audio player, chapter buttons, Figure 1 & 2, and full Table 1 (16 domains).
  - `figure-1.png`, `figure-2.png`: Extracted figures for arXiv:2002.09405v2.
- **Placeholder Audio:** https://dn710802.ca.archive.org/0/items/memory_rm_librivox/memoryhowtouseit_01_atkinson.mp3
- **Next Steps:**
  - Build a Python script (`generate_feed.py`) to auto-generate `feed.xml`, `chapters.json`, and `index.html` from `metadata.json` + `description.md` + MP3 duration/byte size.
  - Replace placeholder MP3 with Kokoro TTS (`af_heart`) 48 kbps mono MP3 with embedded ID3 chapter tags.
