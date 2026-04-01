<%@ page pageEncoding="UTF-8" contentType="text/html; charset=UTF-8" %>
<%@ page import="javabean.*" %>
<%@ page import="java.sql.*, java.util.*, java.text.*, java.io.*, javax.servlet.*" %>
<%@ page import="java.net.URL, java.net.HttpURLConnection" %>

<%
    response.setHeader("cache-control","no-store");
    response.setHeader("Pragma","no-cache");
    response.setDateHeader("Expires",0);

    String userId = (String)session.getAttribute("userId");
    String comCode = (String)session.getAttribute("comCode");
    String userName = (String)session.getAttribute("userName");
    if(userName == null) userName = userId;

    if(userId == null) {
%>
<script>alert('로그인을 하셔야 합니다.'); location.href = 'login.jsp';</script>
<%
        return;
    }

    // Fetch user details
    DbConn db = new DbConn();
    Connection conn = null;
    PreparedStatement ps = null;
    ResultSet rs = null;
    String userEmail = "";

    try {
        conn = db.getConnection();
        String sql = "SELECT userEmail, userName, comCode FROM aqupMember WHERE userId = ?";
        ps = conn.prepareStatement(sql);
        ps.setString(1, userId);
        rs = ps.executeQuery();
        if (rs.next()) {
            userEmail = rs.getString("userEmail");
            if(userEmail == null) userEmail = "";
            if(comCode == null || comCode.isEmpty()) {
                comCode = rs.getString("comCode");
                if(comCode == null) comCode = "";
            }
            if(rs.getString("userName") != null) userName = rs.getString("userName");
        }
    } catch(Exception e) {
        e.printStackTrace();
    } finally {
        if(rs!=null) try{rs.close();}catch(Exception e){}
        if(ps!=null) try{ps.close();}catch(Exception e){}
        if(conn!=null) try{conn.close();}catch(Exception e){}
    }

    // Bridge Login to get JWT token
    String bridgeToken = null;
    String bridgeError = null;
    try {
        URL url = new URL("http://172.17.0.1:8000/account/bridge-login");
        HttpURLConnection httpConn = (HttpURLConnection) url.openConnection();
        httpConn.setRequestMethod("POST");
        httpConn.setRequestProperty("Content-Type", "application/json; charset=UTF-8");
        httpConn.setDoOutput(true);
        httpConn.setConnectTimeout(3000);

        String emailJson = (userEmail == null || userEmail.equals("")) ? "null" : "\"" + userEmail + "\"";
        String comCodeJson = (comCode == null || comCode.equals("")) ? "null" : "\"" + comCode + "\"";

        String jsonPayload = "{"
            + "\"username\": \"" + userId + "\","
            + "\"display_name\": \"" + userName + "\","
            + "\"email\": " + emailJson + ","
            + "\"com_code\": " + comCodeJson + ","
            + "\"secret\": \"AQUP_BRIDGE_SECRET_2024\""
            + "}";

        try(OutputStream os = httpConn.getOutputStream()) {
            byte[] input = jsonPayload.getBytes("UTF-8");
            os.write(input, 0, input.length);
        }

        int status = httpConn.getResponseCode();
        if(status == 200) {
            try(BufferedReader br = new BufferedReader(
              new InputStreamReader(httpConn.getInputStream(), "UTF-8"))) {
                StringBuilder responseSB = new StringBuilder();
                String line;
                while ((line = br.readLine()) != null) {
                    responseSB.append(line.trim());
                }
                String respStr = responseSB.toString();
                int idx = respStr.indexOf("\"access_token\"");
                if(idx != -1) {
                    int colon = respStr.indexOf(":", idx);
                    int valStart = respStr.indexOf("\"", colon + 1);
                    int valEnd = respStr.indexOf("\"", valStart + 1);
                    if(valStart != -1 && valEnd != -1) {
                        bridgeToken = respStr.substring(valStart + 1, valEnd);
                    }
                }
            }
        } else {
            BufferedReader br = new BufferedReader(new InputStreamReader(httpConn.getErrorStream(), "UTF-8"));
            StringBuilder errorSB = new StringBuilder();
            String line;
            while ((line = br.readLine()) != null) { errorSB.append(line.trim()); }
            bridgeError = "Status: " + status + " | " + errorSB.toString();
        }
    } catch (Exception e) {
        bridgeError = e.getMessage();
    }
%>
<!DOCTYPE html>
<html lang="ko">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>AQup TMS - Dashboard</title>

    <link rel="icon" type="image/png" href="./assets/images/favicons/aqup-logo.png">
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css" rel="stylesheet">
    <link href="./assets/lib/bootstrap/dist/css/bootstrap.min.css" rel="stylesheet">
    <link href="./assets/css/style.css" rel="stylesheet">
    <link rel="stylesheet" href="./assets/css/dashboard.css">

    <style>
        .calendar-section { background: #fff; border-radius: 12px; padding: 20px; box-shadow: 0 1px 3px rgba(0,0,0,0.08); }
        .month-nav { display: flex; align-items: center; justify-content: space-between; margin-bottom: 16px; }
        .month-nav h4 { margin: 0; font-weight: 600; font-size: 1.1rem; }
        .month-nav button { border: none; background: #f1f5f9; border-radius: 8px; width: 36px; height: 36px; cursor: pointer; font-size: 1rem; color: #475569; transition: background 0.2s; }
        .month-nav button:hover { background: #e2e8f0; }

        .calendar-table { width: 100%; table-layout: fixed; border-collapse: separate; border-spacing: 2px; }
        .calendar-table th { text-align: center; font-size: 0.8rem; font-weight: 600; color: #64748b; padding: 8px 4px; }
        .calendar-table th.sun { color: #ef4444; }
        .calendar-table th.sat { color: #3b82f6; }
        .calendar-table td { text-align: center; vertical-align: top; height: 68px; border-radius: 8px; padding: 4px 2px; transition: background 0.15s; }
        .calendar-table td:hover:not(.empty) { background: #f8fafc; }
        .day-num { font-size: 0.85rem; font-weight: 500; color: #334155; }
        .day-cell.past .day-num { color: #cbd5e1; }
        .day-cell.today { background: #dbeafe; border: 2px solid #3b82f6; }
        .day-cell.today .day-num { color: #1d4ed8; font-weight: 700; }
        .day-cell.has-booking { background: #f0fdf4; }
        .booking-dots { display: flex; justify-content: center; gap: 3px; margin-top: 3px; flex-wrap: wrap; }
        .dot { width: 7px; height: 7px; border-radius: 50%; display: inline-block; }
        .booking-count { font-size: 0.65rem; color: #64748b; margin-top: 1px; }

        .sim-section { background: #fff; border-radius: 12px; padding: 20px; box-shadow: 0 1px 3px rgba(0,0,0,0.08); }
        .sim-section h5 { font-weight: 600; font-size: 1rem; margin-bottom: 16px; color: #1e293b; }
        .sim-card { border: 1px solid #e2e8f0; border-radius: 10px; padding: 14px; margin-bottom: 12px; border-left: 4px solid #6c757d; transition: transform 0.15s, box-shadow 0.15s; cursor: default; }
        .sim-card:hover { transform: translateY(-1px); box-shadow: 0 4px 12px rgba(0,0,0,0.08); }
        .sim-card .sim-name { font-weight: 600; font-size: 0.95rem; color: #1e293b; }
        .sim-card .sim-meta { font-size: 0.8rem; color: #64748b; margin-top: 2px; }
        .sim-card .sim-badge { display: inline-block; font-size: 0.7rem; padding: 2px 8px; border-radius: 10px; font-weight: 500; }

        .quick-links { margin-top: 24px; }
        .quick-link-card { display: flex; align-items: center; gap: 12px; background: #fff; border-radius: 10px; padding: 12px 16px; text-decoration: none; color: #334155; border: 1px solid #e2e8f0; transition: transform 0.15s, box-shadow 0.15s; }
        .quick-link-card:hover { transform: translateY(-1px); box-shadow: 0 2px 8px rgba(0,0,0,0.08); color: #334155; }
        .quick-link-card i { font-size: 1.3rem; width: 36px; height: 36px; display: flex; align-items: center; justify-content: center; border-radius: 8px; background: #f1f5f9; color: #3b82f6; }
        .quick-link-card span { font-weight: 500; font-size: 0.9rem; }

        .legend { display: flex; flex-wrap: wrap; gap: 12px; margin-top: 12px; padding-top: 12px; border-top: 1px solid #f1f5f9; }
        .legend-item { display: flex; align-items: center; gap: 5px; font-size: 0.75rem; color: #64748b; }

        .loading-spinner { display: flex; align-items: center; justify-content: center; padding: 40px; color: #64748b; }

        footer { margin-top: auto; background: transparent !important; color: #64748b !important; border-top: 1px solid #e2e8f0 !important; }
        footer p, footer a { color: #64748b !important; }
    </style>
</head>
<body>

    <%@ include file="dashboardSidebar.jsp" %>

    <main class="main-content">
        <%@ include file="dashboardHeader.jsp" %>

        <div class="dashboard-container">

            <!-- Welcome Banner -->
            <div class="welcome-section mb-4">
                <h4 class="welcome-message">환영합니다, <%= userName %>님!</h4>
                <p class="welcome-sub">오늘도 안전하고 즐거운 비행 되세요.</p>
            </div>

            <% if(bridgeToken != null) { %>

            <!-- Reservation Overview -->
            <div class="row mb-4">
                <!-- Calendar -->
                <div class="col-lg-7 mb-3 mb-lg-0">
                    <div class="calendar-section">
                        <div class="month-nav">
                            <button onclick="prevMonth()" title="이전 달"><i class="fas fa-chevron-left"></i></button>
                            <h4 id="monthLabel"></h4>
                            <button onclick="nextMonth()" title="다음 달"><i class="fas fa-chevron-right"></i></button>
                        </div>
                        <div id="calendarGrid">
                            <div class="loading-spinner"><i class="fas fa-spinner fa-spin me-2"></i> 예약 현황을 불러오는 중...</div>
                        </div>
                        <div id="calendarLegend" class="legend"></div>
                    </div>
                </div>

                <!-- Simulator List -->
                <div class="col-lg-5">
                    <div class="sim-section">
                        <h5><i class="fas fa-desktop me-2"></i>시뮬레이터 현황</h5>
                        <div id="simulatorList">
                            <div class="loading-spinner"><i class="fas fa-spinner fa-spin me-2"></i> 로딩 중...</div>
                        </div>
                    </div>
                </div>
            </div>

            <% } else { %>
            <!-- Bridge Login Failed -->
            <div class="alert alert-warning mb-4">
                <i class="fas fa-exclamation-triangle me-2"></i>
                예약 현황을 불러올 수 없습니다.
                <small class="d-block mt-1 text-muted"><%= bridgeError != null ? bridgeError : "" %></small>
                <button class="btn btn-sm btn-outline-primary mt-2" onclick="location.reload()">다시 시도</button>
            </div>
            <% } %>

            <!-- Quick Links -->
            <div class="quick-links">
                <div class="row g-3">
                    <div class="col-6 col-md-4 col-lg-3">
                        <a href="chklist.jsp" target="_blank" class="quick-link-card">
                            <i class="fas fa-clipboard-check"></i>
                            <span>비행 체크리스트</span>
                        </a>
                    </div>
                    <div class="col-6 col-md-4 col-lg-3">
                        <a href="flightTimeInsertSelect.jsp" target="_blank" class="quick-link-card">
                            <i class="fas fa-clock"></i>
                            <span>비행 시간 기록</span>
                        </a>
                    </div>
                    <div class="col-6 col-md-4 col-lg-3">
                        <a href="flightResultList.jsp" target="_blank" class="quick-link-card">
                            <i class="fas fa-chart-bar"></i>
                            <span>비행 결과</span>
                        </a>
                    </div>
                    <div class="col-6 col-md-4 col-lg-3">
                        <a href="myFlightLogbook.jsp" target="_blank" class="quick-link-card">
                            <i class="fas fa-book"></i>
                            <span>비행 로그</span>
                        </a>
                    </div>
                    <div class="col-6 col-md-4 col-lg-3">
                        <a href="eduProgressList.jsp" target="_blank" class="quick-link-card">
                            <i class="fas fa-graduation-cap"></i>
                            <span>교육진도 조회</span>
                        </a>
                    </div>
                    <div class="col-6 col-md-4 col-lg-3">
                        <a href="eduCourseList.jsp" target="_blank" class="quick-link-card">
                            <i class="fas fa-list-alt"></i>
                            <span>교육과정 목록</span>
                        </a>
                    </div>
                </div>
            </div>

            <jsp:include page="footer.jsp" />
        </div>
    </main>

    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js"></script>

    <% if(bridgeToken != null) { %>
    <script>
    var API_TOKEN = '<%= bridgeToken %>';
    var SIM_COLORS = ['#3b82f6','#10b981','#f59e0b','#ef4444','#8b5cf6','#ec4899','#06b6d4','#84cc16'];
    var currentYear, currentMonth;
    var allSimulators = [];
    var allBookings = [];
    var simColorMap = {};

    async function apiFetch(url) {
        var resp = await fetch(url, {
            headers: { 'Authorization': 'Bearer ' + API_TOKEN }
        });
        if (resp.status === 401) { location.reload(); return []; }
        if (!resp.ok) throw new Error('API Error: ' + resp.status);
        return resp.json();
    }

    function getCalendarDays(year, month) {
        var daysInMonth = new Date(year, month, 0).getDate();
        var firstDay = new Date(year, month - 1, 1).getDay();
        var days = [];
        for (var i = 0; i < firstDay; i++) days.push(0);
        for (var d = 1; d <= daysInMonth; d++) days.push(d);
        while (days.length % 7 !== 0) days.push(0);
        return days;
    }

    function renderCalendar(year, month, bookings) {
        var days = getCalendarDays(year, month);
        var today = new Date();
        var todayStr = today.getFullYear() + '-' + String(today.getMonth()+1).padStart(2,'0') + '-' + String(today.getDate()).padStart(2,'0');
        var headers = ['일','월','화','수','목','금','토'];
        var html = '<table class="calendar-table"><thead><tr>';
        headers.forEach(function(h, i) {
            var cls = i === 0 ? ' class="sun"' : (i === 6 ? ' class="sat"' : '');
            html += '<th' + cls + '>' + h + '</th>';
        });
        html += '</tr></thead><tbody>';

        for (var w = 0; w < days.length; w += 7) {
            html += '<tr>';
            for (var d = 0; d < 7; d++) {
                var day = days[w + d];
                if (day === 0) {
                    html += '<td class="empty"></td>';
                } else {
                    var dateStr = year + '-' + String(month).padStart(2,'0') + '-' + String(day).padStart(2,'0');
                    var dayBk = bookings.filter(function(b) { return b.when === dateStr; });
                    var isToday = dateStr === todayStr;
                    var isPast = new Date(year, month-1, day) < new Date(today.getFullYear(), today.getMonth(), today.getDate());

                    var cls = 'day-cell';
                    if (isPast) cls += ' past';
                    if (isToday) cls += ' today';
                    if (dayBk.length > 0) cls += ' has-booking';

                    html += '<td class="' + cls + '">';
                    html += '<div class="day-num">' + day + '</div>';
                    if (dayBk.length > 0) {
                        html += '<div class="booking-dots">';
                        var simIds = [];
                        dayBk.forEach(function(b) {
                            if (b.sim_id && simIds.indexOf(b.sim_id) === -1) simIds.push(b.sim_id);
                        });
                        simIds.forEach(function(sid) {
                            html += '<span class="dot" style="background:' + (simColorMap[sid] || '#6c757d') + '"></span>';
                        });
                        html += '</div>';
                        if (dayBk.length > 1) {
                            html += '<div class="booking-count">' + dayBk.length + '건</div>';
                        }
                    }
                    html += '</td>';
                }
            }
            html += '</tr>';
        }
        html += '</tbody></table>';
        document.getElementById('calendarGrid').innerHTML = html;
    }

    function renderLegend() {
        var html = '';
        allSimulators.forEach(function(sim) {
            var color = simColorMap[sim.id] || '#6c757d';
            var name = sim.sim_format || ('SIM #' + sim.id);
            html += '<div class="legend-item"><span class="dot" style="background:' + color + '"></span>' + name + '</div>';
        });
        document.getElementById('calendarLegend').innerHTML = html;
    }

    function renderSimulatorCards(bookings) {
        var todayStr = new Date().toISOString().split('T')[0];
        var html = '';
        if (allSimulators.length === 0) {
            html = '<p class="text-muted text-center py-3">등록된 시뮬레이터가 없습니다.</p>';
            document.getElementById('simulatorList').innerHTML = html;
            return;
        }
        allSimulators.forEach(function(sim) {
            var color = simColorMap[sim.id] || '#6c757d';
            var name = sim.sim_format || ('SIM #' + sim.id);
            var todayBk = bookings.filter(function(b) { return b.sim_id === sim.id && b.when === todayStr; });
            var monthBk = bookings.filter(function(b) { return b.sim_id === sim.id; });

            html += '<div class="sim-card" style="border-left-color:' + color + '">';
            html += '<div class="sim-name">' + name + '</div>';
            html += '<div class="sim-meta">';
            if (sim.sim_class) html += sim.sim_class;
            if (sim.sim_grade) html += ' / ' + sim.sim_grade;
            html += '</div>';
            if (sim.manager_name) {
                html += '<div class="sim-meta"><i class="fas fa-user-tie me-1"></i>' + sim.manager_name + '</div>';
            }
            html += '<div class="mt-2">';
            html += '<span class="sim-badge" style="background:' + color + '20; color:' + color + '">오늘 ' + todayBk.length + '건</span> ';
            html += '<span class="sim-badge" style="background:#f1f5f9; color:#64748b">이번달 ' + monthBk.length + '건</span>';
            html += '</div>';
            html += '</div>';
        });
        document.getElementById('simulatorList').innerHTML = html;
    }

    function updateMonthLabel() {
        document.getElementById('monthLabel').textContent = currentYear + '년 ' + currentMonth + '월';
    }

    async function loadMonthData() {
        allBookings = [];
        var promises = allSimulators.map(function(sim) {
            return apiFetch('/simulators/' + sim.id + '/bookings?page_size=200')
                .then(function(data) {
                    if (Array.isArray(data)) {
                        data.forEach(function(b) { b.sim_id = sim.id; });
                    }
                    return data;
                })
                .catch(function() { return []; });
        });
        var results = await Promise.all(promises);
        results.forEach(function(data) {
            if (Array.isArray(data)) {
                allBookings = allBookings.concat(data);
            }
        });

        var monthBookings = allBookings.filter(function(b) {
            if (!b.when) return false;
            var parts = b.when.split('-');
            return parseInt(parts[0]) === currentYear && parseInt(parts[1]) === currentMonth;
        });

        updateMonthLabel();
        renderCalendar(currentYear, currentMonth, monthBookings);
        renderSimulatorCards(monthBookings);
    }

    function prevMonth() {
        currentMonth--;
        if (currentMonth < 1) { currentMonth = 12; currentYear--; }
        loadMonthData();
    }

    function nextMonth() {
        currentMonth++;
        if (currentMonth > 12) { currentMonth = 1; currentYear++; }
        loadMonthData();
    }

    async function init() {
        var now = new Date();
        currentYear = now.getFullYear();
        currentMonth = now.getMonth() + 1;

        try {
            allSimulators = await apiFetch('/simulators');
            if (!Array.isArray(allSimulators)) allSimulators = [];
            allSimulators.forEach(function(sim, i) {
                simColorMap[sim.id] = SIM_COLORS[i % SIM_COLORS.length];
            });
            renderLegend();
            await loadMonthData();
        } catch(e) {
            console.error('Init error:', e);
            document.getElementById('calendarGrid').innerHTML = '<div class="text-center text-muted py-4"><i class="fas fa-exclamation-circle me-2"></i>데이터를 불러올 수 없습니다.</div>';
            document.getElementById('simulatorList').innerHTML = '<div class="text-center text-muted py-3">시뮬레이터 정보를 불러올 수 없습니다.</div>';
        }
    }

    document.addEventListener('DOMContentLoaded', init);
    </script>
    <% } %>

</body>
</html>
