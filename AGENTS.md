# MAXIV-EXACT

EXACT is a scientific Python application for processing and interpreting X-ray absorption spectra and fluorescence maps.

- **Scientific behavior.** Preserve equations, defaults, calibration, energy scales, units, normalization, array alignment, and data provenance. Agree on consequential changes to scientific behavior, assumptions, or analysis methods before implementation. Discuss limitations for new methods and validate numerical results and data integrity against suitable reference cases when the change can affect them.

- **Architecture and GUI.** Keep numerical processing, data management, and presentation separate. Reuse existing functionality wherever practical. Prefer focused modules with clear responsibilities and avoid excessive module growth, duplicated implementations, unnecessary abstractions, and unrelated refactoring. Follow established PyQt6 patterns and preserve workflows, session persistence, and data transfer unless a change is explicitly agreed.

- **Data integrity and compatibility.** Preserve user-generated data, numerical arrays, metadata, and provenance when changing persistent data formats. Maintain backward compatibility wherever practical. Agree on incompatible format changes and migration strategies before implementation. Verify migrated data before replacing original files, and avoid silent data loss or modification.

- **Testing and verification.** Run relevant existing tests and verify affected workflows, including practical GUI checks where appropriate. Add focused regression tests when they provide meaningful protection against scientific, data-integrity, or functional regressions. Avoid unnecessary test-suite growth. Report verification results and any limitations.

- **External resources and distribution.** Distinguish between bundled package resources, user-generated data, and independently maintained external resources. Respect their access, modification, licensing, and distribution requirements. Do not commit or include resources with restricted or unresolved redistribution rights in public repositories or release artifacts without explicit approval. Ensure optional external resources do not become unintended application dependencies.

- **Help.** Update the affected Help sections when user-facing workflows, controls, or scientific interpretation change. Keep scientific explanations consistent with the implementation.

- **Local setup.** Use the existing conda environment and confirm the interpreter before running the app, tests, or builds. Preserve the editable installation and the `exact` entry point. Use the README for Qt installation guidance. Coordinate edits to the shared network checkout to avoid conflicts and report network-drive Git failures before attempting recovery.

- **Branches and checkpoints.** Keep `main` aligned with the latest official release and use the active development branch for ongoing work. Keep accepted checkpoints recoverable. Consult [RELEASING.md](RELEASING.md) when recording or returning to a checkpoint, auditing a release, preparing artifacts, publishing, or cleaning up a release branch.
