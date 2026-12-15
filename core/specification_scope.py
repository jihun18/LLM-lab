"""Limited battery-spec qualification preservation, not general entailment.

Quote retrieved evidence; never turn a design target into a supply guarantee.
No product names, durations, or answer keys are encoded here.
"""
import re


def qualified_battery_evidence(question, results):
    compact = re.sub(r"\s", "", question)
    if "배터리" not in compact or not any(
        word in compact for word in ("시간", "사용", "운용", "지속", "작동", "가동")
    ) or not any(word in compact for word in ("보장", "확정", "사양", "목표", "최종")):
        return []
    names = re.findall(r"[A-Za-z][A-Za-z0-9_.:-]*", question)
    candidates = []
    for result in results:
        text = result.text
        joined = re.sub(r"\s", "", text)
        if "배터리" not in joined or not re.search(r"\d+(?:\.\d+)?\s*(?:시간|분|초)", text):
            continue
        if not any(term in joined for term in ("목표", "개발설계", "개발기준", "프로토타입", "설계자료기준")):
            continue
        # Do not transfer another named product's qualification to the query.
        if any(not re.search(r"(?<![a-z0-9_.:-])" + re.escape(name) + r"(?![a-z0-9_.:-])",
                             text, re.I) for name in names):
            continue
        candidates.append(result)
    return candidates


def battery_specification_answer(question, results):
    candidates = qualified_battery_evidence(question, results)
    if not candidates or len({r.source for r in candidates}) != 1:
        return None
    # Bounded verbatim copying only. Multiple products/columns remain visible
    # as source text, never reinterpreted as a synthesized product-value pair.
    if sum(len(r.text) for r in candidates) > 5000:
        return None
    used = []
    for result in candidates:
        if (result.source, result.heading, result.text) not in {
            (r.source, r.heading, r.text) for r in used
        }:
            used.append(result)
    missing = ["원문 기록을 넘는 확정 판매 사양·보장 여부 (검색된 구간 밖 계약·최종 공급 조건은 별도 확인 필요)"]
    answer = "검색된 Wiki 원문에서 확인한 항목:\n"
    for result in used:
        answer += f"- 배터리 목표·사양 관련 원문:\n{result.text.strip()}\n[출처: {result.source}#{result.heading}]\n"
    answer = answer.rstrip() + "\n\n확인하지 못한 항목:\n- " + missing[0]
    answer += "\n확인한 항목만 답했으며 질문 전체가 해결된 것은 아닙니다."
    return answer, used, {
        "passed": None, "method": "deterministic_requirement_copy",
        "display_label": "배터리 목표·사양 조건 원문 추출 · 보장 여부 별도 확인",
        "missing_items": missing, "issues": missing,
        "scope": "검색된 원문 복사만 확인. 제품별 사양 연결·문서 자체의 사실성·실제 공급 보장은 자동 검증하지 않습니다.",
    }


def battery_specification_issues(question, answer, results):
    evidence = qualified_battery_evidence(question, results)
    if not evidence:
        return []
    # Mixed target/guarantee statements must be copied/reviewed, not rejected
    # merely because a target also appears in the same retrieved source.
    if any(_strong_assertions(r.text) for r in evidence):
        return []
    body = re.sub(r"\[출처:[^\]]*\]", "", answer)
    return (["목표·개발 기준인 배터리 사양을 확정·보장으로 단정한 표현이 있습니다."]
            if _strong_assertions(body) else [])


def _strong_assertions(body):
    assertions = []
    for clause in re.split(r"[.!?\n;]+", body):
        # Negated guarantees stay reviewable. Unknown paraphrases are not a
        # proof of correctness; this recognizes only explicit strong wording.
        for match in re.finditer(r"보장(?:되|됩|된|하|합|해)|확정(?:된|되|됩)|확실(?:하|합)", clause):
            tail = clause[match.start():]
            if re.search(r"^.{0,20}(?:아니|아닙|아님|않|없|불가|못|확인.{0,8}필요)", tail):
                continue
            assertions.append(match.group())
    return assertions
