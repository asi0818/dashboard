"""
ATC Phraseology Context Builder for Gemini AI

Builds contextual ATC phrase references for Gemini prompts based on flight conditions.
"""
from sqlmodel import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from .models import ATCPhrase, ATCCategory, ATCFacility


class ATCPhraseologyContextBuilder:
    """Gemini AI용 ATC 문구 컨텍스트 빌더"""

    # Flight phase usage guidelines (Korean)
    USAGE_GUIDELINES = {
        "preflight": "ATIS 청취 후 Clearance Delivery에 연락. 콜사인, 위치, 의도를 명확히 전달하세요.",
        "taxi": "Ground Control 지시에 따라 이동. 활주로 횡단 시 반드시 허가를 받으세요.",
        "takeoff": "Tower 이륙 허가 후 활주로 진입. 이륙 허가는 반드시 복창하세요.",
        "climb": "Departure 주파수로 이관. 고도 및 헤딩 지시를 복창하세요.",
        "cruise": "Center/Control 교신. 고도 변경, 기상 정보 요청이 가능합니다.",
        "descent": "Approach 교신 시작. STAR 지시 및 고도 제한을 준수하세요.",
        "approach": "Final Approach 시 속도 및 간격 유지. 시정을 확인하세요.",
        "landing": "Tower 착륙 허가를 받으세요. Go-around 절차를 숙지하세요.",
        "parking": "Ground로 이관. 주기장 이동 지시를 준수하세요.",
    }

    def __init__(self, session: AsyncSession):
        self.session = session

    async def build_context(
        self,
        flight_phase: str,
        facility_code: str | None = None,
        altitude: int | None = None,
        speed: int | None = None,
        position_type: str | None = None,
        situation_type: str | None = None,
        limit: int = 30,
    ) -> dict:
        """
        비행 컨텍스트에 맞는 ATC 문구 컨텍스트 구성

        Args:
            flight_phase: 비행 단계 (preflight, taxi, takeoff, climb, cruise, descent, approach, landing, parking)
            facility_code: 시설 코드 (TWR, GND, APP, CTR 등)
            altitude: 현재 고도 (ft)
            speed: 현재 속도 (kts)
            position_type: 위치 유형 (runway, taxiway, final, etc.)
            situation_type: 상황 유형 (normal, emergency, go_around, etc.)
            limit: 최대 반환 개수

        Returns:
            {
                "flight_phase": "approach",
                "facility": "APP",
                "altitude_context": "3000ft",
                "speed_context": "120kts",
                "phrases": [...],
                "usage_guidelines": "..."
            }
        """
        # Build base query
        stmt = (
            select(ATCPhrase)
            .join(ATCCategory)
            .join(ATCFacility)
            .options(selectinload(ATCPhrase.contexts))
            .where(ATCPhrase.is_active == True)
        )

        # Filter by flight phase
        if flight_phase:
            stmt = stmt.where(ATCCategory.flight_phase == flight_phase.lower())

        # Filter by facility
        if facility_code:
            stmt = stmt.where(ATCFacility.code == facility_code.upper())

        # Execute query
        result = await self.session.execute(stmt)
        phrases = result.scalars().all()

        # Score and rank phrases based on context match
        scored_phrases = []
        for phrase in phrases:
            score = self._calculate_relevance_score(
                phrase,
                altitude=altitude,
                speed=speed,
                position_type=position_type,
                situation_type=situation_type,
            )
            scored_phrases.append((phrase, score))

        # Sort by score descending, then by priority
        scored_phrases.sort(key=lambda x: (x[1], x[0].priority), reverse=True)

        # Take top results
        top_phrases = scored_phrases[:limit]

        # Format output
        return {
            "flight_phase": flight_phase,
            "facility": facility_code,
            "altitude_context": f"{altitude}ft" if altitude else None,
            "speed_context": f"{speed}kts" if speed else None,
            "phrases": [
                {
                    "role": p.role,
                    "phrase": p.phrase,
                    "phrase_ko": p.phrase_ko,
                    "meaning": p.meaning,
                    "readback_required": p.readback_required,
                    "pilot_readback_template": p.pilot_readback_template,
                    "tags": p.tags or [],
                    "relevance_score": round(score, 2),
                }
                for p, score in top_phrases
            ],
            "usage_guidelines": self._get_usage_guidelines(flight_phase),
        }

    def _calculate_relevance_score(
        self,
        phrase: ATCPhrase,
        altitude: int | None,
        speed: int | None,
        position_type: str | None,
        situation_type: str | None,
    ) -> float:
        """컨텍스트 매칭 점수 계산"""
        base_score = 0.5

        # If no contexts defined, use base score + priority bonus
        if not phrase.contexts:
            return base_score + (phrase.priority * 0.05)

        # Check phrase contexts
        best_context_score = 0.0
        for ctx in phrase.contexts:
            match_score = 0.0
            match_count = 0
            total_checks = 0

            # Altitude match
            if ctx.altitude_min is not None or ctx.altitude_max is not None:
                total_checks += 1
                if altitude is not None:
                    alt_min = ctx.altitude_min or 0
                    alt_max = ctx.altitude_max or 99999
                    if alt_min <= altitude <= alt_max:
                        match_score += 0.2
                        match_count += 1

            # Speed match
            if ctx.speed_min is not None or ctx.speed_max is not None:
                total_checks += 1
                if speed is not None:
                    spd_min = ctx.speed_min or 0
                    spd_max = ctx.speed_max or 9999
                    if spd_min <= speed <= spd_max:
                        match_score += 0.15
                        match_count += 1

            # Position type match
            if ctx.position_type:
                total_checks += 1
                if position_type and ctx.position_type.lower() == position_type.lower():
                    match_score += 0.3
                    match_count += 1

            # Situation type match
            if ctx.situation_type:
                total_checks += 1
                if situation_type and ctx.situation_type.lower() == situation_type.lower():
                    match_score += 0.35
                    match_count += 1

            # Apply weight
            if match_count > 0:
                weighted_score = match_score * ctx.match_weight
                if weighted_score > best_context_score:
                    best_context_score = weighted_score

        # Final score = base + context bonus + priority bonus
        final_score = base_score + best_context_score + (phrase.priority * 0.05)
        return min(final_score, 1.0)

    def _get_usage_guidelines(self, flight_phase: str) -> str:
        """비행 단계별 사용 가이드라인"""
        return self.USAGE_GUIDELINES.get(
            flight_phase.lower() if flight_phase else "",
            "표준 ATC 교신 절차를 준수하십시오."
        )

    def format_for_gemini_prompt(self, context: dict) -> str:
        """Gemini 프롬프트용 텍스트 포맷"""
        lines = [
            f"[ATC Phraseology Reference - {(context.get('flight_phase') or 'GENERAL').upper()}]",
        ]

        if context.get("facility"):
            lines.append(f"Facility: {context['facility']}")

        if context.get("altitude_context"):
            lines.append(f"Altitude: {context['altitude_context']}")

        if context.get("speed_context"):
            lines.append(f"Speed: {context['speed_context']}")

        lines.append("")
        lines.append("Available Standard Phrases (ordered by relevance):")
        lines.append("")

        for i, p in enumerate(context.get("phrases", []), 1):
            role_label = "ATC" if p["role"].startswith("atc") else "PILOT"
            lines.append(f"{i}. [{role_label}] {p['phrase']}")

            if p.get("phrase_ko"):
                lines.append(f"   Korean: {p['phrase_ko']}")

            if p.get("meaning"):
                lines.append(f"   Meaning: {p['meaning']}")

            if p.get("readback_required"):
                lines.append("   ** Readback Required **")
                if p.get("pilot_readback_template"):
                    lines.append(f"   Readback Template: {p['pilot_readback_template']}")

            if p.get("tags"):
                lines.append(f"   Tags: {', '.join(p['tags'])}")

            lines.append("")

        lines.append("[Usage Guidelines]")
        lines.append(context.get("usage_guidelines", ""))
        lines.append("")
        lines.append("[Instructions for ATC Response]")
        lines.append("- Use the standard phraseology from the list above when responding")
        lines.append("- Replace placeholders like [CALLSIGN], [RWY], [ALT] with actual values")
        lines.append("- Maintain professional ATC communication style")
        lines.append("- Ensure readback items are clearly stated for pilot confirmation")

        return "\n".join(lines)


async def get_atc_context_for_gemini(
    session: AsyncSession,
    flight_phase: str,
    facility_code: str | None = None,
    altitude: int | None = None,
    speed: int | None = None,
    position_type: str | None = None,
    situation_type: str | None = None,
    limit: int = 20,
) -> str:
    """
    Get formatted ATC context for Gemini prompts.

    Convenience function to be used in existing Gemini service integration.

    Usage:
        atc_context = await get_atc_context_for_gemini(
            session, "approach", "APP", altitude=3000
        )
        prompt = f'''
        {atc_context}

        Based on the above phraseology reference, respond as ATC to:
        Pilot: "{pilot_message}"
        '''
    """
    builder = ATCPhraseologyContextBuilder(session)
    context = await builder.build_context(
        flight_phase=flight_phase,
        facility_code=facility_code,
        altitude=altitude,
        speed=speed,
        position_type=position_type,
        situation_type=situation_type,
        limit=limit,
    )
    return builder.format_for_gemini_prompt(context)
