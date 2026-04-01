"""
ATC Phraseology Exceptions

Custom HTTP exceptions with Korean error messages.
"""
from fastapi import HTTPException, status


class FacilityNotFoundError(HTTPException):
    """시설을 찾을 수 없음"""
    def __init__(self):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="ATC 시설을 찾을 수 없습니다."
        )


class FacilityCodeExistsError(HTTPException):
    """시설 코드 중복"""
    def __init__(self, code: str):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"시설 코드 '{code}'가 이미 존재합니다."
        )


class CategoryNotFoundError(HTTPException):
    """카테고리를 찾을 수 없음"""
    def __init__(self):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="ATC 카테고리를 찾을 수 없습니다."
        )


class PhraseNotFoundError(HTTPException):
    """문구를 찾을 수 없음"""
    def __init__(self):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="ATC 문구를 찾을 수 없습니다."
        )


class PhraseContextNotFoundError(HTTPException):
    """컨텍스트를 찾을 수 없음"""
    def __init__(self):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="문구 컨텍스트를 찾을 수 없습니다."
        )


class SelectionNotFoundError(HTTPException):
    """선택 기록을 찾을 수 없음"""
    def __init__(self):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="선택 기록을 찾을 수 없습니다."
        )


class InstructorPermissionError(HTTPException):
    """교관 권한 필요"""
    def __init__(self):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="이 작업은 교관 권한이 필요합니다."
        )


class InvalidFlightPhaseError(HTTPException):
    """유효하지 않은 비행 단계"""
    def __init__(self, phase: str):
        valid_phases = ["preflight", "taxi", "takeoff", "climb", "cruise",
                        "descent", "approach", "landing", "parking"]
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"유효하지 않은 비행 단계: '{phase}'. 가능한 값: {', '.join(valid_phases)}"
        )


class InvalidRoleError(HTTPException):
    """유효하지 않은 역할"""
    def __init__(self, role: str):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"유효하지 않은 역할: '{role}'. 'atc' 또는 'pilot'로 시작해야 합니다."
        )
