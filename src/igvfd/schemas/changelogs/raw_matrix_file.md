## Changelog for raw_matrix_file.json

### Minor changes since schema version 6

* Extend `genome_assembly` enum list with 19 assemblies for non-model species, the references the Biohub pipeline uses: the NCBI accession for 17 of them (`GCF_` RefSeq, or `GCA_` GenBank for `GCA_048537945.1`), and `lab_assembled_sackow_v01` and `lab_assembled_platynereis_v01` for two lab-built assemblies not deposited at NCBI. Add `enum_descriptions` giving each value's organism and assembly name.
* Add calculated property `geo_file_name`: the name under which the file is submitted to GEO, built from the GroupID and sample folders of a Cell Ranger output path (`processed/cellranger`) and the file name, joined with `_`. Absent for any other path.
* Make the inherited `s3_uri` immutable with `requestMethod: POST`: it is set when the file is created, and a PATCH or PUT that changes it, or adds it to a file that has none, is rejected. Resending the stored value is still accepted.
* Add optional `md5sum`, a lowercase hex MD5 of the file content, not allowed when `no_file_available` is true. This is not the `md5sum` removed in schema version 3: it is optional, and missing values are flagged by an ERROR audit rather than rejected.
* Anchor the inherited `crc64nvme_base64` pattern at the true end of input with `(?![\s\S])` rather than `$`, so a value with a trailing newline is rejected.

### Schema version 6

* Update `aliases` regex to anchor at true end of input with `(?![\s\S])` rather than `$`.
* Update `aliases` regex to allow only single spaces between words.
* Update `aliases` regex to accept `shyam-prabhakar` prefix.
* Update `aliases` regex to accept `john-tsang` prefix.
* Update `aliases` regex to accept `silvia-domcke` prefix.
* Update `aliases` regex to accept `will-allen` prefix.
* Preserve `aliases` rejected by the updated regex in `notes` during upgrade.

### Schema version 5

* Require `samples`.

### Minor changes since schema version 5

* Define `feature_counts` `feature_type` enum list on the raw matrix file profile.
* Extend `feature_counts` `feature_type` enum list to include "hash oligo".
* Extend `file_format` enum list to include `mtx`.
* Extend `genome_assembly` enum list to include `GRCz11`.
* Update inherited `file_size` and `crc64nvme_base64` comments from file profile.

### Schema version 4

* Add `software`.
* Add `genome_assembly`.
* Add `is_multiplexed`.
* Extend `file_format` enum list to include `h5ad`.

### Schema version 3

* Remove md5sum.

### Minor changes since schema version 2

* Remove duplicate `matrix_file_sets` definition from the JSON profile.
* Update `matrix_file_sets` calculated property schema metadata on the type class.
* Extend `feature_keys` enum list to include "crispr guide ID".
* Extend `feature_keys` enum list to include "hash oligo".
* Extend `feature_counts` `feature_type` enum list to include "guide capture".
* Add `samples`.

### Schema version 2

* Bump schema version for inherited `crc64nvme_base64` requirement from file profile when file is available.

### Minor changes since schema version 1

* Add calculated property `matrix_file_sets`.
* Add shared matrix metadata fields via `mixins.json#/matrix_shared`.
* Add `feature_keys`.
* Add `observation_count`.
* Add `feature_counts`.

### Schema version 1

* Initial release
