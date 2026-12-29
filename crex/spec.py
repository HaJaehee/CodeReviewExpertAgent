"""요구사항·설계서(Spec Pack) 모델, 로더, 청크별 선별기.

외부 의존성 없이 stdlib 만으로 동작한다. MADO 등 상위 에이전트가 큰 문서에서
추출한 구조화 요구사항 목록(JSON)이나 CLI 에서 지정한 마크다운/텍스트 문서를
`SpecPack` 으로 정규화하고, 각 `ReviewChunk` 에 관련도가 높은 상위 항목만
선별해 프롬프트 토큰 예산(8,192)을 지킨다.
"""

from __future__ import annotations

import fnmatch
import json
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .schema import ReviewChunk, Severity

#: 스펙 불일치 전용 룰 ID. `rules/taxonomy.toml` 의 정의와 일치해야 한다.
SPEC_RULE_ID = "any.spec-mismatch"

#: 일반 코드 결함(스펙 외 지적)을 뜻하는 `spec_id` 센티넬.
#: xgrammar 백엔드에서 빈 문자열 enum 보다 명시적 토큰이 안전하다.
SPEC_NONE_ID = "NONE"

#: 청크 하나에 주입할 최대 요구사항 개수. 8,192 입력 토큰 예산을 지키는 상한.
MAX_SPECS_PER_CHUNK = 6

#: 한 번의 실행에서 허용하는 전체 요구사항 항목 상한.
MAX_SPEC_ITEMS = 200

#: 스펙 섹션이 활성화될 때 청크 라인 상한 계산에서 미리 확보할 토큰 여유분.
SPEC_TOKEN_OVERHEAD = 900

_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_INLINE_REQ_RE = re.compile(r"^\[?([A-Za-z][A-Za-z0-9._-]{1,31})\]?\s*[:\-–—]\s*(.+)$")
_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{1,}|[가-힣]{2,}|\d+")

#: 요구사항 블록 헤더 및 지침 (모델용 프롬프트 상수).
SPEC_BLOCK_EMPTY_PROMPT = "(제공된 요구사항 없음)"


class SpecError(ValueError):
    """사용자가 고칠 수 있는 요구사항 입력 오류."""


@dataclass(frozen=True)
class RequirementItem:
    """검증 가능한 단일 요구사항 항목."""

    id: str
    condition: str
    title: str = ""
    counter: str = ""
    source_ref: str = ""
    target_paths: tuple[str, ...] = ()
    severity: Severity = Severity.MEDIUM

    def render(self) -> str:
        """생성 모델(RuleChecker) 프롬프트용 텍스트."""
        header = f"### [{self.id}]"
        if self.title:
            header += f" {self.title}"
        header += f" ({self.severity.value})"
        if self.source_ref:
            header += f" — 출처: {self.source_ref}"
        lines = [header, f"- 요구 조건: {self.condition.strip()}"]
        if self.counter:
            lines.append(f"- 예외(지적 제외): {self.counter.strip()}")
        return "\n".join(lines)

    def render_for_verifier(self) -> str:
        """검증 모델(ReviewFilter) 프롬프트용 원문 블록."""
        lines = [f"- 요구사항 ID: {self.id}"]
        if self.title:
            lines.append(f"- 제목: {self.title}")
        if self.source_ref:
            lines.append(f"- 문서 출처: {self.source_ref}")
        lines.append(f"- 요구 조건: {self.condition.strip()}")
        if self.counter:
            lines.append(f"- 예외(적용 제외): {self.counter.strip()}")
        return "\n".join(lines)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "condition": self.condition,
            "counter": self.counter,
            "source_ref": self.source_ref,
            "target_paths": list(self.target_paths),
            "severity": self.severity.value,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any], *, fallback_index: int = 1) -> "RequirementItem":
        if not isinstance(data, dict):
            raise SpecError(f"{fallback_index}번째 요구사항 항목은 객체 형식이어야 합니다")

        raw_id = str(data.get("id", "") or "").strip()
        req_id = raw_id or f"REQ-{fallback_index:02d}"
        if req_id.upper() == SPEC_NONE_ID:
            raise SpecError(f"요구사항 ID '{SPEC_NONE_ID}' 는 예약어이므로 사용할 수 없습니다")
        if not _ID_RE.match(req_id):
            raise SpecError(
                f"요구사항 ID '{req_id}' 형식이 올바르지 않습니다 "
                "(영문자·숫자·'.'·'_'·'-' 만 허용합니다)"
            )

        condition = _join_text(data.get("condition") or data.get("text") or data.get("description"))
        if not condition:
            raise SpecError(f"요구사항 '{req_id}' 에 condition 내용이 비어 있습니다")

        title = _join_text(data.get("title"))
        counter = _join_text(data.get("counter") or data.get("exceptions"))
        source_ref = _join_text(data.get("source_ref") or data.get("source"))

        raw_paths = data.get("target_paths") or data.get("paths") or ()
        if isinstance(raw_paths, str):
            target_paths = tuple(p.strip() for p in raw_paths.split(",") if p.strip())
        elif isinstance(raw_paths, (list, tuple)):
            target_paths = tuple(str(p).strip() for p in raw_paths if str(p).strip())
        else:
            raise SpecError(f"요구사항 '{req_id}' 의 target_paths 는 문자열 목록이어야 합니다")

        raw_sev = str(data.get("severity", "medium") or "medium").strip().lower()
        try:
            severity = Severity(raw_sev)
        except ValueError as exc:
            raise SpecError(
                f"요구사항 '{req_id}' 의 심각도 '{raw_sev}' 가 잘못되었습니다 "
                "(high, medium, low 중 하나를 지정하십시오)"
            ) from exc

        return cls(
            id=req_id,
            title=title,
            condition=condition,
            counter=counter,
            source_ref=source_ref,
            target_paths=target_paths,
            severity=severity,
        )


@dataclass
class SpecPack:
    """파이프라인에 전달되는 정규화된 요구사항 묶음."""

    items: list[RequirementItem] = field(default_factory=list)
    source: str = ""

    def __len__(self) -> int:
        return len(self.items)

    def __bool__(self) -> bool:
        return bool(self.items)

    def ids(self) -> list[str]:
        return [item.id for item in self.items]

    def by_id(self, spec_id: str | None) -> RequirementItem | None:
        if not spec_id:
            return None
        for item in self.items:
            if item.id == spec_id:
                return item
        return None

    def select_for_chunk(
        self,
        chunk: ReviewChunk,
        *,
        max_items: int = MAX_SPECS_PER_CHUNK,
    ) -> list[RequirementItem]:
        """현재 청크와 관련도가 높은 요구사항만 상위 `max_items` 건 선별한다.

        1순위: `target_paths` 가 청크 경로에 명시 매칭된 항목
        2순위: `target_paths` 미지정(전역) 항목 중 경량 BM25/토큰 겹침 점수 순
        다른 파일에만 한정된(`target_paths` 가 있지만 현재 청크와 불일치) 항목은 제외한다.
        """
        if not self.items or max_items <= 0:
            return []

        explicit: list[RequirementItem] = []
        general: list[RequirementItem] = []

        for item in self.items:
            if item.target_paths:
                if any(_match_path(chunk.path, pat) for pat in item.target_paths):
                    explicit.append(item)
            else:
                general.append(item)

        candidates = explicit + general
        if not candidates:
            return []
        if len(candidates) <= max_items:
            return candidates

        query_tokens = _chunk_tokens(chunk)
        scored = _score_items(candidates, query_tokens, explicit_ids={i.id for i in explicit})
        return [item for _, item in scored[:max_items]]

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "requirements": [item.to_dict() for item in self.items],
        }


def render_specs_for_prompt(items: list[RequirementItem]) -> str:
    """선별된 요구사항 목록을 프롬프트 조각으로 렌더한다."""
    if not items:
        return SPEC_BLOCK_EMPTY_PROMPT
    return "\n\n".join(item.render() for item in items)


def parse_requirements(
    raw: list[dict[str, Any] | str] | dict[str, Any] | str,
    *,
    source: str = "",
) -> SpecPack:
    """다양한 입력(JSON 객체·리스트·마크다운/텍스트)을 `SpecPack` 으로 정규화한다."""
    resolved_source = source

    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            raise SpecError("요구사항 내용이 비어 있습니다")
        if text.startswith(("{", "[")):
            try:
                parsed = json.loads(text)
            except json.JSONDecodeError as exc:
                raise SpecError(f"요구사항 JSON 파싱에 실패했습니다: {exc}") from exc
            return parse_requirements(parsed, source=source)
        items = _parse_markdown_requirements(text)
        return _build_pack(items, source=resolved_source)

    if isinstance(raw, dict):
        resolved_source = str(raw.get("source") or source or "").strip()
        if "requirements" in raw:
            entries = raw["requirements"]
        elif "items" in raw:
            entries = raw["items"]
        else:
            raise SpecError("요구사항 JSON 객체에는 'requirements' 배열이 필요합니다")
        if not isinstance(entries, list):
            raise SpecError("'requirements' 값은 배열이어야 합니다")
        return parse_requirements(entries, source=resolved_source)

    if isinstance(raw, list):
        items: list[RequirementItem] = []
        for idx, entry in enumerate(raw, 1):
            if isinstance(entry, str):
                text = entry.strip()
                if not text:
                    continue
                items.append(_parse_inline_line(text, idx))
            elif isinstance(entry, dict):
                items.append(RequirementItem.from_dict(entry, fallback_index=idx))
            else:
                raise SpecError(f"{idx}번째 요구사항 항목 형식을 인식할 수 없습니다")
        return _build_pack(items, source=resolved_source)

    raise SpecError("요구사항 입력 형식이 올바르지 않습니다")


def load_spec_file(
    path: Path | str,
    *,
    repo_root: Path | None = None,
    confine_to_repo: bool = False,
) -> SpecPack:
    """디스크의 JSON 또는 마크다운/텍스트 파일에서 `SpecPack` 을 읽는다.

    `confine_to_repo=True` 일 때는 `repo_root` 바깥 경로를 거부한다 (MCP 보안 경계).
    """
    raw_path = Path(path)
    if repo_root is not None and not raw_path.is_absolute():
        resolved = (repo_root / raw_path).resolve()
    else:
        resolved = raw_path.resolve()

    if confine_to_repo and repo_root is not None:
        root_resolved = repo_root.resolve()
        try:
            resolved.relative_to(root_resolved)
        except ValueError as exc:
            raise SpecError(
                f"스펙 파일 '{path}' 는 워크스페이스({root_resolved}) 안에 있어야 합니다"
            ) from exc

    if not resolved.exists():
        raise SpecError(f"스펙 파일을 찾을 수 없습니다: {path}")
    if not resolved.is_file():
        raise SpecError(f"스펙 경로가 파일이 아닙니다: {path}")

    try:
        content = resolved.read_text(encoding="utf-8")
    except OSError as exc:
        raise SpecError(f"스펙 파일을 읽을 수 없습니다: {exc}") from exc

    display_source = str(path)
    if resolved.suffix.lower() == ".json":
        try:
            data = json.loads(content)
        except json.JSONDecodeError as exc:
            raise SpecError(f"스펙 JSON 파일 형식이 올바르지 않습니다 ({path}): {exc}") from exc
        return parse_requirements(data, source=display_source)

    return parse_requirements(content, source=display_source)


def merge_specs(*packs: SpecPack | None) -> SpecPack | None:
    """여러 `SpecPack` 을 하나로 합친다. 중복 ID 는 오류로 거부한다."""
    non_empty = [p for p in packs if p and p.items]
    if not non_empty:
        return None
    if len(non_empty) == 1:
        return non_empty[0]

    combined: list[RequirementItem] = []
    sources: list[str] = []
    for pack in non_empty:
        combined.extend(pack.items)
        if pack.source:
            sources.append(pack.source)
    return _build_pack(combined, source=", ".join(sources))


# --------------------------------------------------------------------------
# 내부 헬퍼
# --------------------------------------------------------------------------


def _build_pack(items: list[RequirementItem], *, source: str = "") -> SpecPack:
    if not items:
        raise SpecError("유효한 요구사항 항목이 하나도 없습니다")
    if len(items) > MAX_SPEC_ITEMS:
        raise SpecError(
            f"요구사항 항목이 {len(items)}건으로 상한({MAX_SPEC_ITEMS}건)을 초과했습니다. "
            "검토 대상에 해당하는 핵심 항목만 추려 전달하십시오"
        )

    seen: set[str] = set()
    for item in items:
        if item.id in seen:
            raise SpecError(f"요구사항 ID '{item.id}' 가 중복되었습니다")
        seen.add(item.id)

    return SpecPack(items=items, source=source)


def _join_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return "\n".join(str(part).strip() for part in value if str(part).strip()).strip()
    return str(value).strip()


def _parse_inline_line(text: str, index: int) -> RequirementItem:
    match = _INLINE_REQ_RE.match(text)
    if match:
        candidate_id, body = match.group(1).strip(), match.group(2).strip()
        if candidate_id.upper() != SPEC_NONE_ID and _ID_RE.match(candidate_id) and body:
            return RequirementItem(id=candidate_id, condition=body)
    return RequirementItem(id=f"REQ-{index:02d}", condition=text)


def _parse_markdown_requirements(text: str) -> list[RequirementItem]:
    """마크다운 불릿·번호 목록·섹션에서 요구사항 항목을 추출한다."""
    items: list[RequirementItem] = []
    current_section = ""
    index = 0

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("```") or line.startswith("---"):
            continue
        if line.startswith("#"):
            current_section = line.lstrip("#").strip()
            continue

        bullet = re.sub(r"^(?:[-*+]\s+|\d+[.)]\s+)", "", line).strip()
        if not bullet:
            continue
        index += 1
        item = _parse_inline_line(bullet, index)
        if current_section and not item.source_ref:
            item = RequirementItem(
                id=item.id,
                title=item.title,
                condition=item.condition,
                counter=item.counter,
                source_ref=current_section,
                target_paths=item.target_paths,
                severity=item.severity,
            )
        items.append(item)

    return items


def _match_path(path: str, pattern: str) -> bool:
    norm_path = path.replace("\\", "/").strip("/")
    norm_pat = pattern.replace("\\", "/").strip("/")
    if not norm_pat:
        return False
    if fnmatch.fnmatch(norm_path, norm_pat) or fnmatch.fnmatch("/" + norm_path, norm_pat):
        return True
    if norm_pat.startswith("**/") and fnmatch.fnmatch(norm_path, norm_pat[3:]):
        return True
    if "/" not in norm_pat and fnmatch.fnmatch(Path(norm_path).name, norm_pat):
        return True
    if fnmatch.fnmatch(norm_path, norm_pat + "/*") or fnmatch.fnmatch(norm_path, norm_pat + "/**"):
        return True
    return False


def _tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    for raw in _TOKEN_RE.findall(text):
        # camelCase / snake_case 를 하위 단어까지 분해해 코드-문서 매칭률을 높인다.
        parts = re.sub(r"([a-z])([A-Z])", r"\1 \2", raw).replace("_", " ").lower().split()
        tokens.extend(p for p in parts if len(p) >= 2)
    return tokens


def _chunk_tokens(chunk: ReviewChunk) -> set[str]:
    parts = [chunk.path, chunk.enclosing_symbol or "", " ".join(chunk.calls)]
    parts.extend(ln.text for ln in chunk.lines)
    return set(_tokenize(" ".join(parts)))


def _score_items(
    items: list[RequirementItem],
    query_tokens: set[str],
    *,
    explicit_ids: set[str],
) -> list[tuple[float, RequirementItem]]:
    docs = [_tokenize(f"{i.id} {i.title} {i.condition} {i.source_ref}") for i in items]
    doc_freq: Counter[str] = Counter()
    for tokens in docs:
        for tok in set(tokens):
            doc_freq[tok] += 1

    n_docs = len(items)
    avg_len = sum(len(d) for d in docs) / max(n_docs, 1)
    k1 = 1.2
    b = 0.75

    scored: list[tuple[float, int, RequirementItem]] = []
    for idx, (item, doc) in enumerate(zip(items, docs)):
        tf = Counter(doc)
        doc_len = max(len(doc), 1)
        bm25 = 0.0
        for tok in query_tokens:
            freq = tf.get(tok, 0)
            if not freq:
                continue
            df = doc_freq[tok]
            idf = math.log((n_docs - df + 0.5) / (df + 0.5) + 1.0)
            bm25 += idf * (freq * (k1 + 1.0)) / (freq + k1 * (1.0 - b + b * doc_len / max(avg_len, 1.0)))

        # 명시적으로 target_paths 에 매칭된 항목에 강한 우선 가중치를 부여한다.
        boost = 100.0 if item.id in explicit_ids else 0.0
        scored.append((boost + bm25, -idx, item))

    scored.sort(key=lambda entry: (entry[0], entry[1]), reverse=True)
    return [(score, item) for score, _, item in scored]
