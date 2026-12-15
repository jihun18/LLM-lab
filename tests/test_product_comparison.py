import json

import pytest

from core.knowledge_base import KnowledgeBase, SearchResult
from core.product_comparison import product_comparison_answer
from core.rag_service import grounded_response, rag_response, rag_stream_events


TEXT = ('제품 A는 카메라 탐지를 지원한다.\n'
        '제품 B는 제품 A의 기능에 스마트 태그 탐지를 추가했다.\n'
        '제품 A의 스마트 태그 지원 여부는 이 기록만으로 확정하지 않는다.')
SOURCE = SearchResult('Uploads/features.md', '제품 기능', TEXT, 1)
QUESTION = '제품 B에는 A에 비해 어떤 탐지 기능이 추가돼?'


class NeverGenerate:
    def chat_with_sources(self, *args):
        raise AssertionError('Product feature comparison must not be rephrased by a model')


class Knowledge:
    def search(self, *args, **kwargs):
        return [SOURCE]


@pytest.mark.parametrize('question', [
    QUESTION,
    '제품 A와 B의 추가 기능 차이는?',
    '제품 B와 A의 추가 기능을 비교해줘.',
    '제품 B가 A보다 어떤 기능이 추가됐어?',
    'A와 B의 탐지 기능은 어떻게 다르니?',
    'A에 비해 B의 어떤 기능이 추가됐어?',
])
def test_order_and_paraphrases_cannot_reverse_original_ownership(question):
    answer, used, check = product_comparison_answer(question, [SOURCE])
    assert TEXT in answer
    assert '제품 A는 제품 B의 기능에' not in answer
    assert used == [SOURCE]
    assert check['passed'] is None and check['missing_items']


def test_direction_comes_from_source_not_product_name_or_question_order():
    reversed_text = '제품 A는 제품 B의 기능에 온도 탐지를 추가했다.'
    result = SearchResult(SOURCE.source, SOURCE.heading, reversed_text, 1)
    answer, _, _ = product_comparison_answer(QUESTION, [result])
    assert reversed_text in answer and '스마트 태그' not in answer


def test_negative_addition_and_conditions_are_not_dropped():
    text = '제품 B는 제품 A에 없는 기능을 추가하지 않는다.\n태그 탐지는 선택 옵션이며 별도 모듈이 필요하다.'
    result = SearchResult(SOURCE.source, SOURCE.heading, text, 1)
    answer, _, _ = product_comparison_answer(QUESTION, [result])
    assert text in answer


def test_family_abbreviations_require_shared_heading_line():
    text = '이동형 Family-X1 · X2 · X3\n\nX1 공통 기능\n\nX2\nX1 기능에 태그 탐지 추가'
    result = SearchResult(SOURCE.source, 'PDF 3페이지', text, 1)
    answer, _, _ = product_comparison_answer('Family-X2에는 X1에 비해 어떤 탐지 기능이 추가돼?', [result])
    assert text in answer
    unrelated = SearchResult(SOURCE.source, '기타', 'Family-X1 기능\n\n별도 모델 X2의 탐지 기능 추가', 1)
    assert product_comparison_answer('Family-X2와 X1 추가 기능 차이는?', [unrelated]) is None


@pytest.mark.parametrize('question', [
    '제품 C에는 A에 비해 어떤 기능이 추가돼?',
    '제품 A와 B와 C의 기능 차이는?',
    '제품 A의 가격과 기능은?',
    '두 제품의 기능 차이는?',
    '제품 A와 B의 응답 속도는?',
])
def test_unknown_entities_and_other_intents_are_not_silently_answered(question):
    assert product_comparison_answer(question, [SOURCE]) is None


def test_names_do_not_match_substrings_of_other_models():
    result = SearchResult(SOURCE.source, SOURCE.heading, '제품 A1은 제품 B1의 기능에 탐지를 추가했다.', 1)
    assert product_comparison_answer(QUESTION, [result]) is None


def test_competing_records_same_document_are_all_preserved():
    conflicting = SearchResult(SOURCE.source, '다른 기록', '제품 A는 제품 B의 기능에 태그 탐지를 추가했다.', 1)
    answer, used, check = product_comparison_answer(QUESTION, [SOURCE, conflicting])
    assert TEXT in answer and conflicting.text in answer
    assert len(used) == 2 and check['passed'] is None


def test_multiple_documents_and_oversized_copy_abstain():
    other = SearchResult('Uploads/other.md', SOURCE.heading, TEXT, 1)
    assert product_comparison_answer(QUESTION, [SOURCE, other]) is None
    huge = SearchResult(SOURCE.source, SOURCE.heading, TEXT * 100, 1)
    assert product_comparison_answer(QUESTION, [huge]) is None


def test_duplicate_evidence_is_not_repeated():
    answer, used, _ = product_comparison_answer(QUESTION, [SOURCE, SOURCE])
    assert used == [SOURCE] and answer.count(TEXT) == 1


@pytest.mark.parametrize('mode', ['bm25', 'semantic', 'hybrid'])
def test_main_rag_preserves_source_without_model_call(mode):
    result = rag_response(QUESTION, 'test', None, 3, Knowledge(), NeverGenerate(), search_mode=mode)
    assert TEXT in result['answer'] and result['eval_count'] == 0
    assert result['execution_path'] == 'product_comparison_source_copy'
    assert result['answer_status'] == 'partial' and result['verification']['passed'] is None


def test_grounded_and_stream_paths_preserve_original():
    response = grounded_response(QUESTION, 'test', None, [SOURCE], NeverGenerate())
    assert TEXT in response['answer'] and response['eval_count'] == 0
    events = list(rag_stream_events(QUESTION, 'test', None, 3, Knowledge(), NeverGenerate()))
    answer = ''.join(event.get('content', '') for event in events)
    assert TEXT in answer and events[-1]['eval_count'] == 0


def test_requested_year_anchor_still_guards_copy():
    result = rag_response('2035년 ' + QUESTION, 'test', None, 3, Knowledge(), NeverGenerate())
    assert result['verification']['passed'] is False
    assert result.get('execution_path') != 'product_comparison_source_copy'


@pytest.mark.parametrize('framework', ['fastapi', 'flask'])
@pytest.mark.parametrize('stream', [False, True])
def test_http_and_selected_scope_cannot_copy_outside_document(framework, stream, tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    import app as fastapi_module
    import flask_app as flask_module
    module = fastapi_module if framework == 'fastapi' else flask_module
    uploads = tmp_path / 'Uploads'
    uploads.mkdir()
    (uploads / 'features.md').write_text('# 기능\n\n' + TEXT, encoding='utf-8')
    (uploads / 'other.md').write_text('# 외부\n\n제품 A는 제품 B의 기능에 외부전용탐지를 추가했다.', encoding='utf-8')
    kb = KnowledgeBase(tmp_path)
    kb.reindex()
    monkeypatch.setattr(module, 'knowledge', kb)
    monkeypatch.setattr(module, 'client', NeverGenerate())
    client = TestClient(module.app) if framework == 'fastapi' else module.app.test_client()
    response = client.post('/rag/chat' + ('/stream' if stream else ''), json={
        'prompt': QUESTION, 'source': 'Uploads/features.md',
    })
    assert response.status_code == 200
    if stream:
        body = response.text if framework == 'fastapi' else response.get_data(as_text=True)
        events = [json.loads(line) for line in body.splitlines()]
        answer = ''.join(event.get('content', '') for event in events)
        result = events[-1]
    else:
        result = response.json() if framework == 'fastapi' else response.get_json()
        answer = result['answer']
    assert TEXT in answer and '외부전용탐지' not in answer
    assert result['eval_count'] == 0 and result['verification']['passed'] is None
    assert result['document_scope']['source'] == 'Uploads/features.md'
