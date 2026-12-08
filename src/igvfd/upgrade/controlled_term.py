import re

from snovault.upgrader import upgrade_step

from ..cas import cas_check_digit_is_valid
from .aliases import preserve_invalid_aliases
from .dbxrefs import preserve_invalid_dbxrefs


# The dbxrefs pattern as of controlled_term 3, frozen for the released 2->3 step. A
# released step is historical, so this value must not be edited to track a later schema
# change: doing so would retroactively alter which values it strips.
CONTROLLED_TERM_DBXREF_PATTERN_V3 = re.compile(
    r'^(PMID:[0-9]+|DOI:10\.[0-9]+/.+|CAS:\d{2,7}-\d{2}-\d)(?![\s\S])'
)


# The dbxrefs pattern as of controlled_term 6, which moved CAS Registry Numbers to
# chemical_identifiers. When controlled_term.json's pattern next changes, freeze this
# constant under a versioned name for the 5->6 step and add a new constant for the new
# step. See test_controlled_term_upgrade_dbxref_pattern_matches_schema.
CONTROLLED_TERM_DBXREF_PATTERN = re.compile(
    r'^(PMID:[0-9]+|DOI:10\.[0-9]+/.+)(?![\s\S])'
)


# A ChEBI term_id, as the chemical_identifiers dependency of controlled_term 6 tests it.
CONTROLLED_TERM_CHEBI_TERM_ID_PATTERN = re.compile(r'^CHEBI[:_]')


# A CAS Registry Number as chemical_identifiers accepts it in controlled_term 6: ASCII
# digits, no leading zero, and a valid check digit, which _is_chemical_identifier_cas
# also tests. See test_controlled_term_upgrade_chemical_cas_pattern_matches_schema.
CONTROLLED_TERM_CHEMICAL_CAS_PATTERN = re.compile(r'^CAS:[1-9][0-9]{1,6}-[0-9]{2}-[0-9](?![\s\S])')


def _is_chemical_identifier_cas(dbxref):
    if not CONTROLLED_TERM_CHEMICAL_CAS_PATTERN.search(dbxref):
        return False
    return cas_check_digit_is_valid(dbxref[len('CAS:'):])


# The ControlledTerm aliases pattern as of controlled_term 5: lattice:<ontology>_<term>,
# lowercase letters, digits and single underscores only. Historical once released, like
# the constant above; see test_controlled_term_upgrade_alias_pattern_matches_schema.
CONTROLLED_TERM_ALIAS_PATTERN = re.compile(
    r'^lattice:[a-z0-9]+(?:_[a-z0-9]+)+(?![\s\S])'
)


@upgrade_step('controlled_term', '1', '2')
def controlled_term_1_2(value, system):
    value.pop('term_name', None)


@upgrade_step('controlled_term', '2', '3')
def controlled_term_2_3(value, system):
    preserve_invalid_dbxrefs(value, CONTROLLED_TERM_DBXREF_PATTERN_V3)


@upgrade_step('controlled_term', '3', '4')
def controlled_term_3_4(value, system):
    preserve_invalid_aliases(value)


@upgrade_step('controlled_term', '4', '5')
def controlled_term_4_5(value, system):
    # Stage 1 of DB2-84 added a compliant alias to every stored term before this step was
    # released, so it removes only the legacy aliases; they stay readable in notes.
    preserve_invalid_aliases(value, CONTROLLED_TERM_ALIAS_PATTERN)


@upgrade_step('controlled_term', '5', '6')
def controlled_term_5_6(value, system):
    # CAS Registry Numbers moved from dbxrefs to chemical_identifiers, which only ChEBI
    # terms and terms without a term_id may carry. Every stored term has a term_id, so a
    # CAS number on a ChEBI term moves across and one on any other term goes to notes.
    # A CAS number chemical_identifiers rejects (a leading zero or a wrong check digit)
    # stays behind in dbxrefs, which no longer accepts CAS, so it goes to notes too.
    dbxrefs = value.get('dbxrefs') or []
    cas_numbers = [dbxref for dbxref in dbxrefs if _is_chemical_identifier_cas(dbxref)]
    if cas_numbers and CONTROLLED_TERM_CHEBI_TERM_ID_PATTERN.search(value.get('term_id', '')):
        identifiers = value.setdefault('chemical_identifiers', [])
        identifiers.extend(cas for cas in cas_numbers if cas not in identifiers)
        value['dbxrefs'] = [dbxref for dbxref in dbxrefs if dbxref not in cas_numbers]
    preserve_invalid_dbxrefs(value, CONTROLLED_TERM_DBXREF_PATTERN)
