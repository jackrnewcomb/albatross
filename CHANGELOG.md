# Changelog

All notable changes to this project will be documented in this file.

## 0.2.1

### Fixed

- Renamed the PyPI distribution to `albatross-marine` because the `albatross`
  distribution name belongs to an unrelated project. The Python import remains
  `albatross`.
- Updated installation instructions and optional plotting dependency guidance
  to use the new distribution name.

## 0.2.0

### Changed

- Fixed `first_limiting_resource` so the first battery or storage limit is
  preserved instead of being overwritten by later exhaustion.
- Implemented storage overflow handling with the `discard_overflow=True` option.
- Added cumulative `storage_discarded_mb` reporting to simulation summaries and
  result metadata.
- Updated the public API documentation for storage overflow behavior.
- Incremented the package and module version to `0.2.0`.

### Validation

- Added focused battery-first, storage-first, simultaneous-exhaustion, and
  overflow regression coverage.
- Added a versioned synthetic battery-and-storage benchmark fixture with a
  documented replay command.

### Known limitations

- Coulomb counting remains an estimate, not a measured state-of-charge model.
- The synthetic benchmark does not establish real-world predictive accuracy.
- Probabilistic recovery, vessel logistics, route planning, and weather
  scenarios remain outside v0.2 scope.
