import pytest


def test_controlled_term_summary_is_term_id(testapp, controlled_term):
    res = testapp.get(controlled_term['@id'])
    assert res.json.get('summary') == controlled_term['term_id'] == 'CL:0000005'


def test_controlled_term_summary_with_aliases(testapp, controlled_term_with_aliases):
    res = testapp.get(controlled_term_with_aliases['@id'])
    assert not res.json.get('term_name')
    assert res.json.get('summary') == 'CL:9000000'


def test_controlled_term_summary_without_ontology_label(testapp, controlled_term_uuid_summary):
    res = testapp.get(controlled_term_uuid_summary['@id'])
    assert res.json.get('uuid')
    assert not res.json.get('term_name')
    assert res.json.get('aliases') in (None, [])
    assert res.json.get('summary') == 'CL:9000001'


def test_controlled_term_required_fields(testapp):
    testapp.post_json('/controlled_term', {'status': 'current'}, status=422)
    testapp.post_json(
        '/controlled_term',
        {
            'ontology_source': 'CL',
        },
        status=422
    )
    testapp.post_json(
        '/controlled_term',
        {
            'term_id': 'CL:0000000',
        },
        status=422
    )
    testapp.post_json(
        '/controlled_term',
        {
            'term_id': 'CL:0000000',
            'ontology_source': 'CL',
            'status': 'current',
        },
        status=201,
    )


def test_controlled_term_submitted_calculated_fields_rejected(testapp):
    testapp.post_json(
        '/controlled_term',
        {
            'term_id': 'CL:0000000',
            'ontology_source': 'CL',
            'term_name': 'disallowed',
            'status': 'current',
        },
        status=422,
    )


def test_controlled_term_ontology_source_enum(testapp):
    testapp.post_json(
        '/controlled_term',
        {
            'term_id': 'INVALID:0000000',
            'ontology_source': 'INVALID',
        },
        status=422
    )


def test_controlled_term_term_id_pattern(testapp):
    testapp.post_json(
        '/controlled_term',
        {
            'term_id': 'invalid-format',
            'ontology_source': 'CL',
        },
        status=422
    )


def test_controlled_term_create(testapp):
    item = {
        'term_id': 'CL:0000004',
        'ontology_source': 'CL',
        'status': 'current',
    }
    res = testapp.post_json('/controlled_term', item, status=201)
    graph = res.json['@graph'][0]
    assert graph['term_id'] == 'CL:0000004'
    assert graph['ontology_source'] == 'CL'


def test_controlled_term_lookup_by_term_id(testapp):
    item = {
        'term_id': 'CL:0000099',
        'ontology_source': 'CL',
        'status': 'current',
    }
    testapp.post_json('/controlled_term', item, status=201)
    res = testapp.get('/controlled_terms/CL:0000099/', status=200)
    assert res.json['term_id'] == 'CL:0000099'


def test_controlled_term_term_id_unique_conflict(testapp):
    item = {
        'term_id': 'CL:0000100',
        'ontology_source': 'CL',
        'status': 'current',
    }
    testapp.post_json('/controlled_term', item, status=201)
    testapp.post_json('/controlled_term', item, status=409)


def test_controlled_term_with_all_fields(testapp):
    item = {
        'term_id': 'CL:0000005',
        'ontology_source': 'CL',
        'dbxrefs': ['PMID:12345678', 'DOI:10.1234/test'],
        'status': 'current',
    }
    res = testapp.post_json('/controlled_term', item, status=201)
    assert res.json['@graph'][0]['dbxrefs'] == ['PMID:12345678', 'DOI:10.1234/test']


def test_controlled_term_dbxrefs_reject_cas(testapp):
    # CAS Registry Numbers moved to chemical_identifiers in schema version 6.
    for dbxref in ('CAS:50-00-0', '50-00-0'):
        testapp.post_json(
            '/controlled_term',
            {
                'term_id': 'CHEBI:99998',
                'ontology_source': 'CHEBI',
                'dbxrefs': [dbxref],
                'status': 'current',
            },
            status=422
        )


def test_controlled_term_chebi_with_chemical_identifiers(testapp):
    identifiers = ['PUBCHEM:2244', 'CAS:50-78-2', 'INCHIKEY:BSYNRYMUTXBXSQ-UHFFFAOYSA-N']
    item = {
        'term_id': 'CHEBI:99999',
        'ontology_source': 'CHEBI',
        'chemical_identifiers': identifiers,
        'status': 'current',
    }
    res = testapp.post_json('/controlled_term', item, status=201)
    assert res.json['@graph'][0]['chemical_identifiers'] == identifiers
    assert res.json['@graph'][0]['@id'] == '/controlled_terms/CHEBI:99999/'


@pytest.mark.parametrize('identifier', [
    'PUBCHEM:2244',
    'CAS:50-78-2',
    'INCHIKEY:BSYNRYMUTXBXSQ-UHFFFAOYSA-N',
])
def test_controlled_term_chemical_without_term_id(testapp, identifier):
    # Any one of the identifiers is enough to register a chemical that has no ChEBI term.
    item = {
        'name': 'aspirin',
        'chemical_identifiers': [identifier],
        'status': 'current',
    }
    term = testapp.post_json('/controlled_term', item, status=201).json['@graph'][0]
    assert term['@id'] == f'/controlled_terms/{term["uuid"]}/'
    res = testapp.get(term['@id']).json
    assert res['term_name'] == 'aspirin'
    assert res['summary'] == 'aspirin'
    assert 'term_id' not in res
    assert 'ontology_source' not in res
    assert 'definition' not in res


def test_controlled_term_lookup_by_chemical_identifier(testapp):
    item = {
        'name': 'aspirin',
        'chemical_identifiers': ['PUBCHEM:2244', 'CAS:50-78-2'],
        'status': 'current',
    }
    term = testapp.post_json('/controlled_term', item, status=201).json['@graph'][0]
    for identifier in item['chemical_identifiers']:
        res = testapp.get(f'/controlled_terms/{identifier}/').maybe_follow()
        assert res.json['uuid'] == term['uuid']


@pytest.mark.parametrize('item', [
    # Neither a term_id nor chemical identifiers.
    {'name': 'aspirin'},
    # A chemical without a term_id needs a name.
    {'chemical_identifiers': ['PUBCHEM:2244']},
    # ontology_source is not allowed without a term_id.
    {'name': 'aspirin', 'chemical_identifiers': ['PUBCHEM:2244'], 'ontology_source': 'CHEBI'},
    # The ontology supplies the name of a term with a term_id.
    {'term_id': 'CHEBI:99997', 'ontology_source': 'CHEBI', 'name': 'aspirin'},
    {'term_id': 'CL:0000000', 'ontology_source': 'CL', 'name': 'cell'},
    {'name': 'aspirin', 'chemical_identifiers': []},
    {'name': ' aspirin', 'chemical_identifiers': ['PUBCHEM:2244']},
    {'name': 'aspirin\n', 'chemical_identifiers': ['PUBCHEM:2244']},
])
def test_controlled_term_chemical_dependencies_rejected(testapp, item):
    testapp.post_json('/controlled_term', {**item, 'status': 'current'}, status=422)


@pytest.mark.parametrize('term_id, ontology_source', [
    ('CL:0000000', 'CL'),
    ('UBERON:0002107', 'UBERON'),
    ('CVCL:0030', 'CVCL'),
    ('EFO:0002755', 'EFO'),
    ('uniprot:P01308', 'UniProt'),
    ('NCBITaxon:9606', 'NCBITaxon'),
])
def test_controlled_term_chemical_identifiers_only_on_chemicals(testapp, term_id, ontology_source):
    testapp.post_json(
        '/controlled_term',
        {
            'term_id': term_id,
            'ontology_source': ontology_source,
            'chemical_identifiers': ['INCHIKEY:BSYNRYMUTXBXSQ-UHFFFAOYSA-N'],
            'status': 'current',
        },
        status=422,
    )


def test_controlled_term_chemical_identifiers_follow_term_id_not_ontology_source(testapp):
    # The guard reads the term_id, so mislabeling a non-chemical term as CHEBI does not get past it.
    testapp.post_json(
        '/controlled_term',
        {
            'term_id': 'UBERON:0002107',
            'ontology_source': 'CHEBI',
            'chemical_identifiers': ['PUBCHEM:2244'],
            'status': 'current',
        },
        status=422,
    )


@pytest.mark.parametrize('identifier', [
    '2244',
    'PUBCHEM:0',
    'PUBCHEM:SID2244',
    'pubchem:2244',
    'CAS:50782',
    # A leading zero would give the same number a second spelling, which the unique key would miss.
    'CAS:050-78-2',
    'CAS:0-78-2',
    # Wrong check digit: aspirin is 50-78-2.
    'CAS:50-78-3',
    'CAS:51-78-2',
    # Non-ASCII digits: a superscript, which int() rejects, and Arabic-Indic digits, which
    # int() accepts and would give the same number a second spelling.
    'CAS:50-78-\u00b2',
    'CAS:\u0665\u0660-78-2',
    'INCHIKEY:BSYNRYMUTXBXSQ-UHFFFAOYSA',
    'INCHIKEY:bsynrymutxbxsq-uhfffaoysa-n',
    'CHEBI:15365',
    'InChI=1S/C9H8O4/c1-6(10)13-8-5-3-2-4-7(8)9(11)12/h2-5H,1H3,(H,11,12)',
    'PUBCHEM:2244 ',
])
def test_controlled_term_chemical_identifiers_pattern_invalid(testapp, identifier):
    testapp.post_json(
        '/controlled_term',
        {'name': 'aspirin', 'chemical_identifiers': [identifier], 'status': 'current'},
        status=422,
    )


def test_controlled_term_chemical_identifier_unique_across_terms(testapp):
    testapp.post_json(
        '/controlled_term',
        {
            'term_id': 'CHEBI:99996',
            'ontology_source': 'CHEBI',
            'chemical_identifiers': ['PUBCHEM:2244', 'CAS:50-78-2'],
            'status': 'current',
        },
        status=201,
    )
    # The same identifier on a second term conflicts, whichever other identifiers it carries.
    testapp.post_json(
        '/controlled_term',
        {'name': 'aspirin', 'chemical_identifiers': ['CAS:50-78-2'], 'status': 'current'},
        status=409,
    )
    testapp.post_json(
        '/controlled_term',
        {
            'name': 'aspirin',
            'chemical_identifiers': ['INCHIKEY:BSYNRYMUTXBXSQ-UHFFFAOYSA-N', 'PUBCHEM:2244'],
            'status': 'current',
        },
        status=409,
    )
    # Dropping the disputed identifier lets the term in.
    testapp.post_json(
        '/controlled_term',
        {
            'name': 'aspirin',
            'chemical_identifiers': ['INCHIKEY:BSYNRYMUTXBXSQ-UHFFFAOYSA-N'],
            'status': 'current',
        },
        status=201,
    )


def test_controlled_term_chemical_gains_chebi_term_id(testapp):
    # When ChEBI assigns an ID, the same object takes it: the uuid, and so every link, is kept.
    term = testapp.post_json(
        '/controlled_term',
        {
            'name': 'aspirin',
            'chemical_identifiers': ['PUBCHEM:2244'],
            'aliases': ['lattice:chemical_aspirin'],
            'status': 'current',
        },
        status=201,
    ).json['@graph'][0]
    # name cannot stay once the term has a term_id, so the change is a PUT.
    testapp.put_json(
        term['@id'],
        {
            'term_id': 'CHEBI:99995',
            'ontology_source': 'CHEBI',
            'chemical_identifiers': ['PUBCHEM:2244'],
            'aliases': ['lattice:chemical_aspirin', 'lattice:chebi_aspirin'],
            'status': 'current',
        },
        status=200,
    )
    for path in ('/controlled_terms/CHEBI:99995/', '/controlled_terms/PUBCHEM:2244/', f'/{term["uuid"]}/'):
        res = testapp.get(path).maybe_follow()
        assert res.json['uuid'] == term['uuid']
        assert res.json['@id'] == '/controlled_terms/CHEBI:99995/'
        assert res.json['summary'] == 'CHEBI:99995'


def test_controlled_term_hancestro_create(testapp):
    item = {
        'term_id': 'HANCESTRO:0304',
        'ontology_source': 'HANCESTRO',
        'status': 'current',
    }
    res = testapp.post_json('/controlled_term', item, status=201)
    graph = res.json['@graph'][0]
    assert graph['term_id'] == 'HANCESTRO:0304'
    assert graph['ontology_source'] == 'HANCESTRO'


def test_controlled_term_zfs_create(testapp):
    item = {
        'term_id': 'ZFS:0000001',
        'ontology_source': 'ZFS',
        'status': 'current',
    }
    res = testapp.post_json('/controlled_term', item, status=201)
    graph = res.json['@graph'][0]
    assert graph['term_id'] == 'ZFS:0000001'
    assert graph['ontology_source'] == 'ZFS'


def test_controlled_term_aliases_accept_lattice_ontology_term(testapp):
    # lattice:<ontology>_<term>; several aliases per term, synonyms included, are allowed.
    aliases = [
        'lattice:uberon_liver', 'lattice:anti_uniprot_cd28_human', 'lattice:cvcl_k_562',
        'lattice:chebi_saha', 'lattice:hsapdv_80_year_old_and_over_stage',
    ]
    item = {'term_id': 'CL:1000015', 'ontology_source': 'CL', 'aliases': aliases, 'status': 'current'}
    res = testapp.post_json('/controlled_term', item, status=201)
    assert res.json['@graph'][0]['aliases'] == aliases


@pytest.mark.parametrize(
    'alias',
    [
        # Lab prefixes the shared aliases rule accepts on other types.
        'will-allen:uberon_liver',
        'teri-klein:uberon_liver',
        # Only lowercase letters, digits and single underscores after the prefix.
        'lattice:UBERON_liver',
        'lattice:uberon-liver',
        'lattice:uberon liver',
        'lattice:uberon__liver',
        'lattice:uberon_liver_',
        'lattice:_uberon_liver',
        "lattice:efo_10x_5'_v3",
        # The ontology part and at least one term part, separated by an underscore.
        'lattice:liver',
        'lattice:',
        'Lattice:uberon_liver',
        # Anchored at true end of input, and no surrounding whitespace.
        'lattice:uberon_liver\n',
        ' lattice:uberon_liver',
        'lattice:uberon_liver ',
    ],
)
def test_controlled_term_aliases_reject_other_forms(testapp, alias):
    item = {'term_id': 'CL:1000021', 'ontology_source': 'CL', 'aliases': [alias], 'status': 'current'}
    res = testapp.post_json('/controlled_term', item, status=422)
    assert any(error.get('name') == ['aliases', 0] for error in res.json['errors']), repr(alias)


def test_controlled_term_aliases_pattern_is_controlled_term_only(registry):
    # The narrower rule is a ControlledTerm override; other types keep the shared lab-prefix rule.
    from snovault import TYPES

    types = registry[TYPES]
    assert types['controlled_term'].schema['properties']['aliases']['items']['pattern'] != (
        types['lab'].schema['properties']['aliases']['items']['pattern']
    )
    assert types['controlled_term'].schema['properties']['aliases']['items']['uniqueKey'] == 'alias'
    assert types['controlled_term'].schema['properties']['aliases']['minItems'] == 1


def test_controlled_term_dbxrefs_rejects_surrounding_whitespace(testapp):
    # The pattern ends with `(?![\s\S])`, so it anchors at true end of input. With `$`
    # alone a trailing newline validated under Python `re` while ECMA-262 rejected it,
    # and uniqueItems treated the two strings as distinct entries on one object.
    base = {'term_id': 'CHEBI:99997', 'ontology_source': 'CHEBI', 'status': 'current'}
    res = testapp.post_json('/controlled_term', {**base, 'dbxrefs': ['PMID:12345678']}, status=201)
    at_id = res.json['@graph'][0]['@id']
    for bad in ['PMID:12345678\n', 'PMID:12345678\n\n', ' PMID:12345678',
                'PMID:12345678 ', 'PMID:12345678x']:
        testapp.patch_json(at_id, {'dbxrefs': [bad]}, status=422)


def test_controlled_term_dbxrefs_rejects_empty_array(testapp):
    testapp.post_json(
        '/controlled_term',
        {'term_id': 'CHEBI:99996', 'ontology_source': 'CHEBI', 'dbxrefs': [], 'status': 'current'},
        status=422,
    )


def test_controlled_term_dbxrefs_rejects_duplicates(testapp):
    testapp.post_json(
        '/controlled_term',
        {
            'term_id': 'CHEBI:99995',
            'ontology_source': 'CHEBI',
            'dbxrefs': ['PMID:12345678', 'PMID:12345678'],
            'status': 'current',
        },
        status=422,
    )


def test_controlled_term_dbxrefs_patch(testapp):
    base = {'term_id': 'CHEBI:99994', 'ontology_source': 'CHEBI', 'status': 'current'}
    res = testapp.post_json('/controlled_term', base, status=201)
    at_id = res.json['@graph'][0]['@id']
    patched = testapp.patch_json(at_id, {'dbxrefs': ['PMID:12345678']}, status=200)
    assert patched.json['@graph'][0]['dbxrefs'] == ['PMID:12345678']
    testapp.patch_json(at_id, {'dbxrefs': ['12345678']}, status=422)
    testapp.patch_json(at_id, {'dbxrefs': []}, status=422)


@pytest.mark.parametrize('term_id, expected', [
    ('anti-uniprot:P01308', ('anti-', 'uniprot:P01308')),
    ('uniprot:P01308', ('', 'uniprot:P01308')),
    ('CL:0000000', ('', 'CL:0000000')),
])
def test_split_antibody_prefix(term_id, expected):
    from igvfd.types.controlled_term import split_antibody_prefix
    assert split_antibody_prefix(term_id) == expected


def test_controlled_term_cas_check_digit_error_message(testapp):
    res = testapp.post_json(
        '/controlled_term',
        {'name': 'aspirin', 'chemical_identifiers': ['PUBCHEM:2244', 'CAS:50-78-3'], 'status': 'current'},
        status=422,
    )
    assert "'CAS:50-78-3' does not have a valid CAS check digit." in res.text


@pytest.mark.parametrize('cas_number, valid', [
    ('50-78-2', True),
    ('7732-18-5', True),
    ('1406-16-2', True),
    ('827022-33-3', True),
    ('50-78-3', False),
    ('7732-18-4', False),
    ('7723-18-5', False),
])
def test_cas_check_digit_is_valid(cas_number, valid):
    from igvfd.cas import cas_check_digit_is_valid
    assert cas_check_digit_is_valid(cas_number) is valid
