# AEGIS Safe Sample Library

All Word files in this folder are synthetic test fixtures with no company or private data.

## Demo

1. In AEGIS, monitor **only** `sample-library/controlled`.
2. Create the trusted baseline.
3. To demonstrate a content change, copy one scenario file over the matching controlled filename (rename it to the controlled filename when indicated).
4. Run **Scan now** and open **Changes**.
5. For rename/move, rename or move one unchanged file within the `controlled` folder and scan again; it should keep the same document identity without fake text fragments.

Do not add `scenarios` as a monitored library; those are replacement fixtures for the demo.
