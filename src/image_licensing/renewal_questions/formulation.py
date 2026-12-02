import re
import unicodedata

from ..contracts import Rejected
from .contracts import Token

_WORD = re.compile(r"[^\W_]+(?:[\u0300-\u036f]+|[-’'./][^\W_]+)*", re.UNICODE)


def fold(value):
    return unicodedata.normalize('NFKC', value).casefold()


def lex(text):
    return tuple(Token(fold(match.group()), match.start(), match.end())
                 for match in _WORD.finditer(text))


def license_tokens(text):
    return tuple(license_token.text for license_token in lex(text))


def license_span(tokens, original, selected, replacement):
    left, right = tokens[0].start, tokens[-1].end
    return {'span': [left, right], 'before': original[left:right],
            'after': ' '.join(replacement), 'rule': selected}


def dictionary(license_rules):
    entries = license_rules.get('license_renewal_need_aliases', {})
    if not isinstance(entries, dict) or len(entries) > 1000:
        raise Rejected('invalid-dictionary', 'aliases must be a bounded map')
    license_cleaned_aliases = {}
    for source, license_target in entries.items():
        if not isinstance(license_target, str) or len(source) > 120 or len(license_target) > 120:
            raise Rejected('invalid-dictionary', 'each alias and expansion must be short text')
        original, replacement = license_tokens(source), license_tokens(license_target)
        if not original or not replacement or (original in license_cleaned_aliases and license_cleaned_aliases[original] != replacement):
            raise Rejected('invalid-dictionary', 'normalized alias keys must be nonempty and unambiguous')
        if any(any(ch.isdigit() for ch in word) for word in original) and not set(original) <= set(replacement):
            raise Rejected('protected-model-code', 'numeric identifiers must be preserved by alias expansion')
        license_cleaned_aliases[original] = replacement
    return license_cleaned_aliases


def expand(text, license_dictionary):
    tokens = lex(text)
    license_terms = tuple(license_token.text for license_token in tokens)
    license_maximum_terms = max(map(len, license_dictionary), default=0)
    license_result, license_changes = [], []
    offset = 0
    while offset < len(tokens):
        for license_width in range(min(license_maximum_terms, len(tokens) - offset), 0, -1):
            phrase = license_terms[offset:offset + license_width]
            if phrase in license_dictionary:
                expansion = license_dictionary[phrase]
                license_result.extend(expansion)
                license_changes.append(license_span(tokens[offset:offset + license_width], text, 'published-alias', expansion))
                offset += license_width
                break
        else:
            license_result.append(license_terms[offset])
            offset += 1
    return tuple(license_result), license_changes


def work_markers(terms):
    return tuple(term for term in terms if term.startswith('asset-') or any(char.isdigit() for char in term))


def exact_limits(text, license_terms, markers):
    tokens = lex(text)
    query_model = {license_token.text for license_token in tokens if any(char.isdigit() for char in license_token.text)}
    if not query_model <= set(license_terms):
        raise Rejected('model-not-preserved', 'query rewriting lost a model identifier')
    groups = {fold(value) for value in markers}
    if groups and len(query_model & groups) > 1:
        raise Rejected('ambiguous-model', 'choose a single requested model')
    return query_model


def apply(license_draft, license_renewal_need, license_rules):
    direct = license_tokens(license_draft.text)
    indicators = license_rules.get('renewal_references', ['that agreement', 'the same asset'])
    for phrase in indicators:
        fragment = license_tokens(phrase)
        if not fragment:
            continue
        starts = (i for i in range(len(direct)) if direct[i:i + len(fragment)] == fragment)
        start = next(starts, None)
        if start is None:
            continue
        license_draft.followup = True
        if not license_renewal_need.prior_focus:
            license_draft.write_renewal_reply = 'expired-or-missing-context'
            return
        past = license_tokens(license_renewal_need.prior_focus)
        tail = direct[:start] + direct[start + len(fragment):]
        ignore = {'and', 'what', 'about', 'for', 'the', 'does', 'is'}
        license_draft.license_terms = past + tuple(word for word in tail if word not in ignore)
        license_draft.license_changes = [{'rule': 'licensed-asset-context', 'after': ' '.join(license_draft.license_terms)}]
        return
    expanded, changes = expand(license_draft.text, dictionary(license_rules))
    if expanded != direct and work_markers(direct):
        # A stated work number outranks short names: keep the wording verbatim
        # so an alias revision cannot detach citations valid for the numbered work.
        license_draft.license_terms = direct
        license_draft.license_changes = [{'rule': 'work-number-priority', 'after': ' '.join(direct)}]
    else:
        license_draft.license_terms, license_draft.license_changes = expanded, changes
    if license_renewal_need.options.get('require_asset') is True and not any(word.startswith('asset-') for word in license_draft.license_terms):
        license_draft.write_renewal_reply = 'asset-reference-required'
