from collections.abc import Callable, Iterable
from datetime import datetime

from lafinvest.domain.models import (
    CheckType,
    EvidenceSource,
    Finding,
    Severity,
    SourceResolutionStatus,
    SourceTimestampBasis,
    Verification,
    VerificationBasis,
    VerificationStatus,
    VerificationSummary,
)

SUPPORTED_CHECKS = frozenset({CheckType.POINT_IN_TIME})


class VerificationEngine:
    """근거가 확인된 검사만 완료로 판정하는 최소 검증 엔진."""

    version = "baseline-0.4.0"

    def verify(
        self,
        *,
        verification_id: str,
        checks: tuple[CheckType, ...],
        policy: str,
        sources: tuple[EvidenceSource, ...],
        as_of: datetime,
        finding_id_factory: Callable[[str], str],
    ) -> Verification:
        deduplicated_sources = self._deduplicate_sources(sources)
        findings: list[Finding] = []
        limitations: list[str] = []
        resolved: set[CheckType] = set()
        unresolved: set[CheckType] = set()

        if CheckType.POINT_IN_TIME in checks:
            point_in_time_resolved = self._check_point_in_time(
                sources=deduplicated_sources,
                as_of=as_of,
                policy=policy,
                findings=findings,
                finding_id_factory=finding_id_factory,
            )
            target = resolved if point_in_time_resolved else unresolved
            target.add(CheckType.POINT_IN_TIME)
            if not point_in_time_resolved:
                limitations.append("point_in_time 검증에는 모든 근거의 published_at이 필요합니다.")

        for check in checks:
            if check in SUPPORTED_CHECKS:
                continue
            unresolved.add(check)
            limitations.append(self._unsupported_check_message(check))

        status = self._status(
            findings=findings,
            unresolved=unresolved,
        )
        score = self._score(
            status=status,
            findings=findings,
            resolved=resolved,
        )
        return Verification(
            id=verification_id,
            status=status,
            score=score,
            basis=self._basis(deduplicated_sources),
            policy=policy,
            checks=checks,
            resolved_checks=tuple(sorted(resolved, key=str)),
            unresolved_checks=tuple(sorted(unresolved, key=str)),
            summary=VerificationSummary(
                total_claims=0,
                verified=0,
                unsupported=len(unresolved),
                contradicted=sum(
                    finding.category == "future_information_detected" for finding in findings
                ),
                numeric_errors=0,
            ),
            findings=tuple(findings),
            sources=deduplicated_sources,
            limitations=tuple(dict.fromkeys(limitations)),
            as_of=as_of,
            engine_version=self.version,
        )

    @staticmethod
    def _deduplicate_sources(
        sources: Iterable[EvidenceSource],
    ) -> tuple[EvidenceSource, ...]:
        unique: dict[tuple[str, str | None], EvidenceSource] = {}
        for source in sources:
            unique[(source.uri, source.content_hash)] = source
        return tuple(unique.values())

    @staticmethod
    def _basis(
        sources: tuple[EvidenceSource, ...],
    ) -> VerificationBasis:
        if not sources:
            return VerificationBasis.INPUT_ONLY
        if all(source.content_hash and source.snapshot_uri for source in sources):
            return VerificationBasis.SOURCE_SNAPSHOT
        return VerificationBasis.SOURCE_REFERENCED

    @staticmethod
    def _check_point_in_time(
        *,
        sources: tuple[EvidenceSource, ...],
        as_of: datetime,
        policy: str,
        findings: list[Finding],
        finding_id_factory: Callable[[str], str],
    ) -> bool:
        if not sources:
            findings.append(
                Finding(
                    id=finding_id_factory("find"),
                    category="insufficient_evidence",
                    severity=Severity.MEDIUM,
                    explanation=("시점 검증을 수행할 근거 자료가 없습니다."),
                    check=CheckType.POINT_IN_TIME,
                    deterministic=True,
                )
            )
            return False

        complete = True
        for source in sources:
            if source.resolution_status is SourceResolutionStatus.UNAVAILABLE:
                complete = False
                findings.append(
                    Finding(
                        id=finding_id_factory("find"),
                        category="evidence_resolution_failed",
                        severity=Severity.MEDIUM,
                        explanation=(
                            "근거 자료 Provider에서 Source Metadata를 확인하지 못했습니다."
                        ),
                        check=CheckType.POINT_IN_TIME,
                        actual=source.resolution_error,
                        deterministic=True,
                        evidence_source_ids=(source.id,),
                    )
                )
                continue
            if source.published_at is None:
                complete = False
                findings.append(
                    Finding(
                        id=finding_id_factory("find"),
                        category="missing_publication_time",
                        severity=Severity.MEDIUM,
                        explanation=(
                            "근거 자료의 공개 시점이 없어 미래 정보 사용 여부를 판정할 수 없습니다."
                        ),
                        check=CheckType.POINT_IN_TIME,
                        deterministic=True,
                        evidence_source_ids=(source.id,),
                    )
                )
                continue
            if source.timestamp_basis is SourceTimestampBasis.SEC_ACCEPTANCE_ESTIMATE:
                findings.append(
                    Finding(
                        id=finding_id_factory("find"),
                        category="estimated_publication_time",
                        severity=(Severity.LOW if policy == "strict" else Severity.INFO),
                        explanation=(
                            "SEC는 정확한 공개 시각을 제공하지 않아 "
                            "acceptance time에 안전 여유를 더한 "
                            "추정값을 사용했습니다."
                        ),
                        check=CheckType.POINT_IN_TIME,
                        deterministic=True,
                        evidence_source_ids=(source.id,),
                    )
                )
            if source.published_at > as_of:
                findings.append(
                    Finding(
                        id=finding_id_factory("find"),
                        category="future_information_detected",
                        severity=Severity.HIGH,
                        explanation=("분석 기준 시점 이후 공개된 자료가 사용되었습니다."),
                        check=CheckType.POINT_IN_TIME,
                        expected=(f"published_at <= {as_of.isoformat()}"),
                        actual=source.published_at.isoformat(),
                        deterministic=True,
                        evidence_source_ids=(source.id,),
                    )
                )
        return complete

    @staticmethod
    def _unsupported_check_message(check: CheckType) -> str:
        messages = {
            CheckType.CLAIMS: (
                "Claim Extraction 엔진이 아직 연결되지 않아 주장 단위 검증을 완료할 수 없습니다."
            ),
            CheckType.NUMERIC_ACCURACY: (
                "SEC/DART Fact와 Formula Engine이 아직 연결되지 않아 "
                "수치 정확도를 판정하지 않습니다."
            ),
            CheckType.PERIOD_CONSISTENCY: (
                "Fiscal Period Resolver가 아직 연결되지 않아 기간 일치 여부를 판정하지 않습니다."
            ),
            CheckType.CITATION_ENTAILMENT: (
                "원문 Snapshot과 Entailment Engine이 아직 연결되지 않아 "
                "인용 적합성을 판정하지 않습니다."
            ),
            CheckType.INTERNAL_CONSISTENCY: (
                "Claim Graph가 아직 연결되지 않아 문서 내부 일관성을 판정하지 않습니다."
            ),
        }
        return messages[check]

    @staticmethod
    def _status(
        *,
        findings: list[Finding],
        unresolved: set[CheckType],
    ) -> VerificationStatus:
        if any(finding.severity in {Severity.CRITICAL, Severity.HIGH} for finding in findings):
            return VerificationStatus.FAILED
        if unresolved:
            return VerificationStatus.INCONCLUSIVE
        if any(finding.severity in {Severity.LOW, Severity.MEDIUM} for finding in findings):
            return VerificationStatus.WARNING
        return VerificationStatus.PASSED

    @staticmethod
    def _score(
        *,
        status: VerificationStatus,
        findings: list[Finding],
        resolved: set[CheckType],
    ) -> float | None:
        if status is VerificationStatus.INCONCLUSIVE or not resolved:
            return None
        if status is VerificationStatus.FAILED:
            return 0.0
        if status is VerificationStatus.WARNING:
            return max(
                0.0,
                1.0 - 0.1 * len(findings),
            )
        return 1.0
