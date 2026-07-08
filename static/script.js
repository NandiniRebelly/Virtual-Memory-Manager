// ------------------------------
// Auth guard
// ------------------------------
const token = localStorage.getItem("vmm_token");

if (!token) {
    window.location.href = "/login";
}

document.getElementById("usernameLabel").textContent =
    localStorage.getItem("vmm_username") || "—";

document.getElementById("logoutBtn").addEventListener("click", () => {
    localStorage.removeItem("vmm_token");
    localStorage.removeItem("vmm_username");
    window.location.href = "/login";
});

async function authFetch(url, options = {}) {
    const headers = Object.assign({}, options.headers, {
        "Authorization": "Bearer " + token
    });

    const res = await fetch(url, Object.assign({}, options, { headers }));

    if (res.status === 401) {
        localStorage.removeItem("vmm_token");
        localStorage.removeItem("vmm_username");
        window.location.href = "/login";
        throw new Error("Unauthorized");
    }

    return res;
}

// ------------------------------
// Chart setup
// ------------------------------
const chartTextColor = "#8b98b8";
const chartGridColor = "rgba(139, 152, 184, 0.12)";

let faultLabels = [];
let faultData = [];

const faultChart = new Chart(document.getElementById("faultChart").getContext("2d"), {
    type: "line",
    data: {
        labels: faultLabels,
        datasets: [{
            label: "Page Faults",
            data: faultData,
            borderColor: "#f5a524",
            backgroundColor: "rgba(245,165,36,0.12)",
            borderWidth: 2,
            tension: 0.3,
            fill: true,
            pointRadius: 3
        }]
    },
    options: {
        responsive: true,
        plugins: { legend: { labels: { color: chartTextColor } } },
        scales: {
            x: { ticks: { color: chartTextColor }, grid: { color: chartGridColor } },
            y: { ticks: { color: chartTextColor }, grid: { color: chartGridColor }, beginAtZero: true }
        }
    }
});

const statusChart = new Chart(document.getElementById("statusChart").getContext("2d"), {
    type: "doughnut",
    data: {
        labels: ["TLB Hits", "Memory Hits", "Page Faults"],
        datasets: [{
            data: [0, 0, 0],
            backgroundColor: ["#34d399", "#22d3ee", "#f5a524"],
            borderColor: "#10182c",
            borderWidth: 2
        }]
    },
    options: {
        responsive: true,
        plugins: { legend: { position: "bottom", labels: { color: chartTextColor } } }
    }
});

const topPagesChart = new Chart(document.getElementById("topPagesChart").getContext("2d"), {
    type: "bar",
    data: {
        labels: [],
        datasets: [{
            label: "Accesses",
            data: [],
            backgroundColor: "#a78bfa",
            borderRadius: 6
        }]
    },
    options: {
        responsive: true,
        plugins: { legend: { display: false } },
        scales: {
            x: { ticks: { color: chartTextColor }, grid: { display: false } },
            y: { ticks: { color: chartTextColor }, grid: { color: chartGridColor }, beginAtZero: true }
        }
    }
});

const compareChart = new Chart(document.getElementById("compareChart").getContext("2d"), {
    type: "bar",
    data: {
        labels: ["FIFO", "LRU", "MRU", "AI"],
        datasets: [{
            label: "Page Faults",
            data: [0, 0, 0, 0],
            backgroundColor: ["#22d3ee", "#34d399", "#fb7185", "#a78bfa"],
            borderRadius: 6
        }]
    },
    options: {
        responsive: true,
        plugins: { legend: { display: false } },
        scales: {
            x: { ticks: { color: chartTextColor }, grid: { display: false } },
            y: { ticks: { color: chartTextColor }, grid: { color: chartGridColor }, beginAtZero: true }
        }
    }
});

// ------------------------------
// Memory / TLB rendering
// ------------------------------
function renderFrames(memory) {
    const div = document.getElementById("frames");
    div.innerHTML = "";

    if (memory.length === 0) {
        div.innerHTML = '<p class="empty-note">No pages loaded yet.</p>';
        return;
    }

    memory.forEach((page, i) => {
        div.innerHTML += `
        <div class="frame frame-mem">
            <span>Page ${page}</span>
            <span class="addr">0x${i.toString(16).padStart(2, "0").toUpperCase()}</span>
        </div>`;
    });
}

function renderTLB(tlb) {
    const div = document.getElementById("tlb");
    div.innerHTML = "";

    if (tlb.length === 0) {
        div.innerHTML = '<p class="empty-note">TLB is empty.</p>';
        return;
    }

    tlb.forEach((page, i) => {
        div.innerHTML += `
        <div class="frame frame-tlb">
            <span>Page ${page}</span>
            <span class="addr">slot ${i}</span>
        </div>`;
    });
}

// ------------------------------
// History
// ------------------------------
async function loadHistory(filters = {}) {
    const params = new URLSearchParams();
    if (filters.page) params.append("page", filters.page);
    if (filters.algorithm) params.append("algorithm", filters.algorithm);
    if (filters.status) params.append("status", filters.status);

    const query = params.toString();
    const url = query ? `/history?${query}` : "/history";

    const res = await authFetch(url);
    const data = await res.json();

    const div = document.getElementById("history");
    div.innerHTML = "";

    if (data.length === 0) {
        div.innerHTML = '<p class="empty-note">No history yet — access a page above to get started.</p>';
        return;
    }

    data.forEach(item => {
        const statusClass = item.status === "PAGE FAULT" ? "hist-status-fault" : "hist-status-hit";
        const thrashClass = item.thrashing === "YES" ? "hist-thrash-yes" : "hist-thrash-no";

        div.innerHTML += `
        <div class="history-item">
            <span class="hist-page">P${item.page}</span>
            <span class="hist-algo">${item.algorithm}</span>
            <span class="${statusClass}">${item.status}</span>
            <span>Faults: ${item.page_faults}</span>
            <span class="${thrashClass}">Thrash: ${item.thrashing}</span>
            <span class="hist-time">${item.timestamp}</span>
        </div>`;
    });
}

function applyFilters() {
    loadHistory({
        page: document.getElementById("filterPage").value,
        algorithm: document.getElementById("filterAlgo").value,
        status: document.getElementById("filterStatus").value
    });
}

function resetFilters() {
    document.getElementById("filterPage").value = "";
    document.getElementById("filterAlgo").value = "";
    document.getElementById("filterStatus").value = "";
    loadHistory();
}

async function clearHistory() {
    if (!confirm("This permanently deletes your access history. Continue?")) return;

    await authFetch("/history/clear", { method: "POST" });
    loadHistory();
    loadAnalytics();
}

// ------------------------------
// Export (auth via header, downloaded as a blob)
// ------------------------------
async function exportFile(kind) {
    const res = await authFetch(`/export/${kind}`);

    if (!res.ok) {
        alert("Export failed. Please try again.");
        return;
    }

    const blob = await res.blob();
    const url = URL.createObjectURL(blob);

    const a = document.createElement("a");
    a.href = url;
    a.download = kind === "csv" ? "page_history.csv" : "page_history.pdf";
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
}

// ------------------------------
// Analytics + dashboard cards + charts
// ------------------------------
async function loadAnalytics() {
    const res = await authFetch("/analytics");
    const data = await res.json();

    document.getElementById("cardTotal").textContent = data.total_requests;
    document.getElementById("cardTlb").textContent = data.tlb_hits;
    document.getElementById("cardMemory").textContent = data.memory_hits;
    document.getElementById("cardFaults").textContent = data.page_faults;
    document.getElementById("cardThrashing").textContent = data.thrashing_percentage + "%";

    statusChart.data.datasets[0].data = [data.tlb_hits, data.memory_hits, data.page_faults];
    statusChart.update();

    topPagesChart.data.labels = data.top_pages.map(p => "Page " + p[0]);
    topPagesChart.data.datasets[0].data = data.top_pages.map(p => p[1]);
    topPagesChart.update();
}

// ------------------------------
// Access simulator
// ------------------------------
async function sendPage() {
    const page = document.getElementById("pageInput").value;
    const algo = document.getElementById("algo").value;

    if (page === "") {
        alert("Enter a page number");
        return;
    }

    const res = await authFetch("/access", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ page, algo })
    });

    const data = await res.json();

    const statusClass = data.status === "PAGE FAULT" ? "status-fault" : "status-hit";
    document.getElementById("status").className = "status-line " + statusClass;
    document.getElementById("status").innerHTML =
        `Status: <b>${data.status}</b> &nbsp;|&nbsp; Algorithm: <b>${data.algorithm}</b> &nbsp;|&nbsp; Page Faults: <b>${data.page_faults}</b> &nbsp;|&nbsp; Thrashing: <b>${data.thrashing ? "YES" : "NO"}</b>`;

    renderFrames(data.memory);
    renderTLB(data.tlb);

    faultLabels.push("P" + data.page);
    faultData.push(data.page_faults);
    faultChart.update();

    loadHistory();
    loadAnalytics();
}

async function resetSimulator() {
    await authFetch("/reset", { method: "POST" });

    faultLabels = [];
    faultData = [];
    faultChart.data.labels = faultLabels;
    faultChart.data.datasets[0].data = faultData;
    faultChart.update();

    renderFrames([]);
    renderTLB([]);
    document.getElementById("status").className = "status-line";
    document.getElementById("status").textContent = "Access a page to begin.";
}

// ------------------------------
// Algorithm comparison
// ------------------------------
async function runComparison() {
    const sequence = document.getElementById("compareSequence").value;
    const frames = document.getElementById("compareFrames").value || 4;

    if (sequence.trim() === "") {
        alert("Enter a comma-separated page sequence, e.g. 1,2,3,4,1,2,5");
        return;
    }

    const res = await authFetch("/compare", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ sequence, frames })
    });

    const data = await res.json();

    if (!res.ok) {
        alert(data.error || "Comparison failed");
        return;
    }

    compareChart.data.datasets[0].data = [
        data.results.FIFO, data.results.LRU, data.results.MRU, data.results.AI
    ];
    compareChart.update();
}

// ------------------------------
// Startup
// ------------------------------
window.onload = function () {
    renderFrames([]);
    renderTLB([]);
    loadHistory();
    loadAnalytics();
};
