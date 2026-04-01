import gspread
from oauth2client.service_account import ServiceAccountCredentials
import os
import json
from datetime import datetime

# Google Sheets Config
SPREADSHEET_ID = os.environ.get("SPREADSHEET_ID", "1751tzJJ3tNkUUgzRZJqWkj9vAatusknJnDGNcw-Tbds")
CREDENTIALS_FILE = os.path.join(os.path.dirname(__file__), "google_credentials.json")

def append_flight_analysis(session_data, ai_analysis):
    """
    Append flight telemetry summary and AI analysis to Google Sheets.
    """
    if SPREADSHEET_ID == "YOUR_SPREADSHEET_ID":
        print("Sheets Error: SPREADSHEET_ID not configured.")
        return False

    try:
        # 1. Authorize
        scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
        creds = ServiceAccountCredentials.from_json_keyfile_name(CREDENTIALS_FILE, scope)
        client = gspread.authorize(creds)

        # 2. Open Spreadsheet
        sh = client.open_by_key(SPREADSHEET_ID)
        worksheet = sh.get_worksheet(0) # 첫 번째 탭 사용

        # 3. Prepare Row Data
        # session_data: DB에서 가져온 비행 정보 (날짜, 사용자ID, 기종 등)
        # ai_analysis: Gemini가 생성한 JSON 결과
        
        row = [
            session_data.get('fl_date', ''),
            session_data.get('dep_time', ''),
            session_data.get('user_id', ''),
            session_data.get('ac_type', ''),
            session_data.get('sub_id', ''),     # Course Name
            ai_analysis.get('assessment_result', ''), # S/US Status
            ai_analysis.get('overall_grade', ''),     # Summary
            json.dumps(ai_analysis.get('maneuver_identification', {}), ensure_ascii=False),
            ai_analysis.get('crm_analysis', ''),
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ]

        # 4. Append Row
        worksheet.append_row(row)
        print(f"Sheets Success: Data appended to {sh.title}")
        return True

    except Exception as e:
        print(f"Sheets Error: {str(e)}")
        return False
