# Controlled Term Changelog

### Schema version 6

* Add `chemical_identifiers`, a list of PubChem Compound CIDs (`PUBCHEM:`), CAS Registry Numbers (`CAS:`) and InChIKeys (`INCHIKEY:`). Each identifier can belong to only one term, and a term can be looked up by any of them. Only ChEBI terms and terms without a `term_id` may carry it.
* `chemical_identifiers` numbers are written without leading zeros, and a CAS Registry Number must have a valid check digit, so the unique key catches every duplicate.
* Make `term_id` and `ontology_source` optional, each requiring the other. A term requires either `term_id`, or both `chemical_identifiers` and `name`, so a chemical without a ChEBI term can be submitted.
* Add `name`, required for terms without a `term_id` and not allowed with one. `term_name` and `summary` fall back to it.
* Remove CAS Registry Numbers from the `dbxrefs` regex. During upgrade a `CAS:` dbxref moves to `chemical_identifiers` on a ChEBI term and is preserved in `notes` on any other term, or when it has a leading zero or a wrong check digit.

### Schema version 5

* Update `aliases` regex to accept only `lattice:<ontology>_<term>` with lowercase letters, digits and single underscores (e.g. `lattice:uberon_liver`).
* Preserve `aliases` rejected by the updated regex in `notes` during upgrade.

### Schema version 4

* Update `aliases` regex to anchor at true end of input with `(?![\s\S])` rather than `$`.
* Update `aliases` regex to allow only single spaces between words.
* Update `aliases` regex to accept `shyam-prabhakar` prefix.
* Update `aliases` regex to accept `john-tsang` prefix.
* Update `aliases` regex to accept `silvia-domcke` prefix.
* Update `aliases` regex to accept `will-allen` prefix.
* Preserve `aliases` rejected by the updated regex in `notes` during upgrade.

### Schema version 3

* Anchor *dbxrefs* at true end of input with `(?![\s\S])` rather than `$`, rejecting trailing whitespace consistently across regex dialects.
* Require at least one dbxref when *dbxrefs* is submitted.
* Preserve *dbxrefs* rejected by the updated regex in *notes* during upgrade.

### Minor changes since schema version 2

* Extend ontology_source enum list to include ZFS.
* Update term_id regex to accept ZFS prefix.
* Update dbxrefs regex to accept CAS Registry Numbers.

### Schema version 2

* Remove `term_name` from stored properties; `term_name` is a calculated property only.

### Minor changes since schema version 1

* Update description to remove reference to experimental conditions.
* Add term_id as identifying property.

- Initial schema definition for controlled vocabulary terms from biological ontologies.
- Added support for `HANCESTRO` as a valid `ontology_source` and `term_id` prefix.
