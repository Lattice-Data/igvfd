import re

from pyramid.threadlocal import get_current_request
from pyramid.traversal import find_resource
from snovault import (
    COLLECTIONS,
    collection,
    load_schema,
    calculated_property,
)
from snovault.schema_utils import VALIDATOR_REGISTRY
from .base import (
    Item,
)
from ..cas import cas_check_digit_is_valid


ANTIBODY_TERM_PREFIX = 'anti-'


def split_antibody_prefix(term_id):
    """Split a term_id into its antibody prefix and the term the ontology holds.

    UniProt terms can be "anti-{term_id}" for antibodies; the ontology only has the bare term.
    Returns ('anti-', bare_term_id) for those and ('', term_id) for everything else.
    """
    if term_id.startswith(ANTIBODY_TERM_PREFIX):
        return ANTIBODY_TERM_PREFIX, term_id[len(ANTIBODY_TERM_PREFIX):]
    return '', term_id


@collection(
    name='controlled_terms',
    unique_key='controlled_term:term_id',
    properties={
        'title': 'Controlled Terms',
        'description': 'Listing of controlled vocabulary terms: ontology terms and chemicals',
    }
)
class ControlledTerm(Item):
    item_type = 'controlled_term'
    name_key = 'term_id'
    schema = load_schema('igvfd:schemas/controlled_term.json')

    @staticmethod
    def _get_ontology_string(registry, term_id, string_key):
        if term_id not in registry['ontology']:
            return ''
        return registry['ontology'][term_id].get(string_key, '')

    @staticmethod
    def _get_ontology_slims(registry, term_id, slim_key):
        if term_id not in registry['ontology']:
            return []
        key = registry['ontology'][term_id].get(slim_key, [])
        return sorted(set(
            slim for slim in key
        )) or None

    @calculated_property(
        schema={
            'title': 'Term Name',
            'type': 'string',
            'description': (
                'Human readable name for the term: the ontology label, '
                'or the submitted name of a chemical that has no term_id.'
            ),
            'notSubmittable': True,
        }
    )
    def term_name(self, registry, term_id=None, name=None):
        if not term_id:
            return name or ''
        term_prefix, term_to_lookup = split_antibody_prefix(term_id)
        name = self._get_ontology_string(registry, term_to_lookup, 'label')
        if not name:
            return ''
        return term_prefix + name

    @calculated_property(
        condition='term_id',
        schema={
            'title': 'Definition',
            'type': 'string',
            'description': 'Definition for the term that was recorded in an ontology.',
            'notSubmittable': True,
        }
    )
    def definition(self, registry, term_id):
        term_prefix, term_to_lookup = split_antibody_prefix(term_id)
        description = self._get_ontology_string(registry, term_to_lookup, 'description')
        return term_prefix + description if description else ''

    @calculated_property(
        condition='term_id',
        schema={
            'title': 'Synonyms',
            'type': 'array',
            'description': 'Alternative names or synonyms for this term.',
            'uniqueItems': True,
            'items': {
                'type': 'string',
            },
            'notSubmittable': True,
        }
    )
    def synonyms(self, registry, term_id):
        return self._get_ontology_slims(registry, term_id, 'synonyms')

    @calculated_property(
        schema={
            'title': 'Summary',
            'type': 'string',
            'description': 'The ontology term identifier, or the name of a chemical that has no term_id.',
            'notSubmittable': True,
        }
    )
    def summary(self, term_id=None, name=None):
        return term_id or name or str(self.uuid)


def isAllowedTerm(value, schema):
    """Reject a ControlledTerm link whose term_id is not a key of the property's allowedTerms."""
    # Resolve the link the way linkTo does, which reports links that do not resolve to a
    # ControlledTerm, so those return no error here.
    if not isinstance(value, str):
        return None
    request = get_current_request()
    collections = request.registry[COLLECTIONS]
    try:
        term = find_resource(collections.get('ControlledTerm', request.root), value.replace(':', '%3A'))
    except KeyError:
        return None
    if not isinstance(term, ControlledTerm):
        return None
    allowed_terms = schema['allowedTerms']
    if term.upgrade_properties().get('term_id') in allowed_terms:
        return None
    allowed = ', '.join(f'{name} ({term_id})' for term_id, name in allowed_terms.items())
    return f'{value!r} is not one of the allowed terms: {allowed}.'


VALIDATOR_REGISTRY['isAllowedTerm'] = isAllowedTerm


CAS_PREFIX = 'CAS:'
CAS_NUMBER_FORMAT = re.compile(r'[0-9]+-[0-9]{2}-[0-9]')


def isValidCasCheckDigit(value, schema):
    """Reject a CAS: chemical identifier whose last digit is not its check digit."""
    # The pattern runs as well and reports malformed identifiers, so those return no error here.
    if not isinstance(value, str) or not value.startswith(CAS_PREFIX):
        return None
    number = value[len(CAS_PREFIX):]
    # ASCII digits only: str.isdigit() also accepts characters such as '²' that int() rejects.
    if not CAS_NUMBER_FORMAT.fullmatch(number):
        return None
    if cas_check_digit_is_valid(number):
        return None
    return f'{value!r} does not have a valid CAS check digit.'


VALIDATOR_REGISTRY['isValidCasCheckDigit'] = isValidCasCheckDigit
