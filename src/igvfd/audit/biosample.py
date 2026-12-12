from snovault import (
    AuditFailure,
    audit_checker,
)

from .formatter import (
    audit_link,
    get_audit_message,
    join_obj_paths,
    path_to_text,
    space_in_words,
)

ALLOWED_DEVELOPMENTAL_STAGE_ONTOLOGY_SOURCES = {
    'HsapDv',
    'MmusDv',
    'FBdv',
    'WBls',
    'ZFS',
}


def audit_biosample_missing_developmental_stages(value, system):
    '''
    [
        {
            "audit_description": "Organoids and primary cell cultures are expected to specify a developmental stage.",
            "audit_category": "missing developmental stage",
            "audit_level": "ERROR"
        },
        {
            "audit_description": "Tissues are expected to specify a developmental stage. A general developmental stage can usually be found for primary tissue.",
            "audit_category": "missing developmental stage",
            "audit_level": "WARNING"
        }
    ]
    '''
    if value.get('developmental_stages'):
        return
    biosample_type = value['@type'][0]
    # CELLxGENE sets development_stage_ontology_term_id to "na" for cell lines.
    if biosample_type == 'CellLine':
        return
    # Positions in the docstring list above: 0 is the ERROR message, 1 the WARNING one.
    message_index = {'Tissue': 1}.get(biosample_type, 0)
    audit_message = get_audit_message(audit_biosample_missing_developmental_stages, index=message_index)
    object_type = space_in_words(biosample_type).capitalize()
    biosample_id = value['@id']
    detail = (
        f'{object_type} {audit_link(path_to_text(biosample_id), biosample_id)} '
        f'is missing `developmental_stages`.'
    )
    yield AuditFailure(
        audit_message.get('audit_category', ''),
        f'{detail} {audit_message.get("audit_description", "")}',
        level=audit_message.get('audit_level', ''),
    )


def audit_biosample_missing_sample_name(value, system):
    '''
    [
        {
            "audit_description": "Biosamples are expected to specify a sample name. For 10x Genomics assays processed with a Cell Ranger config.csv, the sample name must match the sample_id in that config.csv.",
            "audit_category": "missing sample name",
            "audit_level": "ERROR"
        }
    ]
    '''
    if value.get('sample_name'):
        return
    audit_message = get_audit_message(audit_biosample_missing_sample_name)
    object_type = space_in_words(value['@type'][0]).capitalize()
    biosample_id = value['@id']
    detail = (
        f'{object_type} {audit_link(path_to_text(biosample_id), biosample_id)} '
        f'is missing `sample_name`.'
    )
    yield AuditFailure(
        audit_message.get('audit_category', ''),
        f'{detail} {audit_message.get("audit_description", "")}',
        level=audit_message.get('audit_level', ''),
    )


UBERON_LIFE_CYCLE_STAGE = 'UBERON:0000105'


def _is_uberon_life_cycle_stage(term_id, ontology):
    # UBERON mixes anatomy and stages, so only terms under "life cycle stage" count.
    if term_id == UBERON_LIFE_CYCLE_STAGE:
        return True
    if not term_id or term_id not in ontology:
        return False
    return UBERON_LIFE_CYCLE_STAGE in ontology[term_id].get('ancestors', {})


def _is_valid_developmental_stage(stage, system):
    ontology_source = stage.get('ontology_source', '')
    if ontology_source in ALLOWED_DEVELOPMENTAL_STAGE_ONTOLOGY_SOURCES:
        return True
    if ontology_source == 'UBERON':
        ontology = system['request'].registry['ontology']
        return _is_uberon_life_cycle_stage(stage.get('term_id'), ontology)
    return False


def _developmental_stages_with_invalid_ontology(developmental_stages, system):
    return [
        stage for stage in developmental_stages
        if isinstance(stage, dict)
        and not _is_valid_developmental_stage(stage, system)
    ]


def audit_biosample_invalid_developmental_stages_ontology(value, system):
    '''
    [
        {
            "audit_description": "Biosamples are expected to reference a developmental-stage controlled term (HsapDv, MmusDv, FBdv, WBls, ZFS, or a UBERON life cycle stage).",
            "audit_category": "invalid developmental stage",
            "audit_level": "ERROR"
        }
    ]
    '''
    developmental_stages = value.get('developmental_stages', [])
    if not isinstance(developmental_stages, list):
        return
    invalid = _developmental_stages_with_invalid_ontology(developmental_stages, system)
    if not invalid:
        return
    audit_message = get_audit_message(audit_biosample_invalid_developmental_stages_ontology)
    object_type = space_in_words(value['@type'][0]).capitalize()
    biosample_id = value['@id']
    term_links = join_obj_paths([stage['@id'] for stage in invalid])
    detail = (
        f'{object_type} {audit_link(path_to_text(biosample_id), biosample_id)} '
        f'has `developmental_stages` with invalid ontology: {term_links}.'
    )
    yield AuditFailure(
        audit_message.get('audit_category', ''),
        f'{detail} {audit_message.get("audit_description", "")}',
        level=audit_message.get('audit_level', ''),
    )


function_dispatcher_biosample_object = {
    'audit_biosample_missing_developmental_stages': audit_biosample_missing_developmental_stages,
    'audit_biosample_missing_sample_name': audit_biosample_missing_sample_name,
}


@audit_checker('Biosample', frame='object')
def audit_biosample_object_dispatcher(value, system):
    for function_name in function_dispatcher_biosample_object:
        for failure in function_dispatcher_biosample_object[function_name](value, system):
            yield failure


function_dispatcher_biosample_embedded = {
    'audit_biosample_invalid_developmental_stages_ontology': (
        audit_biosample_invalid_developmental_stages_ontology
    ),
}


@audit_checker('Biosample', frame='embedded')
def audit_biosample_embedded_dispatcher(value, system):
    for function_name in function_dispatcher_biosample_embedded:
        for failure in function_dispatcher_biosample_embedded[function_name](value, system):
            yield failure
