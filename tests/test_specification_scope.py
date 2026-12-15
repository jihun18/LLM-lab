import json

import pytest

from core.grounding import verify_grounded_answer
from core.knowledge_base import KnowledgeBase, SearchResult
from core.rag_service import grounded_response, rag_response, rag_stream_events
from core.specification_scope import battery_specification_answer, battery_specification_issues


SOURCE = SearchResult('Uploads/device.md', '배터리 안내',
    '장치 Z의 배터리 운용 목표는 7시간이다.\n개발 설계 기준이며 최종 공급 사양은 확인이 필요하다.', 1)
QUESTION = '장치 Z의 배터리는 몇 시간 사용할 수 있고, 그 시간이 보장되는 거야?'


@pytest.mark.parametrize('answer', [
    '장치 Z의 배터리는 7시간 사용할 수 있으며, 그 시간이 보장되는 거야.',
    '배터리 사용 시간은 7시간으로 확정된 사양입니다.',
    '운용 목표는 7시간이고 실제로도 보장됩니다.',
    '보장된 사양은 아니지만 7시간 작동은 보장됩니다.',
])
def test_same_number_does_not_validate_a_guarantee(answer):
    verification = verify_grounded_answer(QUESTION, answer, [SOURCE])
    assert verification['passed'] is False
    assert verification['checks'][0]['type'] == 'qualified_battery_specification'


@pytest.mark.parametrize('answer', [
    '7시간은 운용 목표이며 확정된 사양이 아닙니다.',
    '개발 목표는 7시간입니다. 보장되는 것은 아닙니다.',
    '7시간이 보장된다고 단정할 수 없습니다.',
    '보장되지는 않으며 최종 공급 사양 확인이 필요합니다.',
])
def test_negated_guarantee_is_not_a_contradiction(answer):
    assert battery_specification_issues(QUESTION, answer, [SOURCE]) == []


def test_copy_preserves_value_and_all_conditions():
    answer, used, check = battery_specification_answer(QUESTION, [SOURCE])
    assert SOURCE.text in answer and '7시간' in answer
    assert '개발 설계 기준' in answer and '최종 공급 사양' in answer
    assert used == [SOURCE] and check['passed'] is None
    assert check['missing_items'] and check['method'] == 'deterministic_requirement_copy'


@pytest.mark.parametrize('question', [
    '장치 Z의 배터리는 몇 시간 사용할 수 있고 보장되는 거야?',
    '장치 Z의 배터리 사용 시간은 확정된 판매 사양이야?',
    '장치 Z의 배터리 운용 목표와 최종 사양은?',
])
def test_question_paraphrases_preserve_conditions(question):
    assert battery_specification_answer(question, [SOURCE])


@pytest.mark.parametrize('question', [
    '장치 Q의 배터리 사용 시간은 보장돼?',
    '장치 Z의 카메라 탐지 기능이 보장돼?',
    '장치 Z의 판매 가격은?',
    '장치 Z 배터리 처리 속도는?',
])
def test_unrelated_requests_do_not_use_copy(question):
    assert battery_specification_answer(question, [SOURCE]) is None


def test_explicit_guarantee_is_not_automatically_rejected():
    guaranteed = SearchResult('Uploads/device.md', '보증 조건',
        '장치 Z의 배터리 사용 시간 7시간을 보장합니다.', 1)
    assert battery_specification_answer(QUESTION, [guaranteed]) is None
    assert battery_specification_issues(QUESTION, '7시간을 보장합니다.', [guaranteed]) == []


def test_mixed_target_and_guarantee_remains_verbatim():
    mixed = SearchResult('Uploads/device.md', '보증 조건',
        '장치 Z의 배터리 운용 목표는 7시간이며 보장된 시간은 6시간입니다.', 1)
    answer, _, _ = battery_specification_answer(QUESTION, [mixed])
    assert mixed.text in answer
    assert battery_specification_issues(QUESTION, '6시간이 보장됩니다.', [mixed]) == []


def test_large_or_multiple_documents_do_not_get_arbitrary_copy():
    large = SearchResult(SOURCE.source, SOURCE.heading, SOURCE.text * 200, 1)
    assert battery_specification_answer(QUESTION, [large]) is None
    other = SearchResult('Uploads/other.md', SOURCE.heading, SOURCE.text, 1)
    assert battery_specification_answer(QUESTION, [SOURCE, other]) is None


class WrongModel:
    def chat_with_sources(self, *args):
        return {'model':'test', 'answer':json.dumps({
            'answer':'장치 Z의 배터리는 7시간 사용할 수 있으며 그 시간이 보장됩니다.', 'source_id':1,
        },ensure_ascii=False), 'eval_count':10, 'elapsed_seconds':0, 'tokens_per_second':1}


class Knowledge:
    def search(self, *args, **kwargs):
        return [SOURCE]


class NeverGenerate:
    def chat_with_sources(self, *args):
        raise AssertionError('Source qualification must be preserved before generation')


def test_rag_uses_original_evidence_without_generation():
    result = rag_response(QUESTION, 'test', None, 3, Knowledge(), NeverGenerate())
    assert result['eval_count'] == 0 and result['answer_status'] == 'partial'
    assert SOURCE.text in result['answer']
    assert result['verification']['passed'] is None


def test_wrong_generated_body_is_replaced_not_leaked():
    result = grounded_response(QUESTION, 'test', None, [SOURCE], WrongModel())
    assert '그 시간이 보장됩니다' not in result['answer']
    assert SOURCE.text in result['answer'] and result['answer_status'] == 'partial'
    rejected = result['verification']['rejected_answer_verification']
    assert rejected['passed'] is False


def test_stream_never_exposes_generated_guarantee():
    events = list(rag_stream_events(QUESTION, 'test', None, 3, Knowledge(), WrongModel()))
    serialized = json.dumps(events, ensure_ascii=False)
    assert '그 시간이 보장됩니다' not in serialized
    assert '개발 설계 기준' in serialized


def test_selected_document_does_not_copy_other_document(tmp_path):
    uploads = tmp_path / 'Uploads'
    uploads.mkdir()
    (uploads / 'selected.md').write_text('# 선택 문서\n장치 Z의 배터리 사양 기록이 없다.', encoding='utf-8')
    (uploads / 'other.md').write_text('# 다른 문서\n' + SOURCE.text, encoding='utf-8')
    kb = KnowledgeBase(tmp_path)
    kb.reindex()
    response = rag_response(QUESTION, 'test', None, 3, kb, WrongModel(), source='Uploads/selected.md')
    assert response.get('execution_path') != 'qualified_specification_source_copy'
    assert all(s['source'] != 'Uploads/other.md' for s in response['sources'])


@pytest.mark.parametrize('framework', ['fastapi', 'flask'])
@pytest.mark.parametrize('stream', [False, True])
def test_real_routes_preserve_original_target_and_source(framework, stream, tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    import app as fastapi_module
    import flask_app as flask_module
    module = fastapi_module if framework == 'fastapi' else flask_module
    uploads = tmp_path / 'Uploads'
    uploads.mkdir()
    text = '제품 A의 배터리 운용 목표는 5시간이다.\n개발 설계 기준이며 최종 공급 사양은 확인이 필요하다.'
    (uploads / 'battery.md').write_text('# 배터리테스트\n\n' + text, encoding='utf-8')
    kb = KnowledgeBase(tmp_path)
    kb.reindex()
    monkeypatch.setattr(module, 'knowledge', kb)
    monkeypatch.setattr(module, 'client', NeverGenerate())
    client = TestClient(module.app) if framework == 'fastapi' else module.app.test_client()
    question = '제품 A의 배터리는 몇 시간 사용할 수 있고, 그 시간이 보장되는 거야?'
    response = client.post('/rag/chat' + ('/stream' if stream else ''), json={
        'prompt': question, 'source': 'Uploads/battery.md',
    })
    assert response.status_code == 200
    if stream:
        body = response.text if framework == 'fastapi' else response.get_data(as_text=True)
        events = [json.loads(line) for line in body.splitlines()]
        answer = ''.join(e.get('content', '') for e in events)
        result = events[-1]
    else:
        result = response.json() if framework == 'fastapi' else response.get_json()
        answer = result['answer']
    assert text in answer and '그 시간이 보장됩니다' not in answer
    assert answer.startswith('검색된 Wiki 원문에서 확인한 항목:\n')
    assert '\n\n확인하지 못한 항목:\n' in answer
    assert result['eval_count'] == 0 and result['verification']['passed'] is None
    assert result['document_scope']['source'] == 'Uploads/battery.md'
