# Configs removed on 2026-12-23, to keep the POC to four

The POC keeps one config per SHAPE, so each one teaches something different:

| kept | shape |
|---|---|
| `amfi_sif_ter` | an API (JSON, paginated) |
| `rbi_current_rates` | text only — flatten the page, read it with regex |
| `cams_idcw` | selectors to NAVIGATE, text+regex to EXTRACT |
| `taurus_aaum_download` | a selector finds a file link, the engine downloads it |

These were working sources, not broken ones. They were removed only because
they duplicated a shape already covered. This project is not under git, so
they are moved here rather than deleted: copy one back into
`configs/sources/` and it runs again unchanged.

Removed: amfi_sif_nav, taurus_aaum_index, nse_corp_bonds, nse_all_indices,
zerodha_addendums, sundaram_scheme_mergers, bse_index_archive,
asiaindex_values, demo_repair.
