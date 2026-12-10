import itertools
import pytest

SEQUENCE_FILE_READ_COUNT = 15_000_000
CRC64NVME_BASE64_VALID = 'AAAAAAAAAAA'
TABULAR_FILE_CONTENT_TYPE = 'guide RNA sequences'
# guides_signature is unique across the portal, so every POSTed tabular file needs its own.
_GUIDES_SIGNATURE_COUNTER = itertools.count(1)


def _guides_signature():
    """Distinct valid signature per call: gsig1:set:n=1:000...001, ...002, ...003."""
    return f'gsig1:set:n=1:{next(_GUIDES_SIGNATURE_COUNTER):032x}'


RAW_MATRIX_FILE_METADATA = {
    'software': 'Cell Ranger',
    'software_version': '7.1.0',
    'genome_assembly': 'GRCh38',
    'is_multiplexed': False,
}

PROCESSED_MATRIX_FILE_METADATA = {
    'is_multiplexed': False,
}


def _file_post_body(file_type, item, tissue=None):
    """Augment POST bodies for sequence_file read_count and file-available crc64nvme_base64."""
    out = dict(item)
    if file_type == 'tabular_file':
        out.setdefault('content_type', TABULAR_FILE_CONTENT_TYPE)
        out.setdefault('guides_signature', _guides_signature())
    if file_type == 'raw_matrix_file':
        for key, value in RAW_MATRIX_FILE_METADATA.items():
            out.setdefault(key, value)
        if tissue is not None:
            out.setdefault('samples', [tissue['@id']])
    if file_type == 'processed_matrix_file':
        for key, value in PROCESSED_MATRIX_FILE_METADATA.items():
            out.setdefault(key, value)
    if (
        file_type == 'sequence_file'
        and 's3_uri' in out
        and out.get('no_file_available') is not True
    ):
        out['read_count'] = SEQUENCE_FILE_READ_COUNT
    if 's3_uri' in out and out.get('no_file_available') is not True:
        out.setdefault('crc64nvme_base64', CRC64NVME_BASE64_VALID)
    return out


def _augment_matrix_file_post(file_type, item, tissue=None):
    """Add matrix file required metadata when building matrix file POST bodies."""
    out = dict(item)
    if file_type == 'tabular_file':
        out.setdefault('content_type', TABULAR_FILE_CONTENT_TYPE)
        out.setdefault('guides_signature', _guides_signature())
    if file_type == 'raw_matrix_file':
        out.update(RAW_MATRIX_FILE_METADATA)
        if tissue is not None:
            out.setdefault('samples', [tissue['@id']])
    if file_type == 'processed_matrix_file':
        for key, value in PROCESSED_MATRIX_FILE_METADATA.items():
            out.setdefault(key, value)
    return out


# File type configurations
FILE_TYPE_CONFIGS = {
    'sequence_file': {
        'endpoint': '/sequence_file',
        'formats': ['fastq', 'cram'],
        'default_format': 'fastq',
        's3_path': 'sequence',
        'has_matrix_fields': False,
    },
    'tabular_file': {
        'endpoint': '/tabular_file',
        'formats': ['csv', 'tsv'],
        'default_format': 'csv',
        's3_path': 'tabular',
        'has_matrix_fields': False,
    },
    'raw_matrix_file': {
        'endpoint': '/raw_matrix_file',
        'formats': ['h5', 'h5ad', 'mtx'],
        'default_format': 'h5',
        's3_path': 'matrix',
        'has_matrix_fields': True,
    },
    'processed_matrix_file': {
        'endpoint': '/processed_matrix_file',
        'formats': ['h5ad'],
        'default_format': 'h5ad',
        's3_path': 'matrix',
        'has_matrix_fields': True,
    },
}


@pytest.mark.parametrize('file_type', ['sequence_file', 'tabular_file', 'raw_matrix_file', 'processed_matrix_file'])
def test_file_summary_with_aliases(testapp, file_type, request):
    fixture = request.getfixturevalue(f'{file_type}_with_aliases')
    res = testapp.get(fixture['@id'])
    alias_summaries = {
        'raw_matrix_file': 'lattice:pytest-raw-matrix-file-001',
        'processed_matrix_file': 'lattice:pytest-processed-matrix-file-001',
    }
    expected = alias_summaries.get(
        file_type,
        f'lattice:{file_type.replace("_", "-")}-001',
    )
    assert res.json.get('summary') == expected


@pytest.mark.parametrize('file_type', ['sequence_file', 'tabular_file', 'raw_matrix_file', 'processed_matrix_file'])
def test_file_summary_with_description(testapp, file_type, request):
    config = FILE_TYPE_CONFIGS[file_type]
    fixture = request.getfixturevalue(f'{file_type}_with_description')
    res = testapp.get(fixture['@id'])
    expected_summary = f'Test {file_type.replace("_", " ")}'
    assert res.json.get('summary') == expected_summary


@pytest.mark.parametrize('file_type', ['sequence_file', 'tabular_file', 'raw_matrix_file', 'processed_matrix_file'])
def test_file_summary_with_uuid(testapp, file_type, request):
    config = FILE_TYPE_CONFIGS[file_type]
    fixture = request.getfixturevalue(file_type)
    res = testapp.get(fixture['@id'])
    uuid = res.json.get('uuid')
    assert res.json.get('summary') == uuid


@pytest.mark.parametrize('file_type', ['sequence_file', 'tabular_file', 'raw_matrix_file', 'processed_matrix_file'])
def test_file_required_fields(testapp, other_lab, file_type):
    config = FILE_TYPE_CONFIGS[file_type]
    endpoint = config['endpoint']
    file_format = config['default_format']
    s3_path = config['s3_path']

    # Missing lab
    testapp.post_json(
        endpoint,
        _file_post_body(
            file_type,
            {
                'file_format': file_format,
                's3_uri': f's3://lattice-test-data/{s3_path}/required-lab.{file_format}',
            },
        ),
        status=422
    )
    # Missing file_format
    testapp.post_json(
        endpoint,
        _file_post_body(
            file_type,
            {
                'lab': other_lab['@id'],
                's3_uri': f's3://lattice-test-data/{s3_path}/required-format.{file_format}',
            },
        ),
        status=422
    )


def test_tabular_file_requires_content_type(testapp, other_lab):
    testapp.post_json(
        '/tabular_file',
        {
            'lab': other_lab['@id'],
            'file_format': 'csv',
            'guides_signature': _guides_signature(),
            's3_uri': 's3://lattice-test-data/tabular/required-content-type.csv',
            'crc64nvme_base64': CRC64NVME_BASE64_VALID,
            'status': 'current',
        },
        status=422,
    )


def test_tabular_file_content_type_enum(testapp, other_lab):
    testapp.post_json(
        '/tabular_file',
        {
            'lab': other_lab['@id'],
            'file_format': 'csv',
            'content_type': 'invalid content type',
            'guides_signature': _guides_signature(),
            's3_uri': 's3://lattice-test-data/tabular/invalid-content-type.csv',
            'crc64nvme_base64': CRC64NVME_BASE64_VALID,
            'status': 'current',
        },
        status=422,
    )


def test_tabular_file_requires_guides_signature(testapp, other_lab):
    testapp.post_json(
        '/tabular_file',
        {
            'lab': other_lab['@id'],
            'file_format': 'csv',
            'content_type': TABULAR_FILE_CONTENT_TYPE,
            's3_uri': 's3://lattice-test-data/tabular/required-guides-signature.csv',
            'crc64nvme_base64': CRC64NVME_BASE64_VALID,
            'status': 'current',
        },
        status=422,
    )


@pytest.mark.parametrize(
    'index,guides_signature',
    enumerate([
        'gsig1:set:n=0:00000000000000000000000000000000',
        'gsig1:set:n=1:0123456789abcdef0123456789abcdef',
        'gsig1:set:n=1000000:ffffffffffffffffffffffffffffffff',
    ]),
)
def test_tabular_file_guides_signature_valid(testapp, other_lab, index, guides_signature):
    res = testapp.post_json(
        '/tabular_file',
        {
            'lab': other_lab['@id'],
            'file_format': 'csv',
            'content_type': TABULAR_FILE_CONTENT_TYPE,
            'guides_signature': guides_signature,
            's3_uri': f's3://lattice-test-data/tabular/valid-signature-{index}.csv',
            'crc64nvme_base64': CRC64NVME_BASE64_VALID,
            'status': 'current',
        },
        status=201,
    )
    assert testapp.get(res.json['@graph'][0]['@id']).json['guides_signature'] == guides_signature


@pytest.mark.parametrize(
    'index,guides_signature',
    enumerate([
        'gsig1:set:n=:0123456789abcdef0123456789abcdef',        # no count
        'gsig1:set:n=-1:0123456789abcdef0123456789abcdef',      # negative count
        'gsig1:set:1:0123456789abcdef0123456789abcdef',         # missing n=
        'gsig1:set:n=1:0123456789ABCDEF0123456789ABCDEF',       # uppercase hex
        'gsig1:set:n=1:0123456789abcdef0123456789abcde',        # 31 characters
        'gsig1:set:n=1:0123456789abcdef0123456789abcdef0',      # 33 characters
        'gsig1:set:n=1:0123456789abcdef0123456789abcdeg',       # non-hex character
        'gsig2:set:n=1:0123456789abcdef0123456789abcdef',       # wrong version prefix
        'gsig1:list:n=1:0123456789abcdef0123456789abcdef',      # wrong kind
        ' gsig1:set:n=1:0123456789abcdef0123456789abcdef',      # leading space
        'gsig1:set:n=1:0123456789abcdef0123456789abcdef ',      # trailing space
        '',
    ]),
)
def test_tabular_file_guides_signature_invalid(testapp, other_lab, index, guides_signature):
    testapp.post_json(
        '/tabular_file',
        {
            'lab': other_lab['@id'],
            'file_format': 'csv',
            'content_type': TABULAR_FILE_CONTENT_TYPE,
            'guides_signature': guides_signature,
            's3_uri': f's3://lattice-test-data/tabular/invalid-signature-{index}.csv',
            'crc64nvme_base64': CRC64NVME_BASE64_VALID,
            'status': 'current',
        },
        status=422,
    )


def test_tabular_file_guides_signature_patch(testapp, tabular_file):
    updated = _guides_signature()
    res = testapp.patch_json(tabular_file['@id'], {'guides_signature': updated}, status=200)
    assert res.json['@graph'][0]['guides_signature'] == updated
    testapp.patch_json(tabular_file['@id'], {'guides_signature': 'not-a-signature'}, status=422)


def test_tabular_file_guides_signature_unique(testapp, other_lab, tabular_file):
    # A duplicate unique key is a key conflict, not a validation failure.
    testapp.post_json(
        '/tabular_file',
        {
            'lab': other_lab['@id'],
            'file_format': 'csv',
            'content_type': TABULAR_FILE_CONTENT_TYPE,
            'guides_signature': tabular_file['guides_signature'],
            's3_uri': 's3://lattice-test-data/tabular/duplicate-signature.csv',
            'crc64nvme_base64': CRC64NVME_BASE64_VALID,
            'status': 'current',
        },
        status=409,
    )


def test_tabular_file_guides_signature_unique_on_patch(testapp, tabular_file, tabular_file_tsv):
    testapp.patch_json(
        tabular_file_tsv['@id'],
        {'guides_signature': tabular_file['guides_signature']},
        status=409,
    )


def test_tabular_file_guides_signature_released_after_delete(testapp, other_lab, tabular_file):
    signature = tabular_file['guides_signature']
    testapp.patch_json(tabular_file['@id'], {'status': 'deleted'}, status=200)
    testapp.post_json(
        '/tabular_file',
        {
            'lab': other_lab['@id'],
            'file_format': 'csv',
            'content_type': TABULAR_FILE_CONTENT_TYPE,
            'guides_signature': signature,
            's3_uri': 's3://lattice-test-data/tabular/signature-reused-after-delete.csv',
            'crc64nvme_base64': CRC64NVME_BASE64_VALID,
            'status': 'current',
        },
        status=201,
    )


def test_tabular_file_resolvable_by_guides_signature(testapp, tabular_file):
    res = testapp.get(
        f'/tabular_files/{tabular_file["guides_signature"]}/?frame=object'
    ).maybe_follow(status=200)
    assert res.json['@id'] == tabular_file['@id']


@pytest.mark.parametrize('file_type', ['sequence_file', 'tabular_file', 'raw_matrix_file', 'processed_matrix_file'])
def test_file_file_format_enum(testapp, other_lab, file_type):
    config = FILE_TYPE_CONFIGS[file_type]
    endpoint = config['endpoint']
    s3_path = config['s3_path']

    testapp.post_json(
        endpoint,
        _file_post_body(
            file_type,
            {
                'lab': other_lab['@id'],
                'file_format': 'invalid_format',
                's3_uri': f's3://lattice-test-data/{s3_path}/invalid-format.dat',
                'status': 'current',
            },
        ),
        status=422
    )


@pytest.mark.parametrize(
    'file_type,file_format',
    [
        ('sequence_file', 'fastq'),
        ('sequence_file', 'cram'),
        ('tabular_file', 'csv'),
        ('tabular_file', 'tsv'),
    ]
)
def test_file_create_with_file_format_enum_values(testapp, other_lab, file_type, file_format):
    config = FILE_TYPE_CONFIGS[file_type]
    endpoint = config['endpoint']
    s3_path = config['s3_path']

    item = _file_post_body(
        file_type,
        {
            'lab': other_lab['@id'],
            'file_format': file_format,
            's3_uri': f's3://lattice-test-data/{s3_path}/enum-{file_format}.dat',
            'status': 'current',
        },
    )
    res = testapp.post_json(endpoint, item, status=201)
    assert res.json['@graph'][0]['file_format'] == file_format


@pytest.mark.parametrize('file_type', ['sequence_file', 'tabular_file', 'raw_matrix_file', 'processed_matrix_file'])
def test_file_create_success(testapp, other_lab, tissue, file_type):
    config = FILE_TYPE_CONFIGS[file_type]
    endpoint = config['endpoint']
    file_format = config['default_format']
    s3_path = config['s3_path']
    raw_tissue = tissue if file_type == 'raw_matrix_file' else None

    item = _file_post_body(
        file_type,
        {
            'lab': other_lab['@id'],
            'file_format': file_format,
            's3_uri': f's3://lattice-test-data/{s3_path}/create-success.{file_format}',
            'status': 'current',
        },
        tissue=raw_tissue,
    )
    res = testapp.post_json(endpoint, item, status=201)
    assert res.json['@graph'][0]['lab'] == other_lab['@id']
    assert res.json['@graph'][0]['file_format'] == file_format
    assert res.json['@graph'][0]['s3_uri'] == f's3://lattice-test-data/{s3_path}/create-success.{file_format}'


@pytest.mark.parametrize('file_type', ['sequence_file', 'tabular_file'])
def test_file_create_with_all_optional_fields(testapp, other_lab, file_type):
    config = FILE_TYPE_CONFIGS[file_type]
    endpoint = config['endpoint']
    file_format = config['default_format']
    s3_path = config['s3_path']

    item = _file_post_body(
        file_type,
        {
            'lab': other_lab['@id'],
            'file_format': file_format,
            's3_uri': f's3://lattice-test-data/{s3_path}/all-optional.{file_format}',
            'file_size': 1024000,
            'description': f'Test {file_type.replace("_", " ")} with all fields',
            'status': 'current',
        },
    )
    res = testapp.post_json(endpoint, item, status=201)
    assert res.json['@graph'][0]['file_size'] == 1024000
    assert res.json['@graph'][0]['description'] == f'Test {file_type.replace("_", " ")} with all fields'


@pytest.mark.parametrize('file_type', ['sequence_file', 'tabular_file'])
def test_file_file_size_minimum(testapp, other_lab, file_type):
    config = FILE_TYPE_CONFIGS[file_type]
    endpoint = config['endpoint']
    file_format = config['default_format']
    s3_path = config['s3_path']

    testapp.post_json(
        endpoint,
        _file_post_body(
            file_type,
            {
                'lab': other_lab['@id'],
                'file_format': file_format,
                's3_uri': f's3://lattice-test-data/{s3_path}/invalid-filesize.{file_format}',
                'file_size': -1,
                'status': 'current',
            },
        ),
        status=422
    )


@pytest.mark.parametrize('file_type', ['sequence_file', 'tabular_file', 'raw_matrix_file', 'processed_matrix_file'])
def test_file_requires_s3_uri_when_file_available(testapp, other_lab, file_type):
    config = FILE_TYPE_CONFIGS[file_type]
    endpoint = config['endpoint']
    file_format = config['default_format']

    testapp.post_json(
        endpoint,
        _augment_matrix_file_post(
            file_type,
            {
                'lab': other_lab['@id'],
                'file_format': file_format,
                'no_file_available': False,
                'status': 'current',
            },
        ),
        status=422
    )


@pytest.mark.parametrize('file_type', ['sequence_file', 'tabular_file', 'raw_matrix_file', 'processed_matrix_file'])
def test_file_accepts_no_file_available_without_s3_uri(testapp, other_lab, tissue, file_type):
    config = FILE_TYPE_CONFIGS[file_type]
    endpoint = config['endpoint']
    file_format = config['default_format']
    raw_tissue = tissue if file_type == 'raw_matrix_file' else None

    res = testapp.post_json(
        endpoint,
        _augment_matrix_file_post(
            file_type,
            {
                'lab': other_lab['@id'],
                'file_format': file_format,
                'no_file_available': True,
                'status': 'current',
            },
            tissue=raw_tissue,
        ),
        status=201
    )
    assert res.json['@graph'][0]['no_file_available'] is True
    assert 'crc64nvme_base64' not in res.json['@graph'][0]


@pytest.mark.parametrize('file_type', ['sequence_file', 'tabular_file', 'raw_matrix_file', 'processed_matrix_file'])
@pytest.mark.parametrize('no_file_available', [None, False, True])
def test_file_create_success_no_file_available_modes(testapp, other_lab, tissue, file_type, no_file_available):
    config = FILE_TYPE_CONFIGS[file_type]
    endpoint = config['endpoint']
    file_format = config['default_format']
    s3_path = config['s3_path']
    raw_tissue = tissue if file_type == 'raw_matrix_file' else None

    item = _augment_matrix_file_post(
        file_type,
        {
            'lab': other_lab['@id'],
            'file_format': file_format,
            'status': 'current',
        },
        tissue=raw_tissue,
    )

    if no_file_available is True:
        item['no_file_available'] = True
    else:
        item['s3_uri'] = (
            f's3://lattice-test-data/{s3_path}/create-mode-'
            f'{str(no_file_available).lower()}.{file_format}'
        )
        item['crc64nvme_base64'] = CRC64NVME_BASE64_VALID
        if no_file_available is False:
            item['no_file_available'] = False
        if file_type == 'sequence_file':
            item['read_count'] = SEQUENCE_FILE_READ_COUNT
        if config['has_matrix_fields']:
            item['feature_keys'] = ['Ensembl gene ID', 'gene symbol']
            item['observation_count'] = 1000
            item['feature_counts'] = [{'feature_type': 'gene', 'feature_count': 14000}]

    res = testapp.post_json(endpoint, item, status=201)
    posted = res.json['@graph'][0]
    if no_file_available is True:
        assert posted['no_file_available'] is True
        assert 's3_uri' not in posted
        assert 'crc64nvme_base64' not in posted
    else:
        assert posted['s3_uri'] == item['s3_uri']
        assert posted['crc64nvme_base64'] == CRC64NVME_BASE64_VALID


@pytest.mark.parametrize('file_type', ['sequence_file', 'tabular_file', 'raw_matrix_file', 'processed_matrix_file'])
def test_file_requires_crc64nvme_when_file_available(testapp, other_lab, file_type):
    config = FILE_TYPE_CONFIGS[file_type]
    endpoint = config['endpoint']
    file_format = config['default_format']
    s3_path = config['s3_path']

    item = _augment_matrix_file_post(
        file_type,
        {
            'lab': other_lab['@id'],
            'file_format': file_format,
            's3_uri': f's3://lattice-test-data/{s3_path}/missing-crc.{file_format}',
            'no_file_available': False,
            'status': 'current',
        },
    )
    if file_type == 'sequence_file':
        item['read_count'] = SEQUENCE_FILE_READ_COUNT
    if config['has_matrix_fields']:
        item['feature_keys'] = ['Ensembl gene ID', 'gene symbol']
        item['observation_count'] = 1000
        item['feature_counts'] = [{'feature_type': 'gene', 'feature_count': 14000}]
    testapp.post_json(endpoint, item, status=422)


@pytest.mark.parametrize(
    'file_type,invalid_crc',
    [
        ('sequence_file', 'AAAAAAAAAA'),
        ('sequence_file', 'AAAAAAAAAAA!'),
        ('sequence_file', 'AAAAAAAAAAAA'),
        ('tabular_file', 'AAAAAAAAAA'),
        ('raw_matrix_file', 'AAAAAAAAAAA==='),
        ('processed_matrix_file', 'not-base64!!'),
        ('sequence_file', CRC64NVME_BASE64_VALID + '\n'),
        ('raw_matrix_file', CRC64NVME_BASE64_VALID + '\n'),
    ],
)
def test_file_rejects_invalid_crc64nvme_base64(testapp, other_lab, file_type, invalid_crc):
    config = FILE_TYPE_CONFIGS[file_type]
    endpoint = config['endpoint']
    file_format = config['default_format']
    s3_path = config['s3_path']

    item = _augment_matrix_file_post(
        file_type,
        {
            'lab': other_lab['@id'],
            'file_format': file_format,
            's3_uri': f's3://lattice-test-data/{s3_path}/bad-crc.{file_format}',
            'no_file_available': False,
            'crc64nvme_base64': invalid_crc,
            'status': 'current',
        },
    )
    if file_type == 'sequence_file':
        item['read_count'] = SEQUENCE_FILE_READ_COUNT
    if config['has_matrix_fields']:
        item['feature_keys'] = ['Ensembl gene ID', 'gene symbol']
        item['observation_count'] = 1000
        item['feature_counts'] = [{'feature_type': 'gene', 'feature_count': 14000}]
    testapp.post_json(endpoint, item, status=422)


@pytest.mark.parametrize('file_type', ['sequence_file', 'tabular_file', 'raw_matrix_file', 'processed_matrix_file'])
def test_file_rejects_s3_uri_when_no_file_available_true(testapp, other_lab, file_type):
    config = FILE_TYPE_CONFIGS[file_type]
    endpoint = config['endpoint']
    file_format = config['default_format']
    s3_path = config['s3_path']

    testapp.post_json(
        endpoint,
        _file_post_body(
            file_type,
            {
                'lab': other_lab['@id'],
                'file_format': file_format,
                's3_uri': f's3://lattice-test-data/{s3_path}/conflict.{file_format}',
                'no_file_available': True,
                'status': 'current',
            },
        ),
        status=422
    )


@pytest.mark.parametrize('file_type', ['sequence_file', 'tabular_file'])
def test_file_rejects_non_s3_uri_prefix(testapp, other_lab, file_type):
    config = FILE_TYPE_CONFIGS[file_type]
    endpoint = config['endpoint']
    file_format = config['default_format']

    testapp.post_json(
        endpoint,
        _file_post_body(
            file_type,
            {
                'lab': other_lab['@id'],
                'file_format': file_format,
                's3_uri': f'https://bucket/path/file.{file_format}',
                'status': 'current',
            },
        ),
        status=422
    )


@pytest.mark.parametrize(
    'file_type,invalid_uri',
    [
        ('raw_matrix_file', 'https://igvfd-test-data/matrix/file.h5'),
        ('raw_matrix_file', '/mnt/data/file.h5'),
        ('raw_matrix_file', 'gs://bucket/file.h5'),
        ('processed_matrix_file', 'https://igvfd-test-data/matrix/file.h5ad'),
        ('processed_matrix_file', '/mnt/data/file.h5ad'),
        ('processed_matrix_file', 'gs://bucket/file.h5ad'),
    ]
)
def test_file_rejects_invalid_s3_uri_prefix(testapp, other_lab, file_type, invalid_uri):
    config = FILE_TYPE_CONFIGS[file_type]
    endpoint = config['endpoint']
    file_format = config['default_format']

    testapp.post_json(
        endpoint,
        _augment_matrix_file_post(
            file_type,
            {
                'lab': other_lab['@id'],
                'file_format': file_format,
                's3_uri': invalid_uri,
                'crc64nvme_base64': CRC64NVME_BASE64_VALID,
                'feature_keys': ['Ensembl gene ID', 'gene symbol'],
                'observation_count': 1000,
                'feature_counts': [{'feature_type': 'gene', 'feature_count': 14000}],
                'status': 'current',
            },
        ),
        status=422
    )


@pytest.mark.parametrize('file_type', ['raw_matrix_file', 'processed_matrix_file'])
def test_matrix_file_create_with_shared_matrix_fields(testapp, other_lab, tissue, file_type):
    config = FILE_TYPE_CONFIGS[file_type]
    endpoint = config['endpoint']
    file_format = config['default_format']
    s3_path = config['s3_path']
    raw_tissue = tissue if file_type == 'raw_matrix_file' else None

    res = testapp.post_json(
        endpoint,
        _augment_matrix_file_post(
            file_type,
            {
                'lab': other_lab['@id'],
                'file_format': file_format,
                's3_uri': f's3://lattice-test-data/{s3_path}/create-shared-fields.{file_format}',
                'crc64nvme_base64': CRC64NVME_BASE64_VALID,
                'feature_keys': ['Ensembl gene ID', 'gene symbol'],
                'observation_count': 1000,
                'feature_counts': [{'feature_type': 'gene', 'feature_count': 14000}],
                'status': 'current',
            },
            tissue=raw_tissue,
        ),
        status=201
    )
    assert res.json['@graph'][0]['feature_keys'] == ['Ensembl gene ID', 'gene symbol']
    assert res.json['@graph'][0]['observation_count'] == 1000


@pytest.mark.parametrize('file_type', ['raw_matrix_file', 'processed_matrix_file'])
def test_matrix_file_rejects_invalid_feature_key(testapp, other_lab, file_type):
    config = FILE_TYPE_CONFIGS[file_type]
    endpoint = config['endpoint']
    file_format = config['default_format']
    s3_path = config['s3_path']

    testapp.post_json(
        endpoint,
        _augment_matrix_file_post(
            file_type,
            {
                'lab': other_lab['@id'],
                'file_format': file_format,
                's3_uri': f's3://lattice-test-data/{s3_path}/invalid-feature-key.{file_format}',
                'crc64nvme_base64': CRC64NVME_BASE64_VALID,
                'feature_keys': ['invalid feature key'],
                'observation_count': 1000,
                'feature_counts': [{'feature_type': 'gene', 'feature_count': 14000}],
                'status': 'current',
            },
        ),
        status=422
    )


@pytest.mark.parametrize('file_type', ['raw_matrix_file', 'processed_matrix_file'])
def test_matrix_file_rejects_invalid_feature_counts_shape(testapp, other_lab, file_type):
    config = FILE_TYPE_CONFIGS[file_type]
    endpoint = config['endpoint']
    file_format = config['default_format']
    s3_path = config['s3_path']

    testapp.post_json(
        endpoint,
        _augment_matrix_file_post(
            file_type,
            {
                'lab': other_lab['@id'],
                'file_format': file_format,
                's3_uri': f's3://lattice-test-data/{s3_path}/invalid-feature-counts.{file_format}',
                'crc64nvme_base64': CRC64NVME_BASE64_VALID,
                'feature_keys': ['Ensembl gene ID', 'gene symbol'],
                'observation_count': 1000,
                'feature_counts': [{'feature_type': 'gene'}],
                'status': 'current',
            },
        ),
        status=422
    )


def test_sequence_file_requires_read_count_when_file_available(testapp, other_lab):
    testapp.post_json(
        '/sequence_file',
        {
            'lab': other_lab['@id'],
            'file_format': 'fastq',
            's3_uri': 's3://lattice-test-data/sequence/missing-read-count.fastq.gz',
            'crc64nvme_base64': CRC64NVME_BASE64_VALID,
            'status': 'current',
        },
        status=422,
    )


def test_sequence_file_rejects_negative_read_count(testapp, other_lab):
    testapp.post_json(
        '/sequence_file',
        {
            'lab': other_lab['@id'],
            'file_format': 'fastq',
            's3_uri': 's3://lattice-test-data/sequence/negative-read-count.fastq.gz',
            'crc64nvme_base64': CRC64NVME_BASE64_VALID,
            'read_count': -1,
            'status': 'current',
        },
        status=422,
    )


def test_tabular_file_omits_read_count(testapp, other_lab):
    res = testapp.post_json(
        '/tabular_file',
        {
            'lab': other_lab['@id'],
            'file_format': 'csv',
            'content_type': TABULAR_FILE_CONTENT_TYPE,
            'guides_signature': _guides_signature(),
            's3_uri': 's3://lattice-test-data/tabular/no-read-count.csv',
            'crc64nvme_base64': CRC64NVME_BASE64_VALID,
            'status': 'current',
        },
        status=201,
    )
    assert 'read_count' not in res.json['@graph'][0]


def test_raw_matrix_file_omits_read_count(testapp, other_lab, tissue):
    res = testapp.post_json(
        '/raw_matrix_file',
        _augment_matrix_file_post(
            'raw_matrix_file',
            {
                'lab': other_lab['@id'],
                'file_format': 'h5',
                's3_uri': 's3://lattice-test-data/matrix/no-read-count.h5',
                'crc64nvme_base64': CRC64NVME_BASE64_VALID,
                'feature_keys': ['Ensembl gene ID', 'gene symbol'],
                'observation_count': 1000,
                'feature_counts': [{'feature_type': 'gene', 'feature_count': 14000}],
                'status': 'current',
            },
            tissue=tissue,
        ),
        status=201,
    )
    assert 'read_count' not in res.json['@graph'][0]


def test_tabular_file_rejects_read_count(testapp, other_lab):
    testapp.post_json(
        '/tabular_file',
        {
            'lab': other_lab['@id'],
            'file_format': 'csv',
            'content_type': TABULAR_FILE_CONTENT_TYPE,
            'guides_signature': _guides_signature(),
            's3_uri': 's3://lattice-test-data/tabular/read-count-not-allowed.csv',
            'crc64nvme_base64': CRC64NVME_BASE64_VALID,
            'read_count': 100,
            'status': 'current',
        },
        status=422,
    )


def test_sequence_file_reverse_links_include_read_and_index_slots(
    testapp,
    other_lab,
    sequence_file,
    sequence_file_with_aliases,
    sequence_file_with_description,
    droplet_based_library,
):
    read_set = testapp.post_json(
        '/sequence_file_set',
        {
            'lab': other_lab['@id'],
            'library': droplet_based_library['@id'],
            'run_cardinality': 'single-end',
            'read1': sequence_file['@id'],
            'status': 'current',
        },
        status=201,
    ).json['@graph'][0]

    index_set = testapp.post_json(
        '/sequence_file_set',
        {
            'lab': other_lab['@id'],
            'library': droplet_based_library['@id'],
            'run_cardinality': 'paired-end-with-index',
            'read1': sequence_file_with_description['@id'],
            'read2': sequence_file['@id'],
            'index1': sequence_file_with_aliases['@id'],
            'status': 'current',
        },
        status=201,
    ).json['@graph'][0]

    sequence_file_res = testapp.get(sequence_file['@id']).json
    assert read_set['@id'] in sequence_file_res['sequence_file_sets']
    assert index_set['@id'] in sequence_file_res['sequence_file_sets']

    index_file_res = testapp.get(sequence_file_with_aliases['@id']).json
    assert index_set['@id'] in index_file_res['sequence_file_sets']


def test_sequence_file_reverse_links_include_cram_slots(
    testapp,
    other_lab,
    sequence_file_cram,
    droplet_based_library,
):
    cram_set = testapp.post_json(
        '/sequence_file_set',
        {
            'lab': other_lab['@id'],
            'library': droplet_based_library['@id'],
            'run_cardinality': 'single-end',
            'untrimmed_cram': sequence_file_cram['@id'],
            'status': 'current',
        },
        status=201,
    ).json['@graph'][0]

    sequence_file_res = testapp.get(sequence_file_cram['@id']).json
    assert cram_set['@id'] in sequence_file_res['sequence_file_sets']


SRA_GB = 10**9
SRA_READ_COUNT = 2_000_000_000


def _post_sra_fastq(testapp, lab, name, file_size, read_count=SRA_READ_COUNT, **extra):
    item = {
        'lab': lab['@id'],
        'file_format': 'fastq',
        's3_uri': f's3://lattice-test-data/sequence/{name}',
        'crc64nvme_base64': CRC64NVME_BASE64_VALID,
        'read_count': read_count,
        'file_size': file_size,
        'status': 'current',
        **extra,
    }
    if file_size is None:
        del item['file_size']
    return testapp.post_json('/sequence_file', item, status=201).json['@graph'][0]


def _post_sra_set(testapp, lab, library, run_cardinality, **slots):
    item = {
        'lab': lab['@id'],
        'library': library['@id'],
        'run_cardinality': run_cardinality,
        'status': 'current',
    }
    item.update({slot: f['@id'] for slot, f in slots.items()})
    return testapp.post_json('/sequence_file_set', item, status=201).json['@graph'][0]


def _sra_names(testapp, f):
    return testapp.get(f['@id']).json.get('sra_file_names')


def _sra_parts(stem, n):
    return [f'{stem}.part{k:03d}.fastq.gz' for k in range(1, n + 1)]


def test_sequence_file_sra_file_names_absent_without_set(testapp, other_lab):
    lone = _post_sra_fastq(testapp, other_lab, 'SRA0_R1_001.fastq.gz', 10 * SRA_GB)
    assert 'sra_file_names' not in testapp.get(lone['@id']).json


def test_sequence_file_sra_file_names_unsplit_paired_end(testapp, other_lab, droplet_based_library):
    r1 = _post_sra_fastq(testapp, other_lab, 'SRA1_R1_001.fastq.gz', 40 * SRA_GB)
    r2 = _post_sra_fastq(testapp, other_lab, 'SRA1_R2_001.fastq.gz', 99_999_999_999)
    _post_sra_set(testapp, other_lab, droplet_based_library, 'paired-end', read1=r1, read2=r2)
    assert _sra_names(testapp, r1) == ['SRA1_R1_001.fastq.gz']
    assert _sra_names(testapp, r2) == ['SRA1_R2_001.fastq.gz']


def test_sequence_file_sra_file_names_dual_index_splits_every_mate(
    testapp, other_lab, droplet_based_library
):
    files = {
        'read1': _post_sra_fastq(testapp, other_lab, 'SRA2_R1_001.fastq.gz', 45 * SRA_GB),
        'read2': _post_sra_fastq(testapp, other_lab, 'SRA2_R2_001.fastq.gz', 160 * SRA_GB + 1),
        'index1': _post_sra_fastq(testapp, other_lab, 'SRA2_I1_001.fastq.gz', 6 * SRA_GB),
        'index2': _post_sra_fastq(testapp, other_lab, 'SRA2_I2_001.fastq.gz', 6 * SRA_GB),
    }
    _post_sra_set(testapp, other_lab, droplet_based_library, 'paired-end-with-dual-index', **files)
    for slot, tag in (('read1', 'R1'), ('read2', 'R2'), ('index1', 'I1'), ('index2', 'I2')):
        assert _sra_names(testapp, files[slot]) == _sra_parts(f'SRA2_{tag}_001', 3)


def test_sequence_file_sra_file_names_triplet_read3_shares_count(
    testapp, other_lab, droplet_based_library
):
    files = {
        'read1': _post_sra_fastq(testapp, other_lab, 'SRA3_R1_001.fastq.gz', 150 * SRA_GB),
        'read2': _post_sra_fastq(testapp, other_lab, 'SRA3_R2_001.fastq.gz', 12 * SRA_GB),
        'read3': _post_sra_fastq(testapp, other_lab, 'SRA3_R3_001.fastq.gz', 151 * SRA_GB),
    }
    _post_sra_set(testapp, other_lab, droplet_based_library, 'triplet', **files)
    assert _sra_names(testapp, files['read3']) == _sra_parts('SRA3_R3_001', 2)
    assert _sra_names(testapp, files['read2']) == _sra_parts('SRA3_R2_001', 2)


def test_sequence_file_sra_file_names_fq_gz_chunks_end_in_fastq_gz(
    testapp, other_lab, droplet_based_library
):
    r1 = _post_sra_fastq(testapp, other_lab, 'run.v2.SRA4_R1.fq.gz', 120 * SRA_GB)
    _post_sra_set(testapp, other_lab, droplet_based_library, 'single-end', read1=r1)
    assert _sra_names(testapp, r1) == [
        'run.v2.SRA4_R1.part001.fastq.gz',
        'run.v2.SRA4_R1.part002.fastq.gz',
    ]


def test_sequence_file_sra_file_names_absent_for_cram(
    testapp, other_lab, sequence_file_cram, droplet_based_library
):
    _post_sra_set(testapp, other_lab, droplet_based_library, 'single-end', untrimmed_cram=sequence_file_cram)
    assert 'sra_file_names' not in testapp.get(sequence_file_cram['@id']).json


def test_sequence_file_sra_file_names_absent_when_mate_lacks_file_size(
    testapp, other_lab, droplet_based_library
):
    r1 = _post_sra_fastq(testapp, other_lab, 'SRA5_R1_001.fastq.gz', 40 * SRA_GB)
    r2 = _post_sra_fastq(testapp, other_lab, 'SRA5_R2_001.fastq.gz', None)
    _post_sra_set(testapp, other_lab, droplet_based_library, 'paired-end', read1=r1, read2=r2)
    assert _sra_names(testapp, r1) is None
    assert _sra_names(testapp, r2) is None


def test_sequence_file_sra_file_names_absent_when_mate_in_two_sets_until_one_deleted(
    testapp, other_lab, droplet_based_library
):
    r1 = _post_sra_fastq(testapp, other_lab, 'SRA6_R1_001.fastq.gz', 40 * SRA_GB)
    r2 = _post_sra_fastq(testapp, other_lab, 'SRA6_R2_001.fastq.gz', 40 * SRA_GB)
    other_r1 = _post_sra_fastq(testapp, other_lab, 'SRA6b_R1_001.fastq.gz', 40 * SRA_GB)
    _post_sra_set(testapp, other_lab, droplet_based_library, 'paired-end', read1=r1, read2=r2)
    second = _post_sra_set(testapp, other_lab, droplet_based_library, 'paired-end', read1=other_r1, read2=r2)
    # r2 sits in two sets: no names for it, nor for its mates in either set
    for f in (r1, r2, other_r1):
        assert _sra_names(testapp, f) is None
    testapp.patch_json(second['@id'], {'status': 'deleted'}, status=200)
    assert _sra_names(testapp, r1) == ['SRA6_R1_001.fastq.gz']
    assert _sra_names(testapp, r2) == ['SRA6_R2_001.fastq.gz']
    assert _sra_names(testapp, other_r1) is None


def test_sequence_file_sra_file_names_keep_deleted_mate(
    testapp, other_lab, droplet_based_library
):
    r1 = _post_sra_fastq(testapp, other_lab, 'SRA9_R1_001.fastq.gz', 45 * SRA_GB)
    r2 = _post_sra_fastq(testapp, other_lab, 'SRA9_R2_001.fastq.gz', 160 * SRA_GB + 1)
    _post_sra_set(testapp, other_lab, droplet_based_library, 'paired-end', read1=r1, read2=r2)
    testapp.patch_json(r2['@id'], {'status': 'deleted'}, status=200)
    # fastq_chunker ignores file status, so the deleted R2 still sets the chunk count
    assert _sra_names(testapp, r1) == _sra_parts('SRA9_R1_001', 3)
    assert _sra_names(testapp, r2) == _sra_parts('SRA9_R2_001', 3)


def test_sequence_file_sra_file_names_absent_when_file_in_two_slots_of_one_set(
    testapp, other_lab, droplet_based_library
):
    r1 = _post_sra_fastq(testapp, other_lab, 'SRA7_R1_001.fastq.gz', 40 * SRA_GB)
    _post_sra_set(testapp, other_lab, droplet_based_library, 'paired-end', read1=r1, read2=r1)
    assert _sra_names(testapp, r1) is None


def test_sequence_file_sra_file_names_follow_mate_file_size_patch(
    testapp, other_lab, droplet_based_library
):
    r1 = _post_sra_fastq(testapp, other_lab, 'SRA8_R1_001.fastq.gz', 45 * SRA_GB)
    r2 = _post_sra_fastq(testapp, other_lab, 'SRA8_R2_001.fastq.gz', 50 * SRA_GB)
    _post_sra_set(testapp, other_lab, droplet_based_library, 'paired-end', read1=r1, read2=r2)
    assert _sra_names(testapp, r1) == ['SRA8_R1_001.fastq.gz']
    testapp.patch_json(r2['@id'], {'file_size': 160 * SRA_GB + 1}, status=200)
    assert _sra_names(testapp, r1) == _sra_parts('SRA8_R1_001', 3)


def test_raw_matrix_file_accepts_new_feature_keys(testapp, other_lab, tissue):
    res = testapp.post_json(
        '/raw_matrix_file',
        _augment_matrix_file_post(
            'raw_matrix_file',
            {
                'lab': other_lab['@id'],
                'file_format': 'h5',
                's3_uri': 's3://lattice-test-data/matrix/new-feature-keys.h5',
                'crc64nvme_base64': CRC64NVME_BASE64_VALID,
                'feature_keys': ['crispr guide ID', 'hash oligo'],
                'observation_count': 500,
                'feature_counts': [{'feature_type': 'gene', 'feature_count': 1000}],
                'status': 'current',
            },
            tissue=tissue,
        ),
        status=201,
    )
    assert set(res.json['@graph'][0]['feature_keys']) == {'crispr guide ID', 'hash oligo'}


def test_processed_matrix_file_rejects_raw_only_feature_keys(testapp, other_lab):
    testapp.post_json(
        '/processed_matrix_file',
        {
            'lab': other_lab['@id'],
            'file_format': 'h5ad',
            's3_uri': 's3://lattice-test-data/matrix/reject-raw-feature-key.h5ad',
            'crc64nvme_base64': CRC64NVME_BASE64_VALID,
            'feature_keys': ['crispr guide ID'],
            'observation_count': 500,
            'feature_counts': [{'feature_type': 'gene', 'feature_count': 1000}],
            'is_multiplexed': False,
            'status': 'current',
        },
        status=422,
    )


@pytest.mark.parametrize('file_type', ['raw_matrix_file', 'processed_matrix_file'])
def test_matrix_file_accepts_guide_capture_feature_type(testapp, other_lab, tissue, file_type):
    config = FILE_TYPE_CONFIGS[file_type]
    endpoint = config['endpoint']
    file_format = config['default_format']
    s3_path = config['s3_path']
    raw_tissue = tissue if file_type == 'raw_matrix_file' else None

    res = testapp.post_json(
        endpoint,
        _augment_matrix_file_post(
            file_type,
            {
                'lab': other_lab['@id'],
                'file_format': file_format,
                's3_uri': f's3://lattice-test-data/{s3_path}/guide-capture.{file_format}',
                'crc64nvme_base64': CRC64NVME_BASE64_VALID,
                'feature_keys': ['Ensembl gene ID'],
                'observation_count': 800,
                'feature_counts': [{'feature_type': 'guide capture', 'feature_count': 2000}],
                'status': 'current',
            },
            tissue=raw_tissue,
        ),
        status=201,
    )
    assert res.json['@graph'][0]['feature_counts'][0]['feature_type'] == 'guide capture'


def test_raw_matrix_file_accepts_hash_oligo_feature_type(testapp, other_lab, tissue):
    res = testapp.post_json(
        '/raw_matrix_file',
        _augment_matrix_file_post(
            'raw_matrix_file',
            {
                'lab': other_lab['@id'],
                'file_format': 'h5',
                's3_uri': 's3://lattice-test-data/matrix/hash-oligo.h5',
                'crc64nvme_base64': CRC64NVME_BASE64_VALID,
                'feature_keys': ['hash oligo'],
                'observation_count': 800,
                'feature_counts': [{'feature_type': 'hash oligo', 'feature_count': 1500}],
                'status': 'current',
            },
            tissue=tissue,
        ),
        status=201,
    )
    assert res.json['@graph'][0]['feature_counts'][0]['feature_type'] == 'hash oligo'


def test_processed_matrix_file_rejects_hash_oligo_feature_type(testapp, other_lab):
    testapp.post_json(
        '/processed_matrix_file',
        {
            'lab': other_lab['@id'],
            'file_format': 'h5ad',
            's3_uri': 's3://lattice-test-data/matrix/reject-hash-oligo-feature-type.h5ad',
            'crc64nvme_base64': CRC64NVME_BASE64_VALID,
            'feature_keys': ['Ensembl gene ID'],
            'observation_count': 500,
            'feature_counts': [{'feature_type': 'hash oligo', 'feature_count': 1000}],
            'is_multiplexed': False,
            'status': 'current',
        },
        status=422,
    )


@pytest.mark.parametrize('file_type', ['raw_matrix_file', 'processed_matrix_file'])
def test_matrix_file_create_with_samples(testapp, other_lab, tissue, file_type):
    config = FILE_TYPE_CONFIGS[file_type]
    endpoint = config['endpoint']
    file_format = config['default_format']
    s3_path = config['s3_path']

    res = testapp.post_json(
        endpoint,
        _augment_matrix_file_post(
            file_type,
            {
                'lab': other_lab['@id'],
                'file_format': file_format,
                's3_uri': f's3://lattice-test-data/{s3_path}/with-samples.{file_format}',
                'crc64nvme_base64': CRC64NVME_BASE64_VALID,
                'samples': [tissue['@id']],
                'status': 'current',
            },
        ),
        status=201,
    )
    assert tissue['@id'] in res.json['@graph'][0]['samples']


@pytest.mark.parametrize('file_type', ['raw_matrix_file', 'processed_matrix_file'])
def test_matrix_file_patch_samples(testapp, other_lab, tissue, file_type):
    config = FILE_TYPE_CONFIGS[file_type]
    endpoint = config['endpoint']
    file_format = config['default_format']
    s3_path = config['s3_path']
    raw_tissue = tissue if file_type == 'raw_matrix_file' else None
    post_body = {
        'lab': other_lab['@id'],
        'file_format': file_format,
        's3_uri': f's3://lattice-test-data/{s3_path}/patch-samples.{file_format}',
        'crc64nvme_base64': CRC64NVME_BASE64_VALID,
        'status': 'current',
    }
    if file_type == 'raw_matrix_file':
        post_body['samples'] = [tissue['@id']]

    res = testapp.post_json(
        endpoint,
        _augment_matrix_file_post(
            file_type,
            post_body,
            tissue=raw_tissue,
        ),
        status=201,
    )
    file_id = res.json['@graph'][0]['@id']
    patched = testapp.patch_json(
        file_id,
        {'samples': [tissue['@id']]},
        status=200,
    )
    assert tissue['@id'] in patched.json['@graph'][0]['samples']


def test_raw_matrix_file_required_processing_metadata(testapp, other_lab):
    testapp.post_json(
        '/raw_matrix_file',
        {
            'lab': other_lab['@id'],
            'file_format': 'h5',
            'no_file_available': True,
            'status': 'current',
        },
        status=422,
    )


def test_raw_matrix_file_software_version_optional(testapp, other_lab, tissue):
    res = testapp.post_json(
        '/raw_matrix_file',
        {
            'lab': other_lab['@id'],
            'file_format': 'h5',
            'no_file_available': True,
            'software': 'Cell Ranger',
            'genome_assembly': 'GRCh38',
            'is_multiplexed': False,
            'samples': [tissue['@id']],
            'status': 'current',
        },
        status=201,
    )
    assert 'software_version' not in res.json['@graph'][0]


def test_raw_matrix_file_h5ad_format_accepted(testapp, other_lab, tissue):
    res = testapp.post_json(
        '/raw_matrix_file',
        {
            'lab': other_lab['@id'],
            'file_format': 'h5ad',
            'no_file_available': True,
            'software': 'Cell Ranger',
            'software_version': '7.1.0',
            'genome_assembly': 'GRCh38',
            'is_multiplexed': False,
            'samples': [tissue['@id']],
            'status': 'current',
        },
        status=201,
    )
    assert res.json['@graph'][0]['file_format'] == 'h5ad'


def test_raw_matrix_file_mtx_format_accepted(testapp, other_lab, tissue):
    res = testapp.post_json(
        '/raw_matrix_file',
        {
            'lab': other_lab['@id'],
            'file_format': 'mtx',
            'no_file_available': True,
            'software': 'Cell Ranger',
            'software_version': '7.1.0',
            'genome_assembly': 'GRCh38',
            'is_multiplexed': False,
            'samples': [tissue['@id']],
            'status': 'current',
        },
        status=201,
    )
    assert res.json['@graph'][0]['file_format'] == 'mtx'


def test_processed_matrix_file_rejects_mtx_format(testapp, other_lab):
    testapp.post_json(
        '/processed_matrix_file',
        {
            'lab': other_lab['@id'],
            'file_format': 'mtx',
            'no_file_available': True,
            'is_multiplexed': False,
            'status': 'current',
        },
        status=422,
    )


def test_processed_matrix_file_is_multiplexed_required(testapp, other_lab):
    testapp.post_json(
        '/processed_matrix_file',
        {
            'lab': other_lab['@id'],
            'file_format': 'h5ad',
            'no_file_available': True,
            'status': 'current',
        },
        status=422,
    )


def test_raw_matrix_file_is_multiplexed_true(testapp, other_lab, tissue):
    res = testapp.post_json(
        '/raw_matrix_file',
        {
            'lab': other_lab['@id'],
            'file_format': 'h5',
            'no_file_available': True,
            'software': 'Cell Ranger',
            'software_version': '7.1.0',
            'genome_assembly': 'GRCh38',
            'is_multiplexed': True,
            'samples': [tissue['@id']],
            'status': 'current',
        },
        status=201,
    )
    assert res.json['@graph'][0]['is_multiplexed'] is True


def test_processed_matrix_file_is_multiplexed_false(testapp, other_lab):
    res = testapp.post_json(
        '/processed_matrix_file',
        {
            'lab': other_lab['@id'],
            'file_format': 'h5ad',
            'no_file_available': True,
            'is_multiplexed': False,
            'status': 'current',
        },
        status=201,
    )
    assert res.json['@graph'][0]['is_multiplexed'] is False


def test_raw_matrix_file_rejects_genome_annotation(testapp, other_lab):
    testapp.post_json(
        '/raw_matrix_file',
        {
            'lab': other_lab['@id'],
            'file_format': 'h5',
            'no_file_available': True,
            'status': 'current',
            **RAW_MATRIX_FILE_METADATA,
            'genome_annotation': 'GENCODE v44',
        },
        status=422,
    )


def test_raw_matrix_file_missing_samples_rejected(testapp, other_lab):
    testapp.post_json(
        '/raw_matrix_file',
        {
            'lab': other_lab['@id'],
            'file_format': 'h5',
            'no_file_available': True,
            'status': 'current',
            **RAW_MATRIX_FILE_METADATA,
        },
        status=422,
    )


@pytest.mark.parametrize('missing_field', ['software', 'genome_assembly', 'is_multiplexed', 'samples'])
def test_raw_matrix_file_missing_required_processing_field(
    testapp, other_lab, tissue, missing_field
):
    item = {
        'lab': other_lab['@id'],
        'file_format': 'h5',
        'no_file_available': True,
        'status': 'current',
        **RAW_MATRIX_FILE_METADATA,
        'samples': [tissue['@id']],
    }
    del item[missing_field]
    testapp.post_json('/raw_matrix_file', item, status=422)


def test_raw_matrix_file_genome_assembly_enum(testapp, other_lab):
    testapp.post_json(
        '/raw_matrix_file',
        {
            'lab': other_lab['@id'],
            'file_format': 'h5',
            'no_file_available': True,
            'status': 'current',
            **RAW_MATRIX_FILE_METADATA,
            'genome_assembly': 'invalid_assembly',
        },
        status=422,
    )


@pytest.mark.parametrize('genome_assembly', ['GCF_028641065.1_Leri_hhj_1', 'GCF_028641065', 'Leri_hhj_1'])
def test_raw_matrix_file_genome_assembly_rejects_non_accession_spellings(
    testapp, other_lab, tissue, genome_assembly
):
    testapp.post_json(
        '/raw_matrix_file',
        {
            'lab': other_lab['@id'],
            'file_format': 'h5',
            'no_file_available': True,
            'status': 'current',
            **RAW_MATRIX_FILE_METADATA,
            'genome_assembly': genome_assembly,
            'samples': [tissue['@id']],
        },
        status=422,
    )


@pytest.mark.parametrize('genome_assembly', [
    'GRCh38',
    'GRCm39',
    'GRCz11',
    'GCF_028641065.1',
    'GCA_048537945.1',
    'lab_assembled_sackow_v01',
    'lab_assembled_platynereis_v01',
])
def test_raw_matrix_file_genome_assembly_values(testapp, other_lab, tissue, genome_assembly):
    res = testapp.post_json(
        '/raw_matrix_file',
        {
            'lab': other_lab['@id'],
            'file_format': 'h5',
            'no_file_available': True,
            'status': 'current',
            **RAW_MATRIX_FILE_METADATA,
            'genome_assembly': genome_assembly,
            'samples': [tissue['@id']],
        },
        status=201,
    )
    assert res.json['@graph'][0]['genome_assembly'] == genome_assembly


def test_raw_matrix_file_processing_metadata_persists(testapp, raw_matrix_file):
    res = testapp.get(raw_matrix_file['@id'])
    assert res.json['software'] == 'Cell Ranger'
    assert res.json['software_version'] == '7.1.0'
    assert res.json['genome_assembly'] == 'GRCh38'


def test_matrix_files_reverse_links(testapp, matrix_file_set, matrix_file_set_with_processed):
    raw_file = matrix_file_set['raw_matrix_files'][0]
    processed_file = matrix_file_set_with_processed['processed_matrix_files'][0]

    raw_res = testapp.get(raw_file).json
    assert matrix_file_set['@id'] in raw_res['matrix_file_sets']

    processed_res = testapp.get(processed_file).json
    assert matrix_file_set_with_processed['@id'] in processed_res['matrix_file_sets']


MD5SUM_VALID = '74b87337454200d4d33f80c4663dc5e5'


def _md5sum_post_body(file_type, lab, tissue, **extra):
    config = FILE_TYPE_CONFIGS[file_type]
    file_format = config['default_format']
    item = {
        'lab': lab['@id'],
        'file_format': file_format,
        's3_uri': f"s3://lattice-test-data/{config['s3_path']}/md5sum.{file_format}",
        'status': 'current',
        **extra,
    }
    if item.get('no_file_available') is True:
        item.pop('s3_uri')
    raw_tissue = tissue if file_type == 'raw_matrix_file' else None
    return _file_post_body(file_type, item, tissue=raw_tissue)


@pytest.mark.parametrize('file_type', ['raw_matrix_file', 'processed_matrix_file'])
def test_matrix_file_accepts_md5sum(testapp, other_lab, tissue, file_type):
    item = _md5sum_post_body(file_type, other_lab, tissue, md5sum=MD5SUM_VALID)
    res = testapp.post_json(FILE_TYPE_CONFIGS[file_type]['endpoint'], item, status=201)
    assert res.json['@graph'][0]['md5sum'] == MD5SUM_VALID


@pytest.mark.parametrize('file_type', ['raw_matrix_file', 'processed_matrix_file'])
@pytest.mark.parametrize(
    'invalid_md5sum',
    [
        MD5SUM_VALID.upper(),
        MD5SUM_VALID[:-1],
        MD5SUM_VALID + 'a',
        MD5SUM_VALID + '\n',
        'g' * 32,
        '',
    ],
)
def test_matrix_file_rejects_invalid_md5sum(testapp, other_lab, tissue, file_type, invalid_md5sum):
    item = _md5sum_post_body(file_type, other_lab, tissue, md5sum=invalid_md5sum)
    testapp.post_json(FILE_TYPE_CONFIGS[file_type]['endpoint'], item, status=422)


@pytest.mark.parametrize('file_type', ['raw_matrix_file', 'processed_matrix_file'])
def test_matrix_file_rejects_md5sum_when_no_file_available_true(testapp, other_lab, tissue, file_type):
    item = _md5sum_post_body(file_type, other_lab, tissue, no_file_available=True, md5sum=MD5SUM_VALID)
    testapp.post_json(FILE_TYPE_CONFIGS[file_type]['endpoint'], item, status=422)


@pytest.mark.parametrize('file_type', ['sequence_file', 'tabular_file'])
def test_non_matrix_file_rejects_md5sum(testapp, other_lab, tissue, file_type):
    item = _md5sum_post_body(file_type, other_lab, tissue, md5sum=MD5SUM_VALID)
    testapp.post_json(FILE_TYPE_CONFIGS[file_type]['endpoint'], item, status=422)


def test_matrix_file_md5sum_patch(testapp, raw_matrix_file, processed_matrix_file):
    for matrix_file in (raw_matrix_file, processed_matrix_file):
        res = testapp.patch_json(matrix_file['@id'], {'md5sum': MD5SUM_VALID}, status=200)
        assert res.json['@graph'][0]['md5sum'] == MD5SUM_VALID


CELLRANGER_S3_URI = (
    's3://lattice-test-data/test-project/AN00000001/GROUP01/processed/cellranger/Run_2026_01_01/'
    'outs/per_sample_outs/SAMPLE01/count/sample_filtered_feature_bc_matrix.h5'
)
ALL_FILE_TYPES = ['sequence_file', 'tabular_file', 'raw_matrix_file', 'processed_matrix_file']


def _raw_matrix_file_body(other_lab, tissue, **overrides):
    item = {
        'lab': other_lab['@id'],
        'file_format': 'h5',
        'status': 'current',
        **overrides,
    }
    return _file_post_body('raw_matrix_file', item, tissue=tissue)


def test_raw_matrix_file_geo_file_name_from_cellranger_path(testapp, other_lab, tissue):
    body = _raw_matrix_file_body(other_lab, tissue, s3_uri=CELLRANGER_S3_URI)
    posted = testapp.post_json('/raw_matrix_file', body, status=201).json['@graph'][0]
    res = testapp.get(posted['@id'])
    assert res.json['geo_file_name'] == 'GROUP01_SAMPLE01_sample_filtered_feature_bc_matrix.h5'


def test_raw_matrix_file_geo_file_name_absent_outside_cellranger_layout(testapp, raw_matrix_file):
    res = testapp.get(raw_matrix_file['@id'])
    assert 'geo_file_name' not in res.json


def test_raw_matrix_file_geo_file_name_absent_without_s3_uri(testapp, other_lab, tissue):
    body = _raw_matrix_file_body(other_lab, tissue, no_file_available=True)
    posted = testapp.post_json('/raw_matrix_file', body, status=201).json['@graph'][0]
    res = testapp.get(posted['@id'])
    assert 'geo_file_name' not in res.json


def test_raw_matrix_file_geo_file_name_not_submittable(testapp, other_lab, tissue):
    body = _raw_matrix_file_body(other_lab, tissue, s3_uri=CELLRANGER_S3_URI, geo_file_name='mine.h5')
    testapp.post_json('/raw_matrix_file', body, status=422)


def _post_file_with_s3_uri(testapp, other_lab, tissue, file_type):
    config = FILE_TYPE_CONFIGS[file_type]
    file_format = config['default_format']
    item = {
        'lab': other_lab['@id'],
        'file_format': file_format,
        'status': 'current',
        's3_uri': f's3://lattice-test-data/{config["s3_path"]}/immutable.{file_format}',
    }
    raw_tissue = tissue if file_type == 'raw_matrix_file' else None
    body = _file_post_body(file_type, item, tissue=raw_tissue)
    posted = testapp.post_json(config['endpoint'], body, status=201).json['@graph'][0]
    return body, posted


def _assert_s3_uri_locked(res):
    assert any(
        error.get('name') == ['s3_uri'] and 'request method' in error.get('description', '')
        for error in res.json['errors']
    ), res.json['errors']


@pytest.mark.parametrize('file_type', ALL_FILE_TYPES)
def test_file_s3_uri_patch_with_same_value_accepted(testapp, other_lab, tissue, file_type):
    body, posted = _post_file_with_s3_uri(testapp, other_lab, tissue, file_type)
    res = testapp.patch_json(posted['@id'], {'s3_uri': body['s3_uri']}, status=200)
    assert res.json['@graph'][0]['s3_uri'] == body['s3_uri']


@pytest.mark.parametrize('file_type', ALL_FILE_TYPES)
def test_file_s3_uri_patch_with_new_value_rejected(testapp, other_lab, tissue, file_type):
    # testapp runs as an admin: the lock holds for admins too, and submitters
    # cannot edit a current file at all
    body, posted = _post_file_with_s3_uri(testapp, other_lab, tissue, file_type)
    res = testapp.patch_json(posted['@id'], {'s3_uri': body['s3_uri'] + '.moved'}, status=422)
    _assert_s3_uri_locked(res)
    assert testapp.get(posted['@id']).json['s3_uri'] == body['s3_uri']


@pytest.mark.parametrize('file_type', ALL_FILE_TYPES)
def test_file_s3_uri_put_keeps_or_rejects(testapp, other_lab, tissue, file_type):
    body, posted = _post_file_with_s3_uri(testapp, other_lab, tissue, file_type)
    testapp.put_json(posted['@id'], body, status=200)
    res = testapp.put_json(posted['@id'], {**body, 's3_uri': body['s3_uri'] + '.moved'}, status=422)
    _assert_s3_uri_locked(res)


@pytest.mark.parametrize('file_type', ALL_FILE_TYPES)
def test_file_s3_uri_cannot_be_added_after_creation(testapp, other_lab, tissue, file_type):
    config = FILE_TYPE_CONFIGS[file_type]
    file_format = config['default_format']
    raw_tissue = tissue if file_type == 'raw_matrix_file' else None
    body = _file_post_body(
        file_type,
        {
            'lab': other_lab['@id'],
            'file_format': file_format,
            'status': 'current',
            'no_file_available': True,
        },
        tissue=raw_tissue,
    )
    posted = testapp.post_json(config['endpoint'], body, status=201).json['@graph'][0]
    patch = {
        'no_file_available': False,
        's3_uri': f's3://lattice-test-data/{config["s3_path"]}/added-later.{file_format}',
        'crc64nvme_base64': CRC64NVME_BASE64_VALID,
    }
    if file_type == 'sequence_file':
        patch['read_count'] = SEQUENCE_FILE_READ_COUNT
    res = testapp.patch_json(posted['@id'], patch, status=422)
    _assert_s3_uri_locked(res)


@pytest.mark.parametrize('file_type', ALL_FILE_TYPES)
def test_file_s3_uri_put_without_it_rejected_while_file_available(testapp, other_lab, tissue, file_type):
    body, posted = _post_file_with_s3_uri(testapp, other_lab, tissue, file_type)
    without = {key: value for key, value in body.items() if key != 's3_uri'}
    testapp.put_json(posted['@id'], without, status=422)
    assert testapp.get(posted['@id']).json['s3_uri'] == body['s3_uri']


@pytest.mark.parametrize('file_type', ALL_FILE_TYPES)
def test_file_s3_uri_dropped_only_by_declaring_no_file_available(testapp, other_lab, tissue, file_type):
    # requestMethod only checks values that are sent, so a PUT that declares the file
    # unavailable can still drop s3_uri; it cannot be set again afterwards
    body, posted = _post_file_with_s3_uri(testapp, other_lab, tissue, file_type)
    dropped = {
        key: value for key, value in body.items()
        if key not in ('s3_uri', 'crc64nvme_base64', 'read_count')
    }
    dropped['no_file_available'] = True
    testapp.put_json(posted['@id'], dropped, status=200)
    assert 's3_uri' not in testapp.get(posted['@id']).json
    res = testapp.put_json(posted['@id'], body, status=422)
    _assert_s3_uri_locked(res)
