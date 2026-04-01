import enum

class AttendanceStatus(str, enum.Enum):
    """참석 상태 종류
    - SCHEDULED: 예정
    - ATTENDED: 참석
    - NO_SHOW: 노쇼
    - CANCELLED: 취소
    - SAME_DAY_CANCEL: 당일 취소
    - LATE: 지각
    """
    SCHEDULED = "scheduled"
    ATTENDED = "attended"
    NO_SHOW = "no_show"
    CANCELLED = "cancelled"
    SAME_DAY_CANCEL = "same_day_cancel"
    LATE = "late"
