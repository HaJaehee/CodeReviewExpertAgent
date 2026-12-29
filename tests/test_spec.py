"""요구사항·설계서(Spec Pack) 기반 리뷰 검증 테스트.

외부 LLM·네트워크·패키지 없이 stdlib 과 FakeVLLM 으로 스펙 파싱, 경로 경계,
청크별 선별, Guided Decoding `spec_id` enum, 결정론적/교차 검증, MCP 서비스,
CLI 옵션, TracedPipeline 동등성을 전 구간 검증한다.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from crex.cli import _build_parser  # noqa: E402
from crex.config import Config, EndpointConfig, GroundingConfig  # noqa: E402
from crex.filter import ReviewFilter  # noqa: E402
from crex.generate import build_findings_schema  # noqa: E402
from crex.llm import LLMClient  # noqa: E402
from crex.pipeline import Pipeline  # noqa: E402
from crex.report import to_html, to_markdown, to_sarif  # noqa: E402
from crex.rules import load_taxonomy  # noqa: E402
from crex.schema import (  # noqa: E402
    DiffLine,
    Dimension,
    Finding,
    Language,
    LineStatus,
    RejectReason,
    ReviewChunk,
    Severity,
)
from crex.service import ReviewRequestError, ReviewService  # noqa: E402
from crex.spec import (  # noqa: E402
    MAX_SPECS_PER_CHUNK,
    SPEC_NONE_ID,
    SPEC_RULE_ID,
    SpecError,
    load_spec_file,
    parse_requirements,
)
from crex.viz.engine import TracedPipeline  # noqa: E402
from crex.viz.trace import Tracer  # noqa: E402
from tests.fake_vllm import FakeVLLM  # noqa: E402


def _check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return proc.stdout


def _make_git_repo(root: Path) -> str:
    """실제 git diff 를 생성하는 임시 저장소를 만든다."""
    _git(root, "init")
    _git(root, "config", "user.email", "test@example.com")
    _git(root, "config", "user.name", "Tester")

    src = root / "src" / "payment"
    src.mkdir(parents=True)
    target = src / "client.py"
    target.write_text(
        "def charge(amount: int) -> str:\n"
        "    return 'OK'\n",
        encoding="utf-8",
    )
    _git(root, "add", ".")
    _git(root, "commit", "-m", "init")

    target.write_text(
        "def charge(amount: int) -> str:\n"
        "    max_retries = 5\n"
        "    for _ in range(max_retries):\n"
        "        pass\n"
        "    return 'TIMEOUT'\n",
        encoding="utf-8",
    )
    return _git(root, "diff")


def test_parse_spec_json_and_markdown() -> None:
    pack = parse_requirements(
        {
            "source": "docs/design.md",
            "requirements": [
                {
                    "id": "REQ-01",
                    "title": "재시도 상한",
                    "condition": "결제 재시도는 최대 3회로 제한해야 한다.",
                    "counter": "헬스체크 경로는 제외한다.",
                    "source_ref": "§3.2",
                    "target_paths": ["src/payment/*.py"],
                    "severity": "high",
                },
                "REQ-02: 타임아웃 시 ERR_TIMEOUT 반환",
            ],
        }
    )
    _check(len(pack) == 2, f"기대 2건, 실제 {len(pack)}건")
    _check(pack.source == "docs/design.md", f"source 불일치: {pack.source}")
    _check(pack.by_id("REQ-01").severity is Severity.HIGH, "severity 파싱 오류")
    _check(pack.by_id("REQ-02").condition == "타임아웃 시 ERR_TIMEOUT 반환", "인라인 파싱 오류")

    md_pack = parse_requirements("# 3. 결제 정책\n- REQ-10: 금액은 0보다 커야 한다\n- 최대 3회 재시도\n")
    _check(len(md_pack) == 2, f"마크다운 파싱 건수 오류: {len(md_pack)}")
    _check(md_pack.items[0].id == "REQ-10", f"ID 오류: {md_pack.items[0].id}")
    _check(md_pack.items[0].source_ref == "3. 결제 정책", f"섹션 추출 실패: {md_pack.items[0].source_ref}")
    _check(md_pack.items[1].id == "REQ-02", f"자동 ID 부여 오류: {md_pack.items[1].id}")

    for bad in (
        [{"id": "NONE", "condition": "예약어 테스트"}],
        [{"id": "REQ-01", "condition": "a"}, {"id": "REQ-01", "condition": "b"}],
        [{"id": "REQ-01", "condition": ""}],
    ):
        raised = False
        try:
            parse_requirements(bad)
        except SpecError:
            raised = True
        _check(raised, f"잘못된 입력이 통과됨: {bad}")


def test_load_spec_file_confines_to_repo() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        repo = base / "repo"
        repo.mkdir()
        outside = base / "outside.json"
        outside.write_text(json.dumps([{"id": "REQ-01", "condition": "테스트"}]), encoding="utf-8")

        inside = repo / ".mado" / "spec.json"
        inside.parent.mkdir(parents=True)
        inside.write_text(json.dumps([{"id": "REQ-01", "condition": "내부 스펙"}]), encoding="utf-8")

        pack = load_spec_file(".mado/spec.json", repo_root=repo, confine_to_repo=True)
        _check(len(pack) == 1 and pack.by_id("REQ-01") is not None, "내부 파일 로드 실패")

        blocked = False
        try:
            load_spec_file("../outside.json", repo_root=repo, confine_to_repo=True)
        except SpecError:
            blocked = True
        _check(blocked, "워크스페이스 바깥 스펙 파일이 차단되지 않았습니다")


def test_select_for_chunk_prioritizes_target_paths_and_caps_at_max() -> None:
    reqs = [
        {
            "id": "REQ-OTHER",
            "condition": "완전히 다른 모듈 전용",
            "target_paths": ["src/auth/**"],
        },
        {
            "id": "REQ-EXPLICIT",
            "condition": "결제 모듈 명시 매칭",
            "target_paths": ["src/payment/*.py"],
        },
    ]
    for i in range(1, 10):
        reqs.append(
            {
                "id": f"REQ-G{i:02d}",
                "condition": f"일반 정책 {i} {'retry charge timeout' if i == 7 else 'unrelated'}",
            }
        )
    pack = parse_requirements(reqs)
    chunk = ReviewChunk(
        chunk_id="src/payment/client.py#0",
        path="src/payment/client.py",
        language=Language.PYTHON,
        start_line=1,
        end_line=5,
        lines=[DiffLine(LineStatus.ADDED, 2, "def charge(): retry timeout")],
        changed_linenos={2},
        enclosing_symbol="charge",
    )

    selected = pack.select_for_chunk(chunk)
    ids = [item.id for item in selected]
    _check(len(selected) == MAX_SPECS_PER_CHUNK, f"상한 미준수: {len(selected)}")
    _check("REQ-OTHER" not in ids, "타 경로 전용 스펙이 섞였습니다")
    _check(ids[0] == "REQ-EXPLICIT", f"명시 target_paths 항목이 최우선이어야 합니다: {ids}")
    _check("REQ-G07" in ids, f"키워드 매칭 항목이 선택되어야 합니다: {ids}")


def test_taxonomy_spec_rule_opt_in_only() -> None:
    tax = load_taxonomy()
    _check(tax.by_id(SPEC_RULE_ID) is not None, "any.spec-mismatch 룰이 택소노미에 없습니다")

    for lang in (Language.CPP, Language.CSHARP, Language.PYTHON):
        normal_ids = [r.id for r in tax.for_language(lang)]
        _check(SPEC_RULE_ID not in normal_ids, f"{lang.value} 일반 리뷰에 스펙 룰이 섞였습니다")

        with_spec_ids = [r.id for r in tax.for_language(lang, include_spec_rule=True)]
        _check(with_spec_ids[0] == SPEC_RULE_ID, f"{lang.value} 스펙 활성화 시 최우선 슬롯 누락")

        only_spec_ids = [r.id for r in tax.for_language(lang, include_spec_rule=True, spec_only=True)]
        _check(only_spec_ids == [SPEC_RULE_ID], f"{lang.value} spec_only 결과 오류: {only_spec_ids}")

    ocr = tax.to_ocr_rule_json()
    _check(SPEC_RULE_ID not in json.dumps(ocr), "OCR rule.json 에 스펙 전용 룰이 섞였습니다")


def test_schema_without_spec_is_unchanged_and_with_spec_enforces_enum() -> None:
    plain = build_findings_schema(rule_ids=["any.logic-error"], allowed_lines=[2, 3])
    plain_props = plain["properties"]["findings"]["items"]["properties"]
    _check("spec_id" not in plain_props, "스펙 미사용 스키마에 spec_id 가 생겼습니다")

    with_spec = build_findings_schema(
        rule_ids=[SPEC_RULE_ID, "any.logic-error"],
        allowed_lines=[2, 3],
        spec_ids=["REQ-01", "REQ-02"],
    )
    spec_items = with_spec["properties"]["findings"]["items"]
    _check(
        spec_items["properties"]["spec_id"]["enum"] == [SPEC_NONE_ID, "REQ-01", "REQ-02"],
        f"spec_id enum 오류: {spec_items['properties'].get('spec_id')}",
    )
    _check("spec_id" in spec_items["required"], "spec_id 가 required 에 포함되어야 합니다")


def test_filter_rejects_invalid_spec_ref_deterministically() -> None:
    chunk = ReviewChunk(
        chunk_id="src/payment/client.py#0",
        path="src/payment/client.py",
        language=Language.PYTHON,
        start_line=1,
        end_line=5,
        lines=[DiffLine(LineStatus.ADDED, 2, "max_retries = 5")],
        changed_linenos={2},
    )
    pack = parse_requirements([{"id": "REQ-01", "condition": "재시도는 최대 3회"}])

    called = False

    def fail_if_called(_schema):
        nonlocal called
        called = True
        return {"verdict": "yes", "code_present": True, "reason": "호출되면 안 됨"}

    with FakeVLLM(on_verdict=fail_if_called) as server:
        client = LLMClient(EndpointConfig(base_url=server.base_url, model="fake"))
        rf = ReviewFilter(client, {chunk.chunk_id: chunk}, spec=pack)

        bad_findings = [
            Finding(
                path=chunk.path, line=2, dimension=Dimension.DEFECT, severity=Severity.HIGH,
                rule_id=SPEC_RULE_ID, message="없는 스펙 참조", chunk_id=chunk.chunk_id,
                spec_id="REQ-999",
            ),
            Finding(
                path=chunk.path, line=2, dimension=Dimension.DEFECT, severity=Severity.HIGH,
                rule_id=SPEC_RULE_ID, message="스펙 ID 누락", chunk_id=chunk.chunk_id,
                spec_id=None,
            ),
        ]
        kept, rejected = rf.filter(bad_findings)
        _check(not called, "잘못된 spec_id 가 LLM 검증기를 호출했습니다")
        _check(len(kept) == 0 and len(rejected) == 2, f"기각 결과 오류: kept={len(kept)}, rej={len(rejected)}")
        _check(
            all(v.reject_reason is RejectReason.INVALID_SPEC_REF and v.short_circuited for v in rejected),
            f"RejectReason 오류: {[v.reject_reason for v in rejected]}",
        )


def test_filter_injects_spec_text_and_classifies_omission_rejection() -> None:
    chunk = ReviewChunk(
        chunk_id="src/payment/client.py#0",
        path="src/payment/client.py",
        language=Language.PYTHON,
        start_line=1,
        end_line=5,
        lines=[DiffLine(LineStatus.ADDED, 2, "max_retries = 5")],
        changed_linenos={2},
    )
    pack = parse_requirements(
        [
            {
                "id": "REQ-01",
                "condition": "결제 재시도는 최대 3회로 제한해야 한다.",
                "counter": "헬스체크 경로는 제외한다.",
                "source_ref": "§3.2",
            }
        ]
    )

    with FakeVLLM(
        on_verdict=lambda _s: {
            "verdict": "no",
            "code_present": True,
            "reason": "이 청크에 기능이 보이지 않는 단순 미포함 추측이므로 기각",
        }
    ) as server:
        client = LLMClient(EndpointConfig(base_url=server.base_url, model="fake"))
        rf = ReviewFilter(client, {chunk.chunk_id: chunk}, spec=pack)
        finding = Finding(
            path=chunk.path, line=2, dimension=Dimension.DEFECT, severity=Severity.HIGH,
            rule_id=SPEC_RULE_ID, message="로깅 기능 누락", chunk_id=chunk.chunk_id,
            spec_id="REQ-01",
        )
        kept, rejected = rf.filter([finding])
        _check(len(kept) == 0 and len(rejected) == 1, "기각 건수 오류")
        _check(
            rejected[0].reject_reason is RejectReason.SPEC_OMISSION_ONLY,
            f"단순 미포함 사유 분류 실패: {rejected[0].reject_reason}",
        )
        user_msg = server.requests[0]["messages"][1]["content"]
        _check("결제 재시도는 최대 3회로 제한해야 한다." in user_msg, "검증 프롬프트에 스펙 원문 누락")
        _check("헬스체크 경로는 제외한다." in user_msg, "검증 프롬프트에 예외(counter) 원문 누락")


def test_e2e_pipeline_with_spec_and_traced_parity() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        diff_text = _make_git_repo(repo)
        pack = parse_requirements(
            [
                {
                    "id": "REQ-01",
                    "title": "재시도 횟수 상한",
                    "condition": "결제 재시도는 최대 3회로 제한해야 한다.",
                    "severity": "high",
                    "target_paths": ["src/payment/*.py"],
                }
            ]
        )

        def on_findings(schema: dict) -> dict:
            props = schema["properties"]["findings"]["items"]["properties"]
            lines = props["line"]["enum"]
            return {
                "findings": [
                    {
                        "line": lines[0],
                        "rule_id": SPEC_RULE_ID,
                        "spec_id": "REQ-01",
                        "severity": "high",
                        "message": "재시도 상한이 5회로 설정되어 REQ-01(최대 3회)과 모순됩니다.",
                        "suggestion": "max_retries = 3",
                    }
                ]
            }

        with FakeVLLM(on_findings=on_findings) as server:
            cfg = Config(
                generator=EndpointConfig(base_url=server.base_url, model="fake-gen"),
                verifier=EndpointConfig(base_url=server.base_url, model="fake-ver"),
                grounding=GroundingConfig(enabled=False),
            )
            plain = Pipeline(cfg).run_diff(diff_text, repo, spec=pack)
            traced = TracedPipeline(cfg, Tracer(), threading.Event()).run_diff(
                diff_text, repo, spec=pack
            )
            _check(not server.schema_violations, f"스키마 위반: {server.schema_violations}")
            _check(len(plain.kept) == 1, f"유지 건수 오류: {len(plain.kept)}")
            _check(plain.kept[0].spec_id == "REQ-01", f"spec_id 누락: {plain.kept[0]}")
            _check(
                [(f.path, f.line, f.rule_id, f.spec_id) for f in plain.kept]
                == [(f.path, f.line, f.rule_id, f.spec_id) for f in traced.kept],
                "Pipeline 과 TracedPipeline 결과가 다릅니다",
            )

            md = to_markdown(plain)
            sarif = to_sarif(plain)
            html_out = to_html(plain)
            _check("any.spec-mismatch [REQ-01]" in md, "Markdown 리포트에 spec_id 누락")
            _check(sarif["runs"][0]["results"][0]["properties"]["specId"] == "REQ-01", "SARIF specId 누락")
            _check("any.spec-mismatch [REQ-01]" in html_out, "HTML 리포트에 spec_id 누락")

            # spec_only 모드: grounding 이 켜져 있어도 정적분석을 건너뛰고 spec 룰만 실행해야 함
            cfg_spec_only = Config(
                generator=EndpointConfig(base_url=server.base_url, model="fake-gen"),
                verifier=EndpointConfig(base_url=server.base_url, model="fake-ver"),
                grounding=GroundingConfig(enabled=True),
            )
            res_only = Pipeline(cfg_spec_only).run_diff(diff_text, repo, spec=pack, spec_only=True)
            _check("ground" not in res_only.timings, "spec_only 모드에서 정적분석이 실행되었습니다")
            _check(len(res_only.kept) == 1 and res_only.kept[0].spec_id == "REQ-01", "spec_only 결과 오류")


def test_service_spec_file_inline_and_security() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        _make_git_repo(repo)
        spec_path = repo / ".mado" / "spec_pack.json"
        spec_path.parent.mkdir(parents=True)
        spec_path.write_text(
            json.dumps(
                {
                    "source": "docs/spec.md",
                    "requirements": [
                        {
                            "id": "REQ-01",
                            "condition": "재시도는 최대 3회로 제한",
                            "severity": "high",
                        }
                    ],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

        def on_findings(schema: dict) -> dict:
            props = schema["properties"]["findings"]["items"]["properties"]
            line = props["line"].get("enum", [2])[0]
            return {
                "findings": [
                    {
                        "line": line,
                        "rule_id": SPEC_RULE_ID,
                        "spec_id": "REQ-01",
                        "severity": "high",
                        "message": "재시도 상한 위반",
                    }
                ]
            }

        with FakeVLLM(on_findings=on_findings) as server:
            cfg = Config(
                generator=EndpointConfig(base_url=server.base_url, model="fake-gen"),
                verifier=EndpointConfig(base_url=server.base_url, model="fake-ver"),
                grounding=GroundingConfig(enabled=False),
            )
            svc = ReviewService(repo, cfg)
            summary = svc.review_working_tree(spec_file=".mado/spec_pack.json")
            _check("[any.spec-mismatch / REQ-01]" in summary, f"요약에 spec_id 누락:\n{summary}")

            summary_inline = svc.review_file(
                "src/payment/client.py",
                requirements=["REQ-01: 재시도는 최대 3회"],
                spec_only=True,
            )
            _check("[any.spec-mismatch / REQ-01]" in summary_inline, f"인라인 스펙 요약 누락:\n{summary_inline}")

            # spec_only 인데 스펙 미제공 시 오류
            err_missing = False
            try:
                svc.review_working_tree(spec_only=True)
            except ReviewRequestError:
                err_missing = True
            _check(err_missing, "spec_only 단독 호출이 거부되지 않았습니다")

            # 워크스페이스 바깥 spec_file 차단
            err_escape = False
            try:
                svc.review_working_tree(spec_file="../outside.json")
            except ReviewRequestError:
                err_escape = True
            _check(err_escape, "경로 탈출 spec_file 이 거부되지 않았습니다")


def test_cli_parses_spec_and_spec_only() -> None:
    parser = _build_parser()
    rev = parser.parse_args(
        ["review", "--staged", "--spec", "a.json", "--spec", "b.md", "--spec-only"]
    )
    _check([str(p) for p in rev.spec_files] == ["a.json", "b.md"], f"review --spec 오류: {rev.spec_files}")
    _check(rev.spec_only is True, "review --spec-only 누락")

    scn = parser.parse_args(["scan", "src/a.py", "--spec", "spec.json"])
    _check([str(p) for p in scn.spec_files] == ["spec.json"], f"scan --spec 오류: {scn.spec_files}")
    _check(scn.spec_only is False, "scan --spec-only 기본값 오류")


TESTS = [
    test_parse_spec_json_and_markdown,
    test_load_spec_file_confines_to_repo,
    test_select_for_chunk_prioritizes_target_paths_and_caps_at_max,
    test_taxonomy_spec_rule_opt_in_only,
    test_schema_without_spec_is_unchanged_and_with_spec_enforces_enum,
    test_filter_rejects_invalid_spec_ref_deterministically,
    test_filter_injects_spec_text_and_classifies_omission_rejection,
    test_e2e_pipeline_with_spec_and_traced_parity,
    test_service_spec_file_inline_and_security,
    test_cli_parses_spec_and_spec_only,
]


def main() -> int:
    from crex.cli import force_utf8_output

    force_utf8_output()
    failures = 0
    for test in TESTS:
        try:
            test()
        except AssertionError as exc:
            failures += 1
            print(f"FAIL {test.__name__}: {exc}")
        except Exception as exc:  # noqa: BLE001
            failures += 1
            print(f"ERROR {test.__name__}: {type(exc).__name__}: {exc}")
        else:
            print(f"ok   {test.__name__}")
    print(f"\n{len(TESTS) - failures}/{len(TESTS)} 통과")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
