import re

import pytest
from snovault.schema_utils import load_schema

# Distinguishes an absent dbxrefs key from an explicit null.
ABSENT_DBXREFS = object()


def test_controlled_term_upgrade_1_2_removes_term_name(upgrader):
    value = {
        'schema_version': '1',
        'term_id': 'CL:0000001',
        'ontology_source': 'CL',
        'term_name': 'legacy stored label',
        'status': 'current',
    }
    result = upgrader.upgrade(
        'controlled_term', value, current_version='1', target_version='2'
    )
    assert result['schema_version'] == '2'
    assert 'term_name' not in result


def test_controlled_term_upgrade_1_2_without_term_name(upgrader):
    value = {
        'schema_version': '1',
        'term_id': 'CL:0000002',
        'ontology_source': 'CL',
        'status': 'current',
    }
    result = upgrader.upgrade(
        'controlled_term', value, current_version='1', target_version='2'
    )
    assert result['schema_version'] == '2'
    assert 'term_name' not in result


# The ControlledTerm dbxrefs pattern as released with controlled_term 3.
CONTROLLED_TERM_DBXREF_PATTERN_V3_AS_RELEASED = (
    r'^(PMID:[0-9]+|DOI:10\.[0-9]+/.+|CAS:\d{2,7}-\d{2}-\d)(?![\s\S])'
)

# The ControlledTerm dbxrefs pattern as released with controlled_term 6.
CONTROLLED_TERM_DBXREF_PATTERN_AS_RELEASED = (
    r'^(PMID:[0-9]+|DOI:10\.[0-9]+/.+)(?![\s\S])'
)


def test_controlled_term_upgrade_dbxref_pattern_is_frozen():
    from igvfd.upgrade.controlled_term import (
        CONTROLLED_TERM_DBXREF_PATTERN,
        CONTROLLED_TERM_DBXREF_PATTERN_V3,
    )

    assert CONTROLLED_TERM_DBXREF_PATTERN_V3.pattern == CONTROLLED_TERM_DBXREF_PATTERN_V3_AS_RELEASED, (
        'The released 2->3 step must keep stripping exactly what it stripped on release. '
        'Add a new constant and step rather than editing this one.'
    )
    assert CONTROLLED_TERM_DBXREF_PATTERN.pattern == CONTROLLED_TERM_DBXREF_PATTERN_AS_RELEASED, (
        'The released 5->6 step must keep stripping exactly what it stripped on release. '
        'Add a new constant and step rather than editing this one.'
    )


def test_controlled_term_upgrade_dbxref_pattern_matches_schema():
    from igvfd.upgrade.controlled_term import CONTROLLED_TERM_DBXREF_PATTERN

    schema = load_schema('igvfd:schemas/controlled_term.json')
    assert CONTROLLED_TERM_DBXREF_PATTERN.pattern == schema['properties']['dbxrefs']['items']['pattern'], (
        'controlled_term.json dbxrefs pattern changed. Freeze the current constant under '
        'a versioned name for the released step, add a new constant plus step, and point '
        'this test and CONTROLLED_TERM_DBXREF_PATTERN_AS_RELEASED at the new constant.'
    )


def test_controlled_term_upgrade_chemical_cas_pattern_matches_schema():
    from igvfd.upgrade.controlled_term import CONTROLLED_TERM_CHEMICAL_CAS_PATTERN

    schema = load_schema('igvfd:schemas/controlled_term.json')
    pattern = schema['properties']['chemical_identifiers']['items']['pattern']
    prefix, suffix = '^(', ')(?![\\s\\S])'
    assert pattern.startswith(prefix) and pattern.endswith(suffix)
    branches = pattern[len(prefix):-len(suffix)].split('|')
    cas_branches = [branch for branch in branches if branch.startswith('CAS:')]
    assert CONTROLLED_TERM_CHEMICAL_CAS_PATTERN.pattern == f'^{cas_branches[0]}(?![\\s\\S])', (
        'The CAS branch of controlled_term.json chemical_identifiers changed. Freeze the '
        'current constant under a versioned name for the released 5->6 step, add a new '
        'constant plus step, and point this test at the new constant.'
    )


def test_controlled_term_upgrade_2_3_keeps_valid_dbxrefs(upgrader):
    value = {
        'schema_version': '2',
        'dbxrefs': ['PMID:12345678', 'CAS:50-00-0', 'DOI:10.1234/test'],
        'notes': 'Existing context.',
    }
    result = upgrader.upgrade('controlled_term', value, current_version='2', target_version='3')
    assert result['schema_version'] == '3'
    assert result['dbxrefs'] == ['PMID:12345678', 'CAS:50-00-0', 'DOI:10.1234/test']
    assert result['notes'] == 'Existing context.'


def test_controlled_term_upgrade_2_3_preserves_invalid_dbxrefs_in_notes(upgrader):
    value = {
        'schema_version': '2',
        'dbxrefs': ['PMID:12345678', 'PMID:12345678\n', '50-00-0'],
    }
    result = upgrader.upgrade('controlled_term', value, current_version='2', target_version='3')
    assert result['dbxrefs'] == ['PMID:12345678']
    assert result['notes'] == (
        'Legacy dbxrefs removed during schema upgrade: PMID:12345678\n, 50-00-0.'
    )


def test_controlled_term_upgrade_2_3_note_satisfies_notes_schema(upgrader):
    notes_pattern = re.compile(
        load_schema('igvfd:schemas/controlled_term.json')['properties']['notes']['pattern']
    )
    result = upgrader.upgrade(
        'controlled_term',
        {'schema_version': '2', 'dbxrefs': ['not-an-identifier']},
        current_version='2',
        target_version='3',
    )
    assert 'dbxrefs' not in result
    assert notes_pattern.search(result['notes']), repr(result['notes'])


@pytest.mark.parametrize('dbxrefs', [ABSENT_DBXREFS, None, []])
def test_controlled_term_upgrade_2_3_without_dbxrefs_does_not_add_notes(upgrader, dbxrefs):
    value = {'schema_version': '2'}
    if dbxrefs is not ABSENT_DBXREFS:
        value['dbxrefs'] = dbxrefs
    result = upgrader.upgrade('controlled_term', value, current_version='2', target_version='3')
    assert 'dbxrefs' not in result
    assert 'notes' not in result


# The ControlledTerm aliases pattern as released with controlled_term 5.
CONTROLLED_TERM_ALIAS_PATTERN_AS_RELEASED = r'^lattice:[a-z0-9]+(?:_[a-z0-9]+)+(?![\s\S])'


def test_controlled_term_upgrade_alias_pattern_is_frozen():
    from igvfd.upgrade.controlled_term import CONTROLLED_TERM_ALIAS_PATTERN

    assert CONTROLLED_TERM_ALIAS_PATTERN.pattern == CONTROLLED_TERM_ALIAS_PATTERN_AS_RELEASED, (
        'The released 4->5 step must keep removing exactly what it removed on release. '
        'Add a new constant and step rather than editing this one.'
    )


def test_controlled_term_upgrade_alias_pattern_matches_schema():
    from igvfd.upgrade.controlled_term import CONTROLLED_TERM_ALIAS_PATTERN

    schema = load_schema('igvfd:schemas/controlled_term.json')
    assert CONTROLLED_TERM_ALIAS_PATTERN.pattern == schema['properties']['aliases']['items']['pattern'], (
        'controlled_term.json aliases pattern changed. Freeze the current constant under a '
        'versioned name for the released step, add a new constant plus step, and point this '
        'test and CONTROLLED_TERM_ALIAS_PATTERN_AS_RELEASED at the new constant.'
    )


def test_controlled_term_upgrade_4_5_preserves_legacy_aliases_in_notes(upgrader):
    # What Stage 1 left on production: a legacy alias next to its compliant replacement.
    value = {
        'schema_version': '4',
        'aliases': ['lattice:term-homo-sapiens', 'lattice:ncbitaxon_homo_sapiens', 'lattice:Brefeldin A'],
        'notes': 'Existing note.',
    }
    result = upgrader.upgrade('controlled_term', value, current_version='4', target_version='5')
    assert result['schema_version'] == '5'
    assert result['aliases'] == ['lattice:ncbitaxon_homo_sapiens']
    assert result['notes'] == (
        'Existing note.\n'
        'Aliases removed during schema upgrade: "lattice:term-homo-sapiens", "lattice:Brefeldin A".'
    )


def test_controlled_term_upgrade_4_5_keeps_compliant_aliases(upgrader):
    value = {'schema_version': '4', 'aliases': ['lattice:chebi_vorinostat', 'lattice:chebi_saha']}
    result = upgrader.upgrade('controlled_term', value, current_version='4', target_version='5')
    assert result['aliases'] == ['lattice:chebi_vorinostat', 'lattice:chebi_saha']
    assert 'notes' not in result


def test_controlled_term_upgrade_4_5_drops_aliases_when_none_comply(upgrader):
    # aliases is optional, so a term left with no compliant alias loses the property.
    value = {'schema_version': '4', 'aliases': ['lattice:uberon-blood', 'will-allen:liver']}
    result = upgrader.upgrade('controlled_term', value, current_version='4', target_version='5')
    assert 'aliases' not in result
    assert result['notes'] == (
        'Aliases removed during schema upgrade: "lattice:uberon-blood", "will-allen:liver".'
    )


def test_controlled_term_upgrade_4_5_note_satisfies_notes_schema(upgrader):
    notes_pattern = re.compile(
        load_schema('igvfd:schemas/controlled_term.json')['properties']['notes']['pattern']
    )
    result = upgrader.upgrade(
        'controlled_term',
        {'schema_version': '4', 'aliases': ["lattice:efo-10x-5'-v3"]},
        current_version='4',
        target_version='5',
    )
    assert notes_pattern.search(result['notes']), repr(result['notes'])


def test_controlled_term_upgrade_4_5_without_aliases(upgrader):
    result = upgrader.upgrade('controlled_term', {'schema_version': '4'}, current_version='4', target_version='5')
    assert result == {'schema_version': '5'}


def test_controlled_term_upgrade_from_3_applies_both_alias_steps(upgrader):
    # 3->4 drops whitespace damage with the shared pattern, then 4->5 applies the narrower one.
    value = {'schema_version': '3', 'aliases': ['lattice:uberon_liver', 'lattice:liver\n', 'lattice:liver tissue']}
    result = upgrader.upgrade('controlled_term', value, current_version='3', target_version='5')
    assert result['schema_version'] == '5'
    assert result['aliases'] == ['lattice:uberon_liver']
    assert result['notes'] == (
        'Aliases removed during schema upgrade: "lattice:liver\\n".\n'
        'Aliases removed during schema upgrade: "lattice:liver tissue".'
    )


def test_controlled_term_upgrade_5_6_moves_cas_to_chemical_identifiers(upgrader):
    value = {
        'term_id': 'CHEBI:27300',
        'ontology_source': 'CHEBI',
        'dbxrefs': ['PMID:12345678', 'CAS:50-00-0'],
        'schema_version': '5',
    }
    result = upgrader.upgrade('controlled_term', value, current_version='5', target_version='6')
    assert result['schema_version'] == '6'
    assert result['chemical_identifiers'] == ['CAS:50-00-0']
    assert result['dbxrefs'] == ['PMID:12345678']
    assert 'notes' not in result


def test_controlled_term_upgrade_5_6_drops_dbxrefs_holding_only_cas(upgrader):
    value = {
        'term_id': 'CHEBI:27300',
        'ontology_source': 'CHEBI',
        'dbxrefs': ['CAS:50-00-0', 'CAS:67-97-0'],
        'schema_version': '5',
    }
    result = upgrader.upgrade('controlled_term', value, current_version='5', target_version='6')
    assert result['chemical_identifiers'] == ['CAS:50-00-0', 'CAS:67-97-0']
    assert 'dbxrefs' not in result
    assert 'notes' not in result


def test_controlled_term_upgrade_5_6_preserves_cas_on_non_chemical_term_in_notes(upgrader):
    # Only ChEBI terms may carry chemical_identifiers, so the CAS number cannot move.
    value = {
        'term_id': 'EFO:0002755',
        'ontology_source': 'EFO',
        'dbxrefs': ['PMID:12345678', 'CAS:50-00-0'],
        'schema_version': '5',
    }
    result = upgrader.upgrade('controlled_term', value, current_version='5', target_version='6')
    assert 'chemical_identifiers' not in result
    assert result['dbxrefs'] == ['PMID:12345678']
    assert result['notes'] == 'Legacy dbxrefs removed during schema upgrade: CAS:50-00-0.'


def test_controlled_term_upgrade_5_6_preserves_rejected_cas_in_notes(upgrader):
    # chemical_identifiers rejects a leading zero and a wrong check digit, so those stay
    # out of it and are preserved in notes; the valid number moves across.
    value = {
        'term_id': 'CHEBI:15365',
        'ontology_source': 'CHEBI',
        'dbxrefs': ['CAS:50-78-2', 'CAS:050-78-2', 'CAS:50-78-3'],
        'schema_version': '5',
    }
    result = upgrader.upgrade('controlled_term', value, current_version='5', target_version='6')
    assert result['chemical_identifiers'] == ['CAS:50-78-2']
    assert 'dbxrefs' not in result
    assert result['notes'] == 'Legacy dbxrefs removed during schema upgrade: CAS:050-78-2, CAS:50-78-3.'


@pytest.mark.parametrize('extra', [{}, {'dbxrefs': ['PMID:12345678']}])
def test_controlled_term_upgrade_5_6_without_cas(upgrader, extra):
    value = {'term_id': 'CL:0000000', 'ontology_source': 'CL', 'schema_version': '5', **extra}
    result = upgrader.upgrade('controlled_term', value, current_version='5', target_version='6')
    assert result == {**value, 'schema_version': '6'}
