"""Bounded source copies for two explicitly named products' added features.

No inferred product-feature mapping, no product names or answer keys. This is
not a general comparison parser: ambiguous columns remain verbatim evidence.
"""
import re


NAME = re.compile(r"[A-Za-z][A-Za-z0-9_-]*")


def _mentions(text, name):
    return re.search(r"(?<![a-z0-9_-])" + re.escape(name) + r"(?![a-z0-9_-])", text, re.I) is not None


def _named_in_source(text, name):
    if _mentions(text, name):
        return True
    # A family name can be abbreviated in the SAME source heading, e.g.
    # Family-X1 · X2. Require a family member and the requested suffix together
    # on one line; never treat a bare suffix in another paragraph as identity.
    if '-' not in name:
        return False
    family, suffix = name.rsplit('-', 1)
    member = re.compile(r"(?<![a-z0-9_-])" + re.escape(family) + r"-[a-z0-9]+(?![a-z0-9_-])", re.I)
    return any(member.search(line) and _mentions(line, suffix) for line in text.splitlines())


def product_comparison_answer(question, results):
    compact = re.sub(r"\s", "", question)
    if not any(word in compact for word in ('기능', '탐지')) or not any(
        word in compact for word in ('비해', '보다', '비교', '차이', '다르', '추가')
    ):
        return None
    names = list(dict.fromkeys(name.lower() for name in NAME.findall(question)))
    if len(names) != 2:
        return None
    candidates = [r for r in results if all(_named_in_source(r.text, name) for name in names)
                  and '추가' in r.text and any(term in r.text for term in ('기능', '탐지'))]
    if not candidates or len({r.source for r in candidates}) != 1:
        return None
    used = []
    seen = set()
    for result in candidates:
        identity = (result.source, result.heading, result.text)
        if identity not in seen:
            used.append(result)
            seen.add(identity)
    if sum(len(r.text) for r in used) > 5000:
        return None
    # Quote the complete retrieved sections, not keyword-only windows: omitted
    # headings, negation or predecessor names can reverse feature ownership.
    answer = '검색된 Wiki 원문에서 확인한 항목:\n'
    for result in used:
        answer += f'- 추가 기능 비교 관련 원문:\n{result.text.strip()}\n[출처: {result.source}#{result.heading}]\n'
    missing = ['원문의 모델별 연결을 넘는 추가 기능·지원 여부 및 질문 전체 의미 검증 (기록에 없는 차이는 추정하지 않음)']
    answer = answer.rstrip() + '\n\n확인하지 못한 항목:\n- ' + missing[0]
    answer += '\n확인한 항목만 답했으며 질문 전체가 해결된 것은 아닙니다.'
    return answer, used, {
        'passed': None, 'method': 'deterministic_requirement_copy',
        'display_label': '추가 기능 비교 원문 추출 · 비교 방향 임의 해석 안 함',
        'missing_items': missing, 'issues': missing,
        'scope': '같은 검색 문서의 제품명·절 제목·부정문을 포함해 원문 보존. 제품별 의미 연결·모든 기능·성능 우열·원문 사실성은 자동 검증하지 않습니다.',
    }
