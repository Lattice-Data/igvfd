from types import SimpleNamespace

import pytest

from igvfd.audit.biosample import (
    audit_biosample_invalid_developmental_stages_ontology,
    audit_biosample_missing_developmental_stages,
    audit_biosample_missing_sample_name,
)


FAKE_ONTOLOGY = {
    'UBERON:0000955': {'label': 'brain', 'ancestors': {'UBERON:0000062': 1}},
    'UBERON:0000113': {
        'label': 'post-juvenile adult stage',
        'ancestors': {'UBERON:0000105': 1, 'UBERON:0000066': 1},
    },
}


def _system(ontology=FAKE_ONTOLOGY):
    return {'request': SimpleNamespace(registry={'ontology': ontology})}


def _audit_errors(res):
    errors = res.json['audit']
    errors_list = []
    for error_type in errors:
        errors_list.extend(errors[error_type])
    return errors_list


def test_biosample_missing_developmental_stages_no_audit():
    value = {
        '@type': ['Tissue'],
        '@id': '/tissues/IGVFDTEST0001/',
        'developmental_stages': ['/controlled-terms/IGVFDTEST0001/'],
    }
    failures = list(audit_biosample_missing_developmental_stages(value, {}))
    assert len(failures) == 0


@pytest.mark.parametrize(
    'biosample_type, path, expected_level',
    [
        ('Tissue', '/tissues/IGVFDTEST0001/', 'WARNING'),
        ('Organoid', '/organoids/IGVFDTEST0001/', 'ERROR'),
        ('PrimaryCellCulture', '/primary-cell-cultures/IGVFDTEST0001/', 'ERROR'),
    ],
)
def test_biosample_missing_developmental_stages_audit(biosample_type, path, expected_level):
    value = {
        '@type': [biosample_type, 'Biosample', 'Item'],
        '@id': path,
    }
    failures = list(audit_biosample_missing_developmental_stages(value, {}))
    assert len(failures) == 1
    assert failures[0].category == 'missing developmental stage'
    assert failures[0].__json__()['level_name'] == expected_level


def test_cell_line_missing_developmental_stages_no_audit():
    value = {
        '@type': ['CellLine', 'Biosample', 'Item'],
        '@id': '/cell-lines/IGVFDTEST0001/',
    }
    failures = list(audit_biosample_missing_developmental_stages(value, {}))
    assert len(failures) == 0


def test_biosample_missing_sample_name_no_audit():
    value = {
        '@type': ['Tissue'],
        '@id': '/tissues/IGVFDTEST0001/',
        'sample_name': 'S1',
    }
    failures = list(audit_biosample_missing_sample_name(value, {}))
    assert len(failures) == 0


def test_biosample_missing_sample_name_audit():
    value = {
        '@type': ['Tissue'],
        '@id': '/tissues/IGVFDTEST0001/',
    }
    failures = list(audit_biosample_missing_sample_name(value, {}))
    assert len(failures) == 1
    assert failures[0].category == 'missing sample name'
    assert failures[0].__json__()['level_name'] == 'ERROR'
    assert 'config.csv' in failures[0].detail


def test_biosample_invalid_developmental_stages_ontology_no_audit():
    value = {
        '@type': ['Tissue'],
        '@id': '/tissues/IGVFDTEST0001/',
        'developmental_stages': [
            {
                '@id': '/controlled-terms/IGVFDTEST0001/',
                'ontology_source': 'HsapDv',
            },
        ],
    }
    failures = list(audit_biosample_invalid_developmental_stages_ontology(value, {}))
    assert len(failures) == 0


@pytest.mark.parametrize(
    'term_id',
    [
        'UBERON:0000955',  # brain: anatomy, not a stage
        'UBERON:9999999',  # not in the ontology
        None,
    ],
)
def test_biosample_invalid_developmental_stages_ontology_audit(term_id):
    stage = {
        '@id': '/controlled-terms/IGVFDTEST0002/',
        'ontology_source': 'UBERON',
    }
    if term_id:
        stage['term_id'] = term_id
    value = {
        '@type': ['Tissue'],
        '@id': '/tissues/IGVFDTEST0001/',
        'developmental_stages': [stage],
    }
    failures = list(audit_biosample_invalid_developmental_stages_ontology(value, _system()))
    assert len(failures) == 1
    assert failures[0].category == 'invalid developmental stage'


@pytest.mark.parametrize(
    'term_id',
    [
        'UBERON:0000113',  # post-juvenile adult stage, under life cycle stage
        'UBERON:0000105',  # life cycle stage itself
    ],
)
def test_biosample_invalid_developmental_stages_ontology_uberon_stage_no_audit(term_id):
    value = {
        '@type': ['Tissue'],
        '@id': '/tissues/IGVFDTEST0001/',
        'developmental_stages': [
            {
                '@id': '/controlled-terms/IGVFDTEST0005/',
                'term_id': term_id,
                'ontology_source': 'UBERON',
            },
        ],
    }
    failures = list(audit_biosample_invalid_developmental_stages_ontology(value, _system()))
    assert len(failures) == 0


def test_biosample_invalid_developmental_stages_ontology_mixed_lists_only_invalid():
    value = {
        '@type': ['Tissue'],
        '@id': '/tissues/IGVFDTEST0001/',
        'developmental_stages': [
            {
                '@id': '/controlled-terms/IGVFDTEST0005/',
                'term_id': 'UBERON:0000113',
                'ontology_source': 'UBERON',
            },
            {
                '@id': '/controlled-terms/IGVFDTEST0002/',
                'term_id': 'UBERON:0000955',
                'ontology_source': 'UBERON',
            },
        ],
    }
    failures = list(audit_biosample_invalid_developmental_stages_ontology(value, _system()))
    assert len(failures) == 1
    assert 'IGVFDTEST0002' in failures[0].detail
    assert 'IGVFDTEST0005' not in failures[0].detail


def test_biosample_invalid_developmental_stages_ontology_zfs_no_audit():
    value = {
        '@type': ['Tissue'],
        '@id': '/tissues/IGVFDTEST0001/',
        'developmental_stages': [
            {
                '@id': '/controlled-terms/IGVFDTEST0003/',
                'ontology_source': 'ZFS',
            },
        ],
    }
    failures = list(audit_biosample_invalid_developmental_stages_ontology(value, {}))
    assert len(failures) == 0


def test_biosample_invalid_developmental_stages_ontology_zfa_audit():
    value = {
        '@type': ['Tissue'],
        '@id': '/tissues/IGVFDTEST0001/',
        'developmental_stages': [
            {
                '@id': '/controlled-terms/IGVFDTEST0004/',
                'ontology_source': 'ZFA',
            },
        ],
    }
    failures = list(audit_biosample_invalid_developmental_stages_ontology(value, {}))
    assert len(failures) == 1
    assert failures[0].category == 'invalid developmental stage'


@pytest.mark.parametrize(
    'biosample_type, expected_level, other_level',
    [
        ('tissue', 'WARNING', 'ERROR'),
        ('organoid', 'ERROR', 'WARNING'),
        ('primary_cell_culture', 'ERROR', 'WARNING'),
    ],
)
def test_biosample_fixture_missing_developmental_stages_audit(
    indexer_testapp,
    biosample_type,
    expected_level,
    other_level,
    request,
):
    fixture = request.getfixturevalue(biosample_type)
    res = indexer_testapp.get(fixture['@id'] + '@@index-data')
    audit = res.json['audit']
    assert any(
        error['category'] == 'missing developmental stage'
        for error in audit.get(expected_level, [])
    )
    assert not any(
        error['category'] == 'missing developmental stage'
        for error in audit.get(other_level, [])
    )


def test_cell_line_fixture_missing_developmental_stages_audit_clean(indexer_testapp, cell_line):
    assert not cell_line.get('developmental_stages')
    res = indexer_testapp.get(cell_line['@id'] + '@@index-data')
    errors_list = _audit_errors(res)
    assert not any(
        error['category'] == 'missing developmental stage'
        for error in errors_list
    )


@pytest.mark.parametrize('biosample_type', ['tissue', 'organoid'])
def test_biosample_with_developmental_stages_missing_audit_clean(
    testapp,
    indexer_testapp,
    other_lab,
    human_donor,
    controlled_term_brain,
    controlled_term_dev_stage_human,
    biosample_type,
):
    config = {
        'tissue': '/tissue',
        'organoid': '/organoid',
    }
    endpoint = config[biosample_type]
    item = {
        'lab': other_lab['@id'],
        'donors': [human_donor['@id']],
        'sample_terms': [controlled_term_brain['@id']],
        'developmental_stages': [controlled_term_dev_stage_human['@id']],
        'status': 'current',
    }
    biosample = testapp.post_json(endpoint, item, status=201).json['@graph'][0]
    res = indexer_testapp.get(biosample['@id'] + '@@index-data')
    errors_list = _audit_errors(res)
    assert not any(
        error['category'] == 'missing developmental stage'
        for error in errors_list
    )


@pytest.mark.parametrize('biosample_type', ['tissue', 'organoid'])
def test_biosample_invalid_developmental_stages_ontology_integration(
    testapp,
    indexer_testapp,
    other_lab,
    human_donor,
    controlled_term_brain,
    biosample_type,
):
    config = {
        'tissue': '/tissue',
        'organoid': '/organoid',
    }
    endpoint = config[biosample_type]
    item = {
        'lab': other_lab['@id'],
        'donors': [human_donor['@id']],
        'sample_terms': [controlled_term_brain['@id']],
        'developmental_stages': [controlled_term_brain['@id']],
        'status': 'current',
    }
    biosample = testapp.post_json(endpoint, item, status=201).json['@graph'][0]
    res = indexer_testapp.get(biosample['@id'] + '@@index-data')
    errors_list = _audit_errors(res)
    assert any(
        error['category'] == 'invalid developmental stage'
        for error in errors_list
    )


def test_tissue_with_developmental_stages_fixture_missing_audit_clean(
    indexer_testapp,
    tissue_with_developmental_stages,
):
    res = indexer_testapp.get(tissue_with_developmental_stages['@id'] + '@@index-data')
    errors_list = _audit_errors(res)
    assert not any(
        error['category'] == 'missing developmental stage'
        for error in errors_list
    )


@pytest.mark.parametrize('biosample_type', ['tissue', 'organoid'])
def test_biosample_with_zebrafish_developmental_stages_audit_clean(
    testapp,
    indexer_testapp,
    other_lab,
    human_donor,
    controlled_term_brain,
    controlled_term_dev_stage_zebrafish,
    biosample_type,
):
    config = {
        'tissue': '/tissue',
        'organoid': '/organoid',
    }
    endpoint = config[biosample_type]
    item = {
        'lab': other_lab['@id'],
        'donors': [human_donor['@id']],
        'sample_terms': [controlled_term_brain['@id']],
        'developmental_stages': [controlled_term_dev_stage_zebrafish['@id']],
        'status': 'current',
    }
    biosample = testapp.post_json(endpoint, item, status=201).json['@graph'][0]
    res = indexer_testapp.get(biosample['@id'] + '@@index-data')
    errors_list = _audit_errors(res)
    assert not any(
        error['category'] == 'missing developmental stage'
        for error in errors_list
    )
    assert not any(
        error['category'] == 'invalid developmental stage'
        for error in errors_list
    )


@pytest.mark.parametrize('biosample_type', ['tissue', 'organoid'])
def test_biosample_with_uberon_developmental_stages_audit_clean(
    testapp,
    indexer_testapp,
    other_lab,
    human_donor,
    controlled_term_brain,
    controlled_term_dev_stage_uberon,
    biosample_type,
):
    config = {
        'tissue': '/tissue',
        'organoid': '/organoid',
    }
    endpoint = config[biosample_type]
    item = {
        'lab': other_lab['@id'],
        'donors': [human_donor['@id']],
        'sample_terms': [controlled_term_brain['@id']],
        'developmental_stages': [controlled_term_dev_stage_uberon['@id']],
        'status': 'current',
    }
    biosample = testapp.post_json(endpoint, item, status=201).json['@graph'][0]
    res = indexer_testapp.get(biosample['@id'] + '@@index-data')
    errors_list = _audit_errors(res)
    assert not any(
        error['category'] == 'invalid developmental stage'
        for error in errors_list
    )


@pytest.mark.parametrize(
    'biosample_type',
    ['tissue', 'organoid', 'primary_cell_culture', 'cell_line'],
)
def test_biosample_missing_sample_name_audit_integration(
    testapp,
    indexer_testapp,
    other_lab,
    human_donor,
    controlled_term_brain,
    biosample_type,
):
    item = {
        'lab': other_lab['@id'],
        'donors': [human_donor['@id']],
        'sample_terms': [controlled_term_brain['@id']],
        'status': 'current',
    }
    biosample = testapp.post_json(f'/{biosample_type}', item, status=201).json['@graph'][0]
    res = indexer_testapp.get(biosample['@id'] + '@@index-data')
    assert any(
        error['category'] == 'missing sample name'
        for error in res.json['audit'].get('ERROR', [])
    )


@pytest.mark.parametrize(
    'biosample_type',
    ['tissue', 'organoid', 'primary_cell_culture', 'cell_line'],
)
def test_biosample_with_sample_name_audit_clean(
    testapp,
    indexer_testapp,
    other_lab,
    human_donor,
    controlled_term_brain,
    biosample_type,
):
    item = {
        'lab': other_lab['@id'],
        'donors': [human_donor['@id']],
        'sample_terms': [controlled_term_brain['@id']],
        'sample_name': 'S1',
        'status': 'current',
    }
    biosample = testapp.post_json(f'/{biosample_type}', item, status=201).json['@graph'][0]
    res = indexer_testapp.get(biosample['@id'] + '@@index-data')
    errors_list = _audit_errors(res)
    assert not any(
        error['category'] == 'missing sample name'
        for error in errors_list
    )
