# WNE Visual Archive 2.6 — Visual discovery and source guide

- Larger gallery/discovery imagery and responsive photographic cards. Existing local 640px thumbnails remain unchanged; originals can be inspected/downloaded.
- Wikimedia Commons catalog requests 960px previews; Art Institute requests 1000px previews; LOC chooses the largest listed image URL. Actual remote resolutions depend on the provider.
- Ten-minute in-memory metadata response cache; public catalog calls now have 7-second per-provider timeout. Live providers are still contacted in parallel. No binary media cached or originals downloaded.
- Added /api/jfk/source-guide with 14 curated specialist research catalogs, explicit access labels, and UI panel. Links are not falsely described as live crawlers.
- v2.6 fixes version label.

## Known limits
External images may remain slow due to remote hosts; a larger URL is not necessarily a high-quality original. Archive.org item thumbnails can be low resolution and are never claimed to be originals. Image provenance and usage rights need human review. Network-dependent catalogs cannot be tested fully offline. Existing data is never overwritten.

## Windows upgrade
Stop 2.5, back up its entire data directory, extract 2.6 separately, and point WNE_ARCHIVE_DATA to your existing data directory only after backup. Run START-WINDOWS.bat; check /health and /api/system/status. Roll back by stopping 2.6 and restarting 2.5 with the backed-up data.
