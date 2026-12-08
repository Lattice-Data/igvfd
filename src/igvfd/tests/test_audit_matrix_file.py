import pytest

from igvfd.audit import matrix_file as matrix_file_audit
from igvfd.audit.formatter import path_to_text
from igvfd.audit.matrix_file import (
    audit_matrix_file_derived_from_incomplete_sequence_file_set,
    audit_matrix_file_missing_md5sum,
    audit_raw_matrix_file_software_without_version,
)

MD5SUM_VALID = '74b87337454200d4d33f80c4663dc5e5'


def _audit_errors(res):
    errors = res.json['audit']
    errors_list = []
    for error_type in errors:
        errors_list.extend(errors[error_type])
    return errors_list


def test_software_without_version_audit():
    value = {
        '@type': ['RawMatrixFile'],
        '@id': '/raw-matrix-files/IGVFDTEST0001/',
        'software': 'Cell Ranger',
    }
    failures = list(audit_raw_matrix_file_software_without_version(value, {}))
    assert len(failures) == 1
    assert failures[0].category == 'missing software version'


def test_software_with_version_no_audit():
    value = {
        '@type': ['RawMatrixFile'],
        '@id': '/raw-matrix-files/IGVFDTEST0001/',
        'software': 'Cell Ranger',
        'software_version': '7.1.0',
    }
    failures = list(audit_raw_matrix_file_software_without_version(value, {}))
    assert len(failures) == 0


def test_no_software_no_audit():
    value = {
        '@type': ['RawMatrixFile'],
        '@id': '/raw-matrix-files/IGVFDTEST0001/',
    }
    failures = list(audit_raw_matrix_file_software_without_version(value, {}))
    assert len(failures) == 0


def test_raw_matrix_file_fixture_clean(indexer_testapp, raw_matrix_file):
    res = indexer_testapp.get(raw_matrix_file['@id'] + '@@index-data')
    errors_list = _audit_errors(res)
    assert not any(
        error['category'] == 'missing software version'
        for error in errors_list
    )


def test_raw_matrix_file_software_without_version_audit(
    testapp,
    indexer_testapp,
    raw_matrix_file_without_software_version,
):
    res = indexer_testapp.get(
        raw_matrix_file_without_software_version['@id'] + '@@index-data'
    )
    errors_list = _audit_errors(res)
    assert any(
        error['category'] == 'missing software version'
        for error in errors_list
    )


def test_raw_matrix_file_audit_clears_after_adding_version(
    testapp,
    indexer_testapp,
    raw_matrix_file_without_software_version,
):
    testapp.patch_json(
        raw_matrix_file_without_software_version['@id'],
        {'software_version': '7.2.0'},
        status=200,
    )
    res = indexer_testapp.get(
        raw_matrix_file_without_software_version['@id'] + '@@index-data'
    )
    errors_list = _audit_errors(res)
    assert not any(
        error['category'] == 'missing software version'
        for error in errors_list
    )


@pytest.mark.parametrize(
    'object_type,obj_id',
    [
        ('RawMatrixFile', '/raw-matrix-files/IGVFDTEST0001/'),
        ('ProcessedMatrixFile', '/processed-matrix-files/IGVFDTEST0001/'),
    ],
)
def test_missing_md5sum_audit(object_type, obj_id):
    value = {
        '@type': [object_type],
        '@id': obj_id,
        's3_uri': 's3://lattice-test-data/matrix/file.h5',
    }
    failures = list(audit_matrix_file_missing_md5sum(value, {}))
    assert len(failures) == 1
    assert failures[0].category == 'missing md5sum'
    assert failures[0].__json__()['level_name'] == 'ERROR'
    assert 'GEO' in failures[0].detail


def test_missing_md5sum_no_audit_with_md5sum():
    value = {
        '@type': ['RawMatrixFile'],
        '@id': '/raw-matrix-files/IGVFDTEST0001/',
        's3_uri': 's3://lattice-test-data/matrix/file.h5',
        'md5sum': MD5SUM_VALID,
    }
    failures = list(audit_matrix_file_missing_md5sum(value, {}))
    assert len(failures) == 0


def test_missing_md5sum_no_audit_without_file():
    value = {
        '@type': ['ProcessedMatrixFile'],
        '@id': '/processed-matrix-files/IGVFDTEST0001/',
        'no_file_available': True,
    }
    failures = list(audit_matrix_file_missing_md5sum(value, {}))
    assert len(failures) == 0


@pytest.mark.parametrize('fixture_name', ['raw_matrix_file', 'processed_matrix_file'])
def test_matrix_file_missing_md5sum_audit_integration(
    testapp,
    indexer_testapp,
    fixture_name,
    request,
):
    matrix_file = request.getfixturevalue(fixture_name)
    res = indexer_testapp.get(matrix_file['@id'] + '@@index-data')
    assert any(
        error['category'] == 'missing md5sum'
        for error in res.json['audit'].get('ERROR', [])
    )


@pytest.mark.parametrize('fixture_name', ['raw_matrix_file', 'processed_matrix_file'])
def test_matrix_file_md5sum_audit_clears_after_adding_md5sum(
    testapp,
    indexer_testapp,
    fixture_name,
    request,
):
    matrix_file = request.getfixturevalue(fixture_name)
    testapp.patch_json(matrix_file['@id'], {'md5sum': MD5SUM_VALID}, status=200)
    res = indexer_testapp.get(matrix_file['@id'] + '@@index-data')
    errors_list = _audit_errors(res)
    assert not any(
        error['category'] == 'missing md5sum'
        for error in errors_list
    )


def test_sequence_file_no_md5sum_audit(indexer_testapp, sequence_file):
    res = indexer_testapp.get(sequence_file['@id'] + '@@index-data')
    errors_list = _audit_errors(res)
    assert not any(
        error['category'] == 'missing md5sum'
        for error in errors_list
    )


INCOMPLETE_DERIVED_FROM = 'incomplete derived from'
MATRIX_ID = '/raw-matrix-files/IGVFDTEST0001/'
SET_A = '/sequence-file-sets/b2a1f0d2-0000-4000-8000-00000000000a/'
SET_B = '/sequence-file-sets/b2a1f0d2-0000-4000-8000-00000000000b/'
R1 = '/sequence-files/IGVFDTEST0R1/'
R2 = '/sequence-files/IGVFDTEST0R2/'
R3 = '/sequence-files/IGVFDTEST0R3/'
I1 = '/sequence-files/IGVFDTEST0I1/'
I2 = '/sequence-files/IGVFDTEST0I2/'
B1 = '/sequence-files/IGVFDTEST0B1/'
B2 = '/sequence-files/IGVFDTEST0B2/'
UNTRIMMED = '/sequence-files/IGVFDTEST0UC/'
TRIMMED = '/sequence-files/IGVFDTEST0TC/'
OTHER = '/raw-matrix-files/IGVFDTEST0002/'


class _StubRequest:
    '''Serves each set at its path, without @id, as the skip_calculated frame does.'''

    def __init__(self, sets):
        self.sets = {
            file_set['@id']: {key: val for key, val in file_set.items() if key != '@id'}
            for file_set in sets
        }

    def embed(self, path, *args):
        return self.sets[path.split('@@')[0]]


def _run(monkeypatch, derived_from, *sets):
    links = {}
    for file_set in sets:
        for slot, file_id in file_set.items():
            if slot.startswith(('read', 'index')) or slot.endswith('_cram'):
                links.setdefault(file_id, set()).add(file_set['@id'])
    monkeypatch.setattr(
        matrix_file_audit,
        'sequence_file_set_paths',
        lambda request, file_id: links.get(file_id, set()),
    )
    value = {'@type': ['RawMatrixFile'], '@id': MATRIX_ID}
    if derived_from is not None:
        value['derived_from'] = derived_from
    system = {'request': _StubRequest(sets)}
    return list(audit_matrix_file_derived_from_incomplete_sequence_file_set(value, system))


def _set(set_id=SET_A, status='current', **slots):
    return {'@id': set_id, 'status': status, **slots}


ILLUMINA_SET = _set(read1=R1, read2=R2, index1=I1, index2=I2)


def test_derived_from_complete_set_no_audit(monkeypatch):
    assert _run(monkeypatch, [R1, R2, I1, I2], ILLUMINA_SET) == []


def test_derived_from_missing_index_reads_audit(monkeypatch):
    failures = _run(monkeypatch, [R1, R2], ILLUMINA_SET)
    assert len(failures) == 1
    assert failures[0].category == INCOMPLETE_DERIVED_FROM
    assert failures[0].__json__()['level_name'] == 'ERROR'
    missing = failures[0].detail.split('is missing')[1]
    assert 'IGVFDTEST0I1' in missing
    assert 'IGVFDTEST0I2' in missing
    assert 'IGVFDTEST0R1' not in missing


def test_derived_from_missing_read3_audit(monkeypatch):
    triplet = _set(read1=R1, read2=R2, read3=R3)
    failures = _run(monkeypatch, [R1, R2], triplet)
    assert len(failures) == 1
    assert 'IGVFDTEST0R3' in failures[0].detail.split('is missing')[1]


def test_derived_from_absent_no_audit(monkeypatch):
    assert _run(monkeypatch, None, ILLUMINA_SET) == []


def test_derived_from_deleted_set_no_audit(monkeypatch):
    deleted = _set(status='deleted', read1=R1, read2=R2)
    assert _run(monkeypatch, [R1], deleted) == []


def test_derived_from_file_outside_any_set_no_audit(monkeypatch):
    assert _run(monkeypatch, [OTHER], ILLUMINA_SET) == []


@pytest.mark.parametrize('derived_from', [[TRIMMED], [UNTRIMMED]])
def test_derived_from_either_cram_no_audit(monkeypatch, derived_from):
    ultima = _set(untrimmed_cram=UNTRIMMED, trimmed_cram=TRIMMED)
    assert _run(monkeypatch, derived_from, ultima) == []


@pytest.mark.parametrize('slot', ['untrimmed_cram', 'trimmed_cram'])
def test_derived_from_only_cram_no_audit(monkeypatch, slot):
    assert _run(monkeypatch, [TRIMMED], _set(**{slot: TRIMMED})) == []


def test_derived_from_no_cram_of_cram_set_audit(monkeypatch):
    # The set is reached through a read, so derived_from has none of its CRAMs.
    mixed = _set(read1=R1, untrimmed_cram=UNTRIMMED, trimmed_cram=TRIMMED)
    failures = _run(monkeypatch, [R1], mixed)
    assert len(failures) == 1
    assert 'is missing one of' in failures[0].detail
    assert 'IGVFDTEST0UC' in failures[0].detail
    assert 'IGVFDTEST0TC' in failures[0].detail


def test_derived_from_two_sets_only_incomplete_one_audited(monkeypatch):
    set_b = _set(set_id=SET_B, read1=B1, read2=B2)
    failures = _run(monkeypatch, [R1, R2, I1, I2, B1], ILLUMINA_SET, set_b)
    assert len(failures) == 1
    assert path_to_text(SET_B) in failures[0].detail
    assert path_to_text(SET_A) not in failures[0].detail
    assert 'IGVFDTEST0B2' in failures[0].detail


def test_derived_from_two_incomplete_sets_two_audits(monkeypatch):
    set_b = _set(set_id=SET_B, read1=B1, read2=B2)
    failures = _run(monkeypatch, [R1, B1], ILLUMINA_SET, set_b)
    assert len(failures) == 2


class _RecordingRequest:
    root = object()

    def __init__(self):
        self.embedded = []

    def embed(self, *elements):
        self.embedded.append(elements)
        return {}


def test_sequence_file_set_paths_embeds_derived_file(monkeypatch):
    # Pins the embed that records the derived file in the matrix's embedded_uuids.
    # The index-level test below would still pass without it, because
    # audit_item_linked_to_deleted embeds the same path.
    class _FileWithoutSets:
        rev = {}

    monkeypatch.setattr(
        matrix_file_audit,
        'traverse',
        lambda root, path: {'context': _FileWithoutSets()},
    )
    request = _RecordingRequest()
    assert matrix_file_audit.sequence_file_set_paths(request, R1) == set()
    assert request.embedded == [(R1, '@@object?skip_calculated=true')]


def _incomplete_errors(res):
    # A crashed audit reports nothing in its own category, which would pass as "no audit".
    assert not any(
        error['category'] == 'audit script error'
        for error in _audit_errors(res)
    )
    return [
        error for error in _audit_errors(res)
        if error['category'] == INCOMPLETE_DERIVED_FROM
    ]


@pytest.mark.parametrize('fixture_name', ['raw_matrix_file', 'processed_matrix_file'])
def test_matrix_file_derived_from_partial_set_audit(
    testapp,
    indexer_testapp,
    fixture_name,
    request,
    sequence_file_set_illumina_paired_end,
    sequence_file,
    sequence_file_with_description,
):
    matrix_file = request.getfixturevalue(fixture_name)
    testapp.patch_json(
        matrix_file['@id'],
        {'derived_from': [sequence_file['@id']]},
        status=200,
    )
    res = indexer_testapp.get(matrix_file['@id'] + '@@index-data')
    errors = _incomplete_errors(res)
    assert len(errors) == 1
    assert errors[0]['level_name'] == 'ERROR'
    assert path_to_text(sequence_file_with_description['@id']) in errors[0]['detail']


@pytest.mark.parametrize('fixture_name', ['raw_matrix_file', 'processed_matrix_file'])
def test_matrix_file_derived_from_full_set_no_audit(
    testapp,
    indexer_testapp,
    fixture_name,
    request,
    sequence_file_set_illumina_paired_end,
    sequence_file,
    sequence_file_with_description,
):
    matrix_file = request.getfixturevalue(fixture_name)
    testapp.patch_json(
        matrix_file['@id'],
        {'derived_from': [sequence_file['@id'], sequence_file_with_description['@id']]},
        status=200,
    )
    res = indexer_testapp.get(matrix_file['@id'] + '@@index-data')
    assert _incomplete_errors(res) == []


def test_matrix_file_derived_from_audit_fires_on_added_index_read(
    testapp,
    indexer_testapp,
    raw_matrix_file,
    sequence_file_set_illumina_paired_end,
    sequence_file,
    sequence_file_with_description,
    sequence_file_with_aliases,
):
    testapp.patch_json(
        raw_matrix_file['@id'],
        {'derived_from': [sequence_file['@id'], sequence_file_with_description['@id']]},
        status=200,
    )
    testapp.patch_json(
        sequence_file_set_illumina_paired_end['@id'],
        {
            'index1': sequence_file_with_aliases['@id'],
            'run_cardinality': 'paired-end-with-index',
        },
        status=200,
    )
    res = indexer_testapp.get(raw_matrix_file['@id'] + '@@index-data')
    errors = _incomplete_errors(res)
    assert len(errors) == 1
    assert path_to_text(sequence_file_with_aliases['@id']) in errors[0]['detail']


def test_matrix_file_derived_from_trimmed_cram_only_no_audit(
    testapp,
    indexer_testapp,
    raw_matrix_file,
    sequence_file_set_ultima,
    sequence_file_cram,
    other_lab,
):
    trimmed = testapp.post_json('/sequence_file', {
        'lab': other_lab['@id'],
        'file_format': 'cram',
        's3_uri': 's3://lattice-test-data/sequence/fixture-cram-trimmed-001.cram',
        'crc64nvme_base64': 'AAAAAAAAAAA',
        'read_count': 8000000,
        'status': 'current',
    }, status=201).json['@graph'][0]
    testapp.patch_json(
        sequence_file_set_ultima['@id'],
        {'trimmed_cram': trimmed['@id']},
        status=200,
    )
    testapp.patch_json(
        raw_matrix_file['@id'],
        {'derived_from': [trimmed['@id']]},
        status=200,
    )
    res = indexer_testapp.get(raw_matrix_file['@id'] + '@@index-data')
    assert _incomplete_errors(res) == []


@pytest.mark.parametrize('fixture_name', ['raw_matrix_file', 'processed_matrix_file'])
def test_matrix_file_index_depends_on_derived_from_files(
    testapp,
    indexer_testapp,
    fixture_name,
    request,
    sequence_file_with_aliases,
):
    # A set created later that links this file invalidates the file, and the
    # matrix is re-audited only if the file is in its embedded_uuids.
    matrix_file = request.getfixturevalue(fixture_name)
    testapp.patch_json(
        matrix_file['@id'],
        {'derived_from': [sequence_file_with_aliases['@id']]},
        status=200,
    )
    res = indexer_testapp.get(matrix_file['@id'] + '@@index-data')
    assert sequence_file_with_aliases['uuid'] in res.json['embedded_uuids']


def _assembly_errors(res):
    return [
        error for error in res.json['audit'].get('ERROR', [])
        if error['category'] == 'inconsistent genome assembly'
    ]


def test_genome_assembly_taxa_covers_every_enum_value():
    from snovault.schema_utils import load_schema
    schema = load_schema('igvfd:schemas/raw_matrix_file.json')
    prop = schema['properties']['genome_assembly']
    assert set(matrix_file_audit.GENOME_ASSEMBLY_TAXA) == set(prop['enum'])
    assert set(prop['enum_descriptions']) == set(prop['enum'])


def test_genome_assembly_taxa_are_allowed_donor_taxa():
    from snovault.schema_utils import load_schema
    allowed = {}
    for donor_schema in ('human_donor.json', 'non_human_donor.json'):
        schema = load_schema(f'igvfd:schemas/{donor_schema}')
        allowed.update(schema['properties']['taxa']['allowedTerms'])
    for term_id, name in matrix_file_audit.GENOME_ASSEMBLY_TAXA.values():
        assert allowed.get(term_id) == name


def test_genome_assembly_matching_taxa_no_audit(indexer_testapp, raw_matrix_file):
    # GRCh38 on a tissue from a human donor.
    res = indexer_testapp.get(raw_matrix_file['@id'] + '@@index-data')
    assert _assembly_errors(res) == []


def test_genome_assembly_mismatched_taxa_audit(
    testapp, indexer_testapp, raw_matrix_file, tissue, human_donor
):
    testapp.patch_json(raw_matrix_file['@id'], {'genome_assembly': 'GCF_028641065.1'}, status=200)
    res = indexer_testapp.get(raw_matrix_file['@id'] + '@@index-data')
    errors = _assembly_errors(res)
    assert len(errors) == 1
    detail = errors[0]['detail']
    assert 'GCF_028641065.1' in detail
    assert 'Leucoraja erinaceus (NCBITaxon:7782)' in detail
    assert 'NCBITaxon:9606' in detail
    assert path_to_text(tissue['@id']) in detail
    assert path_to_text(human_donor['@id']) in detail


def test_genome_assembly_audit_reports_each_donor_once(
    testapp, indexer_testapp, raw_matrix_file, tissue, tissue_with_description
):
    # Both tissues come from the same human donor.
    testapp.patch_json(
        raw_matrix_file['@id'],
        {
            'genome_assembly': 'GRCm39',
            'samples': [tissue['@id'], tissue_with_description['@id']],
        },
        status=200,
    )
    res = indexer_testapp.get(raw_matrix_file['@id'] + '@@index-data')
    assert len(_assembly_errors(res)) == 1


@pytest.fixture
def skate_tissue(testapp, other_lab, post_taxon, controlled_term_brain):
    taxon = post_taxon('NCBITaxon:7782')
    donor = testapp.post_json('/non_human_donor', {
        'lab': other_lab['@id'],
        'taxa': taxon['@id'],
        'cxg_donor_id': 'lattice:test-cxg-nhd-skate-001',
        'status': 'current',
    }, status=201).json['@graph'][0]
    return testapp.post_json('/tissue', {
        'lab': other_lab['@id'],
        'donors': [donor['@id']],
        'sample_terms': [controlled_term_brain['@id']],
        'status': 'current',
    }, status=201).json['@graph'][0]


def test_genome_assembly_non_model_species_no_audit(
    testapp, indexer_testapp, raw_matrix_file, skate_tissue
):
    testapp.patch_json(
        raw_matrix_file['@id'],
        {'genome_assembly': 'GCF_028641065.1', 'samples': [skate_tissue['@id']]},
        status=200,
    )
    res = indexer_testapp.get(raw_matrix_file['@id'] + '@@index-data')
    assert _assembly_errors(res) == []


def test_genome_assembly_audit_flags_only_mismatched_sample(
    testapp, indexer_testapp, raw_matrix_file, tissue, skate_tissue
):
    testapp.patch_json(
        raw_matrix_file['@id'],
        {'genome_assembly': 'GCF_028641065.1', 'samples': [tissue['@id'], skate_tissue['@id']]},
        status=200,
    )
    res = indexer_testapp.get(raw_matrix_file['@id'] + '@@index-data')
    errors = _assembly_errors(res)
    assert len(errors) == 1
    assert path_to_text(tissue['@id']) in errors[0]['detail']
    assert path_to_text(skate_tissue['@id']) not in errors[0]['detail']


def test_genome_assembly_audit_depends_on_donor_and_taxa(
    indexer_testapp, raw_matrix_file, human_donor, taxon_homo_sapiens
):
    # A donor whose taxa changes later must re-audit the matrix.
    res = indexer_testapp.get(raw_matrix_file['@id'] + '@@index-data')
    assert human_donor['uuid'] in res.json['embedded_uuids']
    assert taxon_homo_sapiens['uuid'] in res.json['embedded_uuids']
