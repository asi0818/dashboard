// Dashboard JS

let map;
let polyline;
let altChart;
let speedChart;

document.addEventListener('DOMContentLoaded', () => {
    initMap();
    initCharts();
    loadFlightList();

    document.getElementById('flightSelect').addEventListener('change', (e) => {
        loadFlightData(e.target.value);
    });
});

function initMap() {
    // Initialize Leaflet Map
    map = L.map('map').setView([37.5665, 126.9780], 13); // Default to Seoul

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '&copy; OpenStreetMap contributors'
    }).addTo(map);
}

function initCharts() {
    const commonOptions = {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
            legend: { display: false }
        },
        scales: {
            x: { display: false }, // Hide X axis labels for cleaner look
            y: { beginAtZero: false } # Actually, altitude shouldn't start at zero necessarily
        }
    };

    // Altitude Chart
    const ctxAlt = document.getElementById('altChart').getContext('2d');
    altChart = new Chart(ctxAlt, {
        type: 'line',
        data: {
            labels: [],
            datasets: [{
                label: 'Altitude (ft)',
                data: [],
                borderColor: '#6366f1', # Indigo
                backgroundColor: 'rgba(99, 102, 241, 0.1)',
                fill: true,
                tension: 0.4,
                pointRadius: 0
            }]
        },
        options: { ...commonOptions, plugins: { ...commonOptions.plugins, title: { display: true, text: 'Altitude (MSL)' } } }
    });

    // Speed Chart
    const ctxSpeed = document.getElementById('speedChart').getContext('2d');
    speedChart = new Chart(ctxSpeed, {
        type: 'line',
        data: {
            labels: [],
            datasets: [{
                label: 'Airspeed (kts)',
                data: [],
                borderColor: '#10b981', # Emerald
                backgroundColor: 'rgba(16, 185, 129, 0.1)',
                fill: true,
                tension: 0.4,
                pointRadius: 0
            }]
        },
        options: { ...commonOptions, plugins: { ...commonOptions.plugins, title: { display: true, text: 'Airspeed (IAS)' } } }
    });
}

async function loadFlightList() {
    try {
        const res = await fetch('/api/flights');
        const data = await res.json();

        if (!data.ok) {
            console.error("Failed to load flights:", data.error);
            return;
        }

        const select = document.getElementById('flightSelect');
        select.innerHTML = '<option value="">-- Select Flight Session --</option>';

        data.flights.forEach(f => {
            const opt = document.createElement('option');
            opt.value = f.filename;
            // Format nice date from filename if possible, else just filename
            opt.textContent = `${f.filename} (${(f.size / 1024).toFixed(1)} KB)`;
            select.appendChild(opt);
        });

        // Select first if available
        if (data.flights.length > 0) {
            select.value = data.flights[0].filename;
            loadFlightData(data.flights[0].filename);
        }

    } catch (err) {
        console.error("Error loading list:", err);
    }
}

async function loadFlightData(filename) {
    if (!filename) return;

    try {
        const res = await fetch(`/api/flights/${filename}`);
        const result = await res.json();

        if (!result.ok) return;

        const points = result.data;
        if (points.length === 0) return;

        updateDashboardInfo(points[0]);
        updateMap(points);
        updateCharts(points);
        updateGrading(points);

    } catch (err) {
        console.error("Error loading data:", err);
    }
}

function updateDashboardInfo(firstPoint) {
    if (!firstPoint.meta) return;

    document.getElementById('studentName').textContent = firstPoint.meta.student_name || 'Unknown';
    document.getElementById('sessionInfo').textContent = `${firstPoint.meta.ac_type} - ${firstPoint.meta.course_name}`;
    document.getElementById('flightDate').textContent = firstPoint.meta.flight_date || '-';
}

function updateMap(points) {
    // Extract lat/lon
    const latlngs = points.map(p => [p.position.lat_deg, p.position.lon_deg]);

    if (polyline) map.removeLayer(polyline);

    polyline = L.polyline(latlngs, { color: 'blue' }).addTo(map);
    map.fitBounds(polyline.getBounds());
}

function updateCharts(points) {
    // We can decimate data if too large for chart js performance
    const step = Math.ceil(points.length / 500); // Max 500 points

    const labels = [];
    const altData = [];
    const speedData = [];

    // Start time relative
    const t0 = points[0].timestamp;

    for (let i = 0; i < points.length; i += step) {
        const p = points[i];
        labels.push(Math.round(p.timestamp - t0) + 's');
        altData.push(p.position.alt_msl_ft);
        speedData.push(p.speeds.ias_kts);
    }

    altChart.data.labels = labels;
    altChart.data.datasets[0].data = altData;
    altChart.update();

    speedChart.data.labels = labels;
    speedChart.data.datasets[0].data = speedData;
    speedChart.update();
}

function updateGrading(points) {
    // Dummy Logic for now - randomly assign Pass/Fail based on rudimentary checks
    // In real app, this would analyze points vs criteria

    const items = [
        { name: "Hovering", pass: true },
        { name: "Normal Approach", pass: false },
        { name: "Steep Approach", pass: true },
        { name: "Autorotation", pass: true },
        { name: "Slope Landing", pass: false }
    ];

    const container = document.getElementById('acsList');
    container.innerHTML = '';

    items.forEach(item => {
        const div = document.createElement('div');
        div.className = 'acs-item';

        const statusClass = item.pass ? 'status-pass' : 'status-fail';
        const statusText = item.pass ? 'PASS' : 'FAIL';
        const icon = item.pass ? 'check-circle' : 'x-circle';

        div.innerHTML = `
            <span>${item.name}</span>
            <span class="status-badge ${statusClass}">
                <i class="fas fa-${icon}"></i> ${statusText}
            </span>
        `;
        container.appendChild(div);
    });
}
