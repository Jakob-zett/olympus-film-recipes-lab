# LightSnow E-M10 II / E120 primary-source archive check

**Checked:** 2026-11-04  
**Scope:** read-only web/archive and public GitHub metadata only. No camera, USB, SD-card, firmware download, or hardware operation was performed.

## Target

- Original-author URL: <http://lightsnowdev.com/Olympus/OMD/OMD-E-M10II-firmware-flash.html> (HTTPS equivalent also checked)
- Claimed author/domain lead: Jonathan Schwarzenboeck / LightSnowDev
- Model target: Olympus OM-D E-M10 Mark II (E120)

## Targeted attempts (maximum two paths)

1. **Archive path — original model page**
   - Wayback availability for the exact HTTP URL, queried with `timestamp=20210105`, returned only one “closest” capture: `20250819122541` (the HTTPS variant returned the same result).
   - Fetching that capture’s archived HTML showed a domain-parking page (`window.park`), not the LightSnow article; its HTTP 200 status is therefore not evidence of the original instructions.
   - Exact CDX metadata query, restricted to successful HTML captures through `20221231` and digest-collapsed, returned `[]`.
   - Result: no genuine archived primary HTML, publication date, E120 filename, or SD-card path was recovered.

2. **Original-author code/archive path — public GitHub**
   - GitHub code search scoped to `LightSnowDev` for `E-M10II firmware flash Olympus`.
   - GitHub public-repository listing/search for owner/name `LightSnowDev`.
   - **Status:** successful read-only queries, zero results for both code and repositories.
   - Result: no public LightSnowDev repository/file was available to prove the page’s model-specific instructions or provenance.

## Evidence boundary

Search-indexed Reddit discussion independently repeats the LightSnow URL and describes an E-M10 Mark II SD-card attempt, but it is secondary, user-generated evidence and is not used to establish the original page’s filename, folder path, or author instructions. It must remain separate from any custom-modified firmware acceptance or recovery claim.

**Conclusion:** this pass did not recover a primary, model-specific LightSnow archive/source proving an E120 filename or stock SD-card path. The result is `unavailable`, not evidence that the procedure did or did not work.
