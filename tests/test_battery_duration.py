import json

import pytest

from core.grounding import requested_unit, verify_grounded_answer
from core.knowledge_base import SearchResult
from core.rag_service import grounded_response


@pytest.mark.parametrize('question', [
    '배터리 사용 시간은 확정된 판매 사양이야?',
    '이 장비의 평균 배터리 사용시간은?',
    '배터리 운용 시간과 무게는?',
    '배터리 지속시간을 알려줘.',
    '배터리가 몇 시간 작동해?',
    '배터리 충전에 소요되는 시간은?',
])
def test_battery_duration_does_not_demand_seconds_table(question):
    assert requested_unit(question) is None


@pytest.mark.parametrize('question', [
    '배터리 잔량 조회 처리시간은?',
    '배터리 사용시간과 모델 응답시간은?',
    '배터리 사용 시간을 몇 초 단위로 기록했어?',
    '배터리로 동작할 때 추론시간은 몇 초야?',
    '평균 응답시간은?',
])
def test_explicit_latency_and_seconds_remain_guarded(question):
    assert requested_unit(question) == 'seconds'


SOURCE = SearchResult('Uploads/product.md', 'PDF 2페이지',
    '제품의 배터리 운용 목표는 5시간이다. 개발 설계 기준이며 최종 공급 사양 확인이 필요하다.', 1)


def test_correct_battery_value_still_checked_against_source():
    check = verify_grounded_answer('배터리 사용 시간은?', '배터리 운용 목표는 5시간입니다.', [SOURCE])
    assert check['passed'] is True
    assert check['method'] == 'structured_claim_verification'


def test_wrong_battery_value_is_not_exempted_from_numeric_check():
    check = verify_grounded_answer('배터리 사용 시간은?', '배터리는 9시간 작동합니다.', [SOURCE])
    assert check['passed'] is False
    assert '9시간' in check['unsupported_claims']


class Model:
    def chat_with_sources(self, *args):
        return {'model': 'test', 'answer': json.dumps({
            'answer': '배터리 운용 목표는 5시간입니다. 개발 설계 기준이며 최종 공급 사양은 확인이 필요합니다.',
            'source_id': 1,
        }, ensure_ascii=False), 'elapsed_seconds': 0, 'eval_count': 1, 'tokens_per_second': 1}


def test_correct_generated_answer_is_not_blocked_by_seconds_validation():
    response = grounded_response('배터리 사용 시간은 확정된 판매 사양이야?',
        'test', None, [SOURCE], Model())
    assert '5시간' in response['answer']
    assert response['verification']['passed'] is True
    assert response['verification']['method'] != 'metric_unit_validation'
