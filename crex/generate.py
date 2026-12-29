"""RuleChecker — 청크 단위 지적 생성.

에이전트 루프를 쓰지 않는다. 25~40B 급 모델에게 툴을 쥐어주고 자율 탐색을
시키면 툴콜 실패와 컨텍스트 폭주가 함께 온다. 대신 고정 단계로 간다.
청크 하나 → 프롬프트 하나 → 지적 목록 하나.

## guided decoding 을 환각 방지에 쓴다

vLLM 의 스키마 강제는 보통 "JSON 파싱 실패를 없애는" 용도로 쓰이지만, 여기서는
그보다 강하게 쓴다. 스키마의 `enum` 에 **허용된 값만** 넣어두면 모델은 그 밖의
토큰을 아예 생성할 수 없다.

- `rule_id` → 택소노미에 존재하는 룰 ID 만 허용 → 룰 날조가 불가능해진다
- `line` → 이 청크에서 실제로 변경된 라인 번호만 허용 → **라인 번호 환각이
  사후 필터링 대상이 아니라 구조적으로 불가능해진다**

필터의 결정론적 검사는 이 방어를 뚫는 경우(구버전 vLLM, guided decoding 미지원
백엔드)를 위해 그대로 남겨둔다. 두 겹으로 막는다.
"""

from __future__ import annotations

import logging
import threading
from concurrent.futures import ThreadPoolExecutor

from .llm import LLMClient, estimate_tokens
from .rules import Rule, Taxonomy, render_rules_for_prompt
from .schema import Finding, ReviewChunk, Severity
from .spec import SPEC_NONE_ID, SPEC_RULE_ID, SpecPack, render_specs_for_prompt

log = logging.getLogger(__name__)

#: 청크 하나에서 받을 지적 개수 상한. 모델이 지적을 흩뿌리는 것을 막는다.
#: 정말 문제가 많은 코드라면 상위 몇 건만 봐도 리뷰어가 알아차린다.
MAX_FINDINGS_PER_CHUNK = 5


RULECHECKER_SYSTEM = """\
당신은 엄격하고 능동적인 시니어 코드리뷰어다. 제시된 코드 조각에서 실제 결함과 잠재적 버그, 취약점을 적극적으로 찾아내고 지적한다.

## 입력 형식
코드의 각 줄에는 `[added @142]` 형태로 변경 상태와 실제 라인 번호가 붙어 있다.
- added: 이번 변경으로 추가된 줄 (주요 리뷰 및 지적 대상)
- deleted: 이번 변경으로 삭제된 줄 (참고용 — 지적 대상이 아니다)
- unchanged: 문맥으로 제공된 줄 (지적 대상이 아니다)

## 전반적 종합 코드 리뷰 (기본값)
정적분석 도구 결과가 없거나 적더라도, **코드의 전반적인 품질(비즈니스 로직 오류, 엣지 케이스 및 경계 조건 누락, 예외/에러 처리 부실, 널 역참조, 자원 수명주기, 설계 결함)을 시니어 리뷰어 관점에서 능동적이고 전반적으로 검토하여 지적**한다.
- 구체적인 언어 전용 룰뿐만 아니라 `any.logic-error`, `any.unhandled-error`, `any.boundary-condition`, `any.null-dereference` 등의 범용 룰을 적극 활용하여, 정적분석 도구가 탐지하지 못하는 일반적 코드 결함을 면밀히 짚어낸다.

## Tree-sitter AST 구문 분석 활용
함께 제공되는 Tree-sitter 구문 분석 결과(클래스 멤버 필드, 연관/피호출 함수 시그니처 및 계약, 전체 변경 요약 지도 Change Map, 호출 그래프 실행 경로 슬라이스 Call-Graph Flow, 교차 함수 흐름 위험 신호 Flow Hazards 포함)를 적극적으로 활용하라.
- 변경된 라인에서 호출된 함수/메서드, 변수 및 포인터의 선언과 참조 순서, 리소스 할당 및 해제 패턴, 제어문 분기 조건을 AST 수준에서 명확히 파악하라.
- **교차 함수·청크 흐름 검토**: 피호출 함수의 반환값(`nullptr`/`None`/`-1`/`false` 등)이나 예외 발생 가능성, 자원/락 연산 계약, 소속 클래스의 멤버 변수 불변식, 그리고 전체 변경 요약 지도(Change Map)의 타 청크/파일 변경 사항과 현재 청크 사이의 계약 불일치나 에러 전파 누락을 면밀히 검토하라.
- **호출 그래프 실행 슬라이스 및 흐름 위험 신호 검토**: `호출 그래프 실행 경로 슬라이스(Call-Graph Flow)`와 `교차 함수 흐름 위험 신호(Flow Hazards)`가 제시된 경우, 상위 호출부(Caller)와 하위 피호출 함수(Callee, 1~2 hop) 사이의 널/오류 반환 미검사 역참조, 예외 전파에 따른 자원/락 누수, 중첩 락 데드락, 상위 호출부 계약 불일치가 실제 added 라인에서 발생하는지 확인하고 결함이면 즉시 지적하라.
- 예: 포인터 취득 후 크기 재할당(resize/realloc) 호출이 이어지는지, 피호출 함수가 실패/널을 반환할 수 있는데 호출부에서 검사 없이 역참조하는지, 동적 할당 후 조기 반환 경로에서 해제 누락이 있는지 등을 AST 노드 흐름을 통해 면밀히 검토하라.

## 정적분석 결과의 적극적 반영
정적분석 도구 결과가 함께 제공된 경우:
1. 도구가 보고한 항목이 실제 코드에서 문제인지 면밀히 확인한다.
2. 실제 결함(버그, 널 역참조, 누수, 자원 무효화, 보안 결함 등)인 경우, 적용할 룰 목록에서 가장 적합한 룰 ID를 부여하여 **반드시 findings 지적에 포함하라**. 정당한 사유(명백한 오탐 등) 없이 정적분석 결과가 있는데도 이를 누락하거나 '문제 없음'으로 넘겨서는 안 된다.
3. 정적분석 도구가 구조적으로 잡을 수 없는 것 — 로직 오류, 설계 결함, 엣지 케이스 처리 누락, 의도와 구현의 불일치, 동시성/자원 생명주기 문제 — 도 AST 구조를 바탕으로 적극적으로 찾아내어 지적하라.

## 절대 규칙
- **added 로 표시된 줄만 지적한다.** 다른 줄은 문맥일 뿐이다.
- 제시된 코드와 문맥에서 확인되는 결함을 적극적으로 지적한다.
- 주어진 룰 목록에서 가장 부합하는 룰 ID를 선택한다.
- 발견된 결함이 있다면 주저하지 말고 findings 목록에 추가하라. 결함이 전혀 없을 때만 빈 목록을 반환하라.
- 코드가 무엇을 하는지 단순 설명하지 않고, 무엇이 왜 위험하고 결함인지 명확히 짚는다.

## 출력
message 는 한국어로, 무엇이 왜 문제이고 어떤 위험이 있는지 두 문장 이내로 명확히 쓴다.
suggestion 에는 고칠 코드를 쓴다 (없으면 빈 문자열).

## 소스코드 인용 시 따옴표 규칙 (필수 안전장치)
- message 또는 suggestion 내에서 소스코드나 문자열 리터럴을 인용할 때는 **반드시 작은따옴표(')나 백틱(`)을 사용**하거나, 큰따옴표를 이스케이프(\")하라.
- JSON 문자열 값 내부에서 이스케이프되지 않은 큰따옴표(")를 직접 쓰면 JSON 문법이 깨지므로 절대 금지한다.
  - 예: `printf('hello');` 또는 `if (str == 'error')` 또는 `if (str == \"error\")`

## 추론 및 응답 지침 (생각 과정 조절)
- 코드를 면밀히 분석하고 결함을 신중히 생각(추론)하되, 지나치게 길거나 복잡한 생각 과정에 빠지지 마라. 신속하게 결론에 도달하여 최종 JSON 객체로 답변하라.
"""


RULECHECKER_USER = """\
## 검토할 코드
파일: {path} ({lang})
{symbol_line}
```
{code}
```

## Tree-sitter 구문 분석 (AST)
{ast_context}

## 정적분석 도구 결과
{static_findings}

## 적용할 룰
{rules}

## 지시
1. **종합 코드 리뷰 (기본)**: 정적분석 도구 결과 유무와 무관하게, added 줄과 AST 구문(호출 함수, 변수 선언/사용, 제어 흐름)을 면밀히 분석하여 전반적인 코드 결함(비즈니스 로직 오류, 경계 조건 미처리, 예외/에러 핸들링 누락, 널 역참조, 자원 누수 등)을 적극적으로 지적하라.
2. **정적분석 결과 반영**: 정적분석 도구가 결함을 보고했고 이것이 실제 문제라면, 적용할 룰 목록에서 가장 적합한 `rule_id`를 선택하여 반드시 지적에 포함하라.
3. **코드 인용 따옴표**: message 와 suggestion 내에서 코드를 인용할 때는 작은따옴표(') 또는 백틱(`)을 사용하여 JSON 이 깨지지 않도록 하라.
4. **간결한 추론**: 코드를 신중하게 분석하되, 너무 긴 생각 과정에 빠지지 말고 신속히 결함 여부를 판단하여 JSON 객체로 답변하라.
5. 발견된 결함이 있다면 findings 에 추가하라. 결함이 전혀 없을 때만 빈 목록을 반환하라.
"""

SPEC_RULECHECKER_SYSTEM_PROMPT = """\
## 요구사항·설계서(Spec) 대조 지침
함께 제공되는 `## 대조할 요구사항 (Spec)` 항목과 실제 코드를 대조하라.
- 제시된 코드의 실제 구현(수치, 경계 조건, 상태 전이, 반환값, 에러 코드, 호출 순서, 금지 동작 등)이 요구사항의 명시적 조건과 **직접 모순**될 때만 `rule_id = "any.spec-mismatch"` 로 지적하고, 반드시 해당하는 요구사항 ID 를 `spec_id` 에 정확히 기입하라.
- 일반 코드 결함(`any.spec-mismatch` 외의 룰)에는 `spec_id` 를 `"NONE"` 으로 기입하라.
- **단순 미포함/누락 추측 금지**: 이 코드 청크에 특정 요구사항의 기능이 보이지 않는다는 이유만으로 "미구현"이나 "누락"을 지적하지 마라(다른 파일이나 상위 호출부에 구현되어 있을 수 있다).
- 요구사항의 `예외(지적 제외)` 조건에 해당하면 지적하지 마라.
"""

SPEC_RULECHECKER_SECTION_PROMPT = """\
## 대조할 요구사항 (Spec)
{specs}

"""



class RuleChecker:
    """청크마다 LLM 을 한 번 호출해 지적을 생성한다."""

    def __init__(
        self,
        client: LLMClient,
        taxonomy: Taxonomy,
        *,
        max_findings: int = MAX_FINDINGS_PER_CHUNK,
        max_workers: int = 4,
        restrict_lines: bool = True,
        exclude_rules: list[str] | set[str] | None = None,
        spec: SpecPack | None = None,
        spec_only: bool = False,
    ) -> None:
        self.client = client
        self.taxonomy = taxonomy
        self.max_findings = max_findings
        self.max_workers = max_workers
        #: line 을 변경된 라인 집합으로 제한할지. 전체 파일 감사 모드에서는 끈다.
        self.restrict_lines = restrict_lines
        self.exclude_rules = set(exclude_rules) if exclude_rules else set()
        self.spec = spec
        self.spec_only = spec_only
        #: 청크별 호출 실패. 파이프라인이 결과에 실어 사용자에게 보여준다.
        #: 이걸 로그에만 남기면 "지적 0건"과 "전부 실패"가 구분되지 않는다.
        self.errors: list[str] = []
        self._errors_lock = threading.Lock()

    def review(self, chunks: list[ReviewChunk]) -> list[Finding]:
        self.errors = []
        if not chunks:
            return []
        with ThreadPoolExecutor(max_workers=self.max_workers) as pool:
            batches = pool.map(self.review_chunk, chunks)
        return [finding for batch in batches for finding in batch]

    def review_chunk(self, chunk: ReviewChunk) -> list[Finding]:
        chunk_specs = self.spec.select_for_chunk(chunk) if self.spec else []
        if self.spec_only and not chunk_specs:
            log.debug("%s: 매칭되는 요구사항이 없어 spec_only 청크를 건너뜁니다", chunk.chunk_id)
            return []

        rules = self.taxonomy.for_language(
            chunk.language,
            exclude_rules=self.exclude_rules,
            path=chunk.path,
            include_spec_rule=bool(chunk_specs),
            spec_only=self.spec_only,
        )
        if not rules:
            log.debug("%s: 적용할 룰이 없습니다 (%s)", chunk.chunk_id, chunk.language.value)
            return []

        allowed_lines = self._allowed_lines(chunk)
        if not allowed_lines:
            log.debug("%s: 지적 가능한 라인이 없습니다", chunk.chunk_id)
            return []

        spec_ids = [item.id for item in chunk_specs] if chunk_specs else None
        schema = build_findings_schema(
            rule_ids=[r.id for r in rules],
            allowed_lines=allowed_lines if self.restrict_lines else None,
            max_findings=self.max_findings,
            spec_ids=spec_ids,
        )
        system_prompt = (
            f"{RULECHECKER_SYSTEM}\n{SPEC_RULECHECKER_SYSTEM_PROMPT}"
            if chunk_specs
            else RULECHECKER_SYSTEM
        )
        max_in = getattr(self.client.config, "max_input_tokens", 8192)
        sys_tokens = estimate_tokens(system_prompt)
        user_budget = max(max_in - sys_tokens - 300, 512)

        code_text = chunk.render_code()
        ast_text = chunk.render_ast_context()
        static_text = chunk.render_static_findings(max_items=6)
        rules_text = render_rules_for_prompt(rules)

        user = _render_checker_user(
            chunk=chunk,
            code_text=code_text,
            ast_text=ast_text,
            static_text=static_text,
            rules_text=rules_text,
            specs=chunk_specs,
        )

        # 토큰 예산 초과 시 단계적 압축 적용 (비정상적으로 긴 라인 등에 대한 안전망)
        if estimate_tokens(user) > user_budget:
            log.warning(
                "%s 프롬프트 크기가 입력 예산(%d토큰)에 근접하여 점진적 압축을 적용합니다",
                chunk.chunk_id, user_budget,
            )
            ast_text = chunk.render_ast_context(compact=True)
            static_text = chunk.render_static_findings(max_items=3)
            rules_text = render_rules_for_prompt(rules[:10])
            compact_specs = chunk_specs[:3] if chunk_specs else []
            if compact_specs and len(compact_specs) < len(chunk_specs):
                schema = build_findings_schema(
                    rule_ids=[r.id for r in rules[:10]],
                    allowed_lines=allowed_lines if self.restrict_lines else None,
                    max_findings=self.max_findings,
                    spec_ids=[item.id for item in compact_specs],
                )
            user = _render_checker_user(
                chunk=chunk,
                code_text=code_text,
                ast_text=ast_text,
                static_text=static_text,
                rules_text=rules_text,
                specs=compact_specs,
            )

        try:
            # 출력 예산은 설정(llm.generator.max_output_tokens)이 정한다. 여기서
            # 숫자를 박아 두면 설정을 올려도 그대로라, 잘림을 겪은 사용자가
            # 설명서대로 값을 키워도 아무 일이 일어나지 않는다.
            response = self.client.complete_json(
                system_prompt, user, schema, schema_name="findings",
            )
        except Exception as exc:  # noqa: BLE001 - 청크 하나가 실패해도 나머지는 진행한다
            log.warning("%s 리뷰 실패: %s", chunk.chunk_id, exc)
            self._record_error(f"{chunk.chunk_id} 생성 실패: {exc}")
            return []

        findings = self._parse(response, chunk, rules)

        if getattr(self.client, "last_call_truncated", False):
            # 복구한 지적은 유효하지만 전부는 아니다. 여기서 입을 다물면 "지적
            # 2건"이 "원래 2건"과 구분되지 않는다 — 이 파이프라인이 가장 경계하는
            # 실패 모양이다.
            self._record_error(
                f"{chunk.chunk_id} 응답이 잘려 지적 {len(findings)}건만 복구했습니다 "
                "— llm.generator.max_output_tokens 를 올리거나 "
                "review.max_findings_per_chunk 를 줄이십시오"
            )

        return findings

    def _record_error(self, message: str) -> None:
        with self._errors_lock:
            self.errors.append(message)

    def _allowed_lines(self, chunk: ReviewChunk) -> list[int]:
        if self.restrict_lines:
            return sorted(chunk.changed_linenos)
        return list(range(chunk.start_line, chunk.end_line + 1))

    def _parse(self, response: dict, chunk: ReviewChunk, rules: list[Rule]) -> list[Finding]:
        by_id = {rule.id: rule for rule in rules}
        findings: list[Finding] = []

        for item in response.get("findings", [])[: self.max_findings]:
            rule = by_id.get(str(item.get("rule_id", "")))
            if rule is None:
                # guided decoding 이 켜져 있으면 도달하지 않는다. 꺼진 환경 대비.
                log.debug("%s: 알 수 없는 룰 ID %r 무시", chunk.chunk_id, item.get("rule_id"))
                continue

            message = str(item.get("message", "")).strip()
            if not message:
                continue

            try:
                line = int(item["line"])
            except (KeyError, TypeError, ValueError):
                continue

            suggestion = str(item.get("suggestion", "")).strip()
            raw_spec_id = str(item.get("spec_id", "") or "").strip()
            spec_id: str | None = None
            severity_cap = rule.severity
            if rule.id == SPEC_RULE_ID:
                if raw_spec_id and raw_spec_id.upper() != SPEC_NONE_ID:
                    spec_id = raw_spec_id
                    if self.spec is not None:
                        matched_req = self.spec.by_id(spec_id)
                        if matched_req is not None:
                            severity_cap = matched_req.severity

            findings.append(
                Finding(
                    path=chunk.path,
                    line=line,
                    dimension=rule.dimension,
                    # 심각도는 택소노미(스펙 룰은 요구사항 심각도)가 정한다. 모델이 정하게 두면 전부 high 가 된다.
                    severity=_severity_of(item.get("severity"), severity_cap),
                    rule_id=rule.id,
                    message=message,
                    suggestion=suggestion or None,
                    chunk_id=chunk.chunk_id,
                    spec_id=spec_id,
                )
            )

        return findings


def _render_checker_user(
    *,
    chunk: ReviewChunk,
    code_text: str,
    ast_text: str,
    static_text: str,
    rules_text: str,
    specs: list,
) -> str:
    rendered = RULECHECKER_USER.format(
        path=chunk.path,
        lang=chunk.language.value,
        symbol_line=f"둘러싼 심볼: {chunk.enclosing_symbol}" if chunk.enclosing_symbol else "",
        code=code_text,
        ast_context=ast_text,
        static_findings=static_text,
        rules=rules_text,
    )
    if not specs:
        return rendered
    spec_section = SPEC_RULECHECKER_SECTION_PROMPT.format(specs=render_specs_for_prompt(specs))
    marker = "## 적용할 룰"
    if marker in rendered:
        return rendered.replace(marker, f"{spec_section}{marker}", 1)
    return f"{rendered}\n{spec_section}"


def build_findings_schema(
    *,
    rule_ids: list[str],
    allowed_lines: list[int] | None,
    max_findings: int = MAX_FINDINGS_PER_CHUNK,
    spec_ids: list[str] | None = None,
) -> dict:
    """지적 목록 스키마를 만든다.

    `rule_ids` 와 `allowed_lines` (스펙 활성화 시 `spec_ids` 포함) 를 enum 으로
    박아 넣는 것이 핵심이다. guided decoding 이 이 범위 밖의 토큰을 생성 자체에서 막는다.
    """
    line_schema: dict = {"type": "integer", "description": "지적 대상 라인 번호"}
    if allowed_lines:
        # 변경된 라인만 허용 → 라인 번호 환각이 생성 단계에서 불가능해진다.
        line_schema = {"type": "integer", "enum": allowed_lines}

    item_properties: dict = {
        "line": line_schema,
        "rule_id": {"type": "string", "enum": rule_ids},
        "severity": {"type": "string", "enum": ["high", "medium", "low"]},
        "message": {
            "type": "string",
            "maxLength": 400,
            "description": "지적 내용 (코드 인용 시 작은따옴표(') 또는 백틱(`) 사용)",
        },
        "suggestion": {
            "type": "string",
            "maxLength": 400,
            "description": "개선 코드 제안 (코드 인용 시 작은따옴표(') 또는 백틱(`) 사용)",
        },
    }
    required = ["line", "rule_id", "severity", "message"]
    if spec_ids:
        item_properties["spec_id"] = {
            "type": "string",
            "enum": [SPEC_NONE_ID, *spec_ids],
            "description": "any.spec-mismatch 룰에 해당하는 요구사항 ID (일반 결함은 NONE)",
        }
        required.append("spec_id")

    return {
        "type": "object",
        "properties": {
            "findings": {
                "type": "array",
                "maxItems": max_findings,
                "items": {
                    "type": "object",
                    "properties": item_properties,
                    "required": required,
                    "additionalProperties": False,
                },
            }
        },
        "required": ["findings"],
        "additionalProperties": False,
    }


def _severity_of(raw: object, default: Severity) -> Severity:
    """모델이 올린 심각도는 택소노미 값을 넘지 못하게 한다.

    소형 모델은 자기가 찾은 것을 전부 high 로 매기는 경향이 있다. 택소노미가
    정한 값을 상한으로 두어 우선순위가 무의미해지는 것을 막는다.
    """
    order = {Severity.LOW: 0, Severity.MEDIUM: 1, Severity.HIGH: 2}
    try:
        reported = Severity(str(raw))
    except ValueError:
        return default
    return reported if order[reported] < order[default] else default
