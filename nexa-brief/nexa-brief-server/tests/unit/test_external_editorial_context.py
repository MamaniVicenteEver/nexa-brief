from pathlib import Path

import pytest

from src.core.explainer.editions.external_editorial import editorial_context, validate_external_output
from src.core.explainer.editions.resolver import build_edition

SOURCE = (Path(__file__).resolve().parents[2] /
          'src/templates/nodetech/lo-que-le-contas-a-la-ia-no-es-privado-tus-chats')


@pytest.mark.parametrize('locale', ['en-US', 'pt-BR'])
def test_context_contains_original_and_market_contract(locale):
    edition = build_edition(SOURCE, locale)
    context, extracted = editorial_context(SOURCE, edition)
    assert context['locale'] == locale
    assert context['source_hash'] == extracted.table.content_hash
    assert context['strings']['entries']
    assert context['story']['scenes']
    assert context['story']['segments']
    assert context['identity']['market']['market'] == locale
    assert context['output_schema']
    assert context['instructions']['design']
    assert context['instructions']['skill']
    assert context['flow']
    assert 'sources' in context['attribution'] and 'credits' in context['attribution']
    assert context['story']['packaging_required'] is True
    assert isinstance(context['story']['chapter_segment_ids'], list)
    assert 'v2_submit_language_edition' in context['instructions']['external_delivery']


def test_changed_source_or_incomplete_output_is_rejected():
    edition = build_edition(SOURCE, 'en-US')
    context, _ = editorial_context(SOURCE, edition)
    output, errors = validate_external_output(SOURCE, edition, 'outdated', context['source_hash'], {})
    assert output is None and 'source_revision' in errors
    output, errors = validate_external_output(SOURCE, edition, context['source_revision'], context['source_hash'], {})
    assert output is None and 'output' in errors
