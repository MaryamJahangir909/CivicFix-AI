
let agencyChartInstance = null;
let statusChartInstance = null;
let boroughChartInstance = null;
let categoryChartInstance = null;
const totalComplaints = document.getElementById("totalComplaints");
const humanReviewCount = document.getElementById("humanReviewCount");
const activeComplaints = document.getElementById("activeComplaints");
const resolvedComplaints = document.getElementById("resolvedComplaints");
const agencyWorkload = document.getElementById("agencyWorkload");
const statusSummary = document.getElementById("statusSummary");
const complaintsTable = document.getElementById("complaintsTable");


async function loadDashboard() {
    try {
        const response = await fetch("/api/admin/dashboard");
        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Unable to load dashboard.");
        }

        totalComplaints.textContent = data.total_complaints;
        humanReviewCount.textContent = data.human_review_count;

        const activeCount =
            (data.complaints_by_status.under_review || 0) +
            (data.complaints_by_status.in_progress || 0);

        activeComplaints.textContent = activeCount;
        resolvedComplaints.textContent =
    data.complaints_by_status.resolved || 0;

        // Agency workload
        agencyWorkload.replaceChildren();

        const agencies = data.complaints_by_predicted_agency;

        if (Object.keys(agencies).length === 0) {
            agencyWorkload.textContent = "No agency recommendations yet.";
        } else {
            Object.entries(agencies).forEach(([agency, count]) => {
                const row = document.createElement("p");
                row.className = "d-flex justify-content-between border-bottom pb-2";

                const name = document.createElement("strong");
                name.textContent = agency;

                const value = document.createElement("span");
                value.textContent = count;

                row.append(name, value);
                agencyWorkload.appendChild(row);
            });
        }

        // Complaint status summary
        statusSummary.replaceChildren();

        const statuses = data.complaints_by_status;

        if (Object.keys(statuses).length === 0) {
            statusSummary.textContent = "No complaint status data yet.";
        } else {
            Object.entries(statuses).forEach(([status, count]) => {
                const row = document.createElement("p");
                row.className = "d-flex justify-content-between border-bottom pb-2";

                const name = document.createElement("strong");
                name.textContent = status.replaceAll("_", " ").toUpperCase();

                const value = document.createElement("span");
                value.textContent = count;

                row.append(name, value);
                statusSummary.appendChild(row);
            });
        }

    } catch (error) {
        agencyWorkload.textContent = error.message;
        statusSummary.textContent = "Dashboard data unavailable.";
    }
}


// Load complaints table
async function loadComplaints() {
    try {
        const response = await fetch("/api/admin/complaints");
        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Unable to load complaints.");
        }

        complaintsTable.replaceChildren();

        if (!data.complaints || data.complaints.length === 0) {
            const row = document.createElement("tr");
            const cell = document.createElement("td");

            cell.colSpan = 6;
            cell.className = "text-center";
            cell.textContent = "No complaints submitted yet.";

            row.appendChild(cell);
            complaintsTable.appendChild(row);
            return;
        }

        data.complaints.forEach((complaint) => {
            const row = document.createElement("tr");

            const values = [
                complaint.id,
                complaint.reference_number,
                complaint.complaint_type,
                complaint.prediction?.recommended_agency || "Human Review",
                complaint.status
            ];

            values.forEach((value) => {
                const cell = document.createElement("td");
                cell.textContent = value;
                row.appendChild(cell);
            });

const actionCell = document.createElement("td");

// Agency assignment button
const assignButton = document.createElement("button");
assignButton.textContent = "Assign";
assignButton.className = "btn btn-sm btn-outline-primary mb-2";

assignButton.addEventListener("click", () => {
    assignAgency(complaint.id);
});

// Status dropdown
const statusSelect = document.createElement("select");
statusSelect.className = "form-select form-select-sm";

const statuses = [
    "submitted",
    "under_review",
    "in_progress",
    "resolved",
    "rejected"
];

statuses.forEach((status) => {
    const option = document.createElement("option");
    option.value = status;
    option.textContent = status.replaceAll("_", " ").toUpperCase();

    if (status === complaint.status) {
        option.selected = true;
    }

    statusSelect.appendChild(option);
});

// Update status button
const updateButton = document.createElement("button");
updateButton.textContent = "Update";
updateButton.className = "btn btn-sm btn-success mt-2";

updateButton.addEventListener("click", () => {
    updateComplaintStatus(complaint.id, statusSelect.value);
});

// View History button
const historyButton = document.createElement("button");
historyButton.textContent = "View History";
historyButton.className = "btn btn-sm btn-outline-dark mt-2";

historyButton.addEventListener("click", () => {
    viewComplaintHistory(complaint.id);
});

actionCell.append(
    assignButton,
    statusSelect,
    updateButton,
    historyButton
);

row.appendChild(actionCell);
            complaintsTable.appendChild(row);
        });

    } catch (error) {
        complaintsTable.replaceChildren();

        const row = document.createElement("tr");
        const cell = document.createElement("td");

        cell.colSpan = 6;
        cell.className = "text-danger text-center";
        cell.textContent = error.message;

        row.appendChild(cell);
        complaintsTable.appendChild(row);
    }
}


// Manually assign an agency
async function assignAgency(complaintId) {
    const agency = prompt(
        "Enter an agency code. This removes team access. Use Departments to route to local staff."
    );

    if (!agency || !agency.trim()) {
        return;
    }

    try {
        const response = await fetch(
            `/api/admin/complaints/${complaintId}/assign`,
            {
                method: "PATCH",
                headers: {
                    "X-CSRF-Token": document.querySelector('input[name="csrf"]').value,
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    agency: agency.trim().toUpperCase()
                })
            }
        );

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Assignment failed.");
        }

        alert("Agency assigned successfully.");

        await loadDashboard();
        await loadComplaints();

    } catch (error) {
        alert(error.message);
    }
}

async function updateComplaintStatus(complaintId, newStatus) {
    try {
        const response = await fetch(
            `/api/admin/complaints/${complaintId}/status`,
            {
                method: "PATCH",
                headers: {
                    "X-CSRF-Token": document.querySelector('input[name="csrf"]').value,
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    status: newStatus
                })
            }
        );

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Status update failed.");
        }

        alert("Complaint status updated successfully!");

        await loadDashboard();
        await loadComplaints();

    } catch (error) {
        alert(error.message);
    }
}


async function viewComplaintHistory(complaintId) {
    const modalElement = document.getElementById("historyModal");
    const modal = bootstrap.Modal.getOrCreateInstance(modalElement);

    const referenceElement = document.getElementById("historyReference");
    const currentStatusElement = document.getElementById("historyCurrentStatus");
    const timeline = document.getElementById("statusTimeline");
    const assignments = document.getElementById("assignmentHistory");

    referenceElement.textContent = "Loading...";
    currentStatusElement.textContent = "Loading...";
    timeline.textContent = "Loading status history...";
    assignments.textContent = "Loading assignments...";

    modal.show();

    try {
        const response = await fetch(
            `/api/admin/complaints/${complaintId}/history`
        );

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Unable to load history.");
        }

        referenceElement.textContent = data.reference_number;

        currentStatusElement.textContent =
            data.current_status.replaceAll("_", " ").toUpperCase();

        // Status timeline
        timeline.replaceChildren();

        if (!data.status_history.length) {
            timeline.textContent = "No status changes recorded.";
        } else {
            data.status_history.forEach((item) => {
                const card = document.createElement("div");
                card.className = "border-start border-3 ps-3 pb-4 mb-3";

                const heading = document.createElement("h6");
                heading.textContent =
                    `${(item.old_status || "Unknown").replaceAll("_", " ").toUpperCase()} → ` +
                    `${item.new_status.replaceAll("_", " ").toUpperCase()}`;

                const date = document.createElement("small");
                date.className = "text-muted d-block mb-2";
                date.textContent = new Date(item.changed_at).toLocaleString() +
                    " · " + (item.changed_by || "Actor not recorded");

                const note = document.createElement("p");
                note.className = "mb-0";
                note.textContent = item.note || "No additional note.";

                card.append(heading, date, note);
                timeline.appendChild(card);
            });
        }

        // Agency assignment history
        assignments.replaceChildren();

        if (!data.assignments.length) {
            assignments.textContent = "No agency assignments recorded.";
        } else {
            data.assignments.forEach((item) => {
                const card = document.createElement("div");
                card.className = "border rounded p-3 mb-2";

                const agency = document.createElement("h6");
                agency.textContent = item.agency + (item.assigned_to ? " → " + item.assigned_to : "");

                const date = document.createElement("small");
                date.className = "text-muted";
                date.textContent =
                    new Date(item.assigned_at).toLocaleString() +
                    " · " + (item.assigned_by || "Actor not recorded");

                card.append(agency, date);
                assignments.appendChild(card);
            });
        }

    } catch (error) {
        timeline.textContent = error.message;
        assignments.textContent = "Unable to load assignment history.";
    }
}

async function loadAnalytics() {
    try {
        const response = await fetch("/api/admin/complaints");
        const data = await response.json();

        const complaints = data.complaints;

        const agencyCounts = {};
        const statusCounts = {};
        const boroughCounts = {};
        const categoryCounts = {};

        complaints.forEach(complaint => {
            const agency = complaint.prediction?.recommended_agency;
            const status = complaint.status || "Unknown";
            const borough = complaint.borough || "Unknown";
            const category = complaint.complaint_type || "Unknown";

            if (agency) {
                agencyCounts[agency] = (agencyCounts[agency] || 0) + 1;
            }

            statusCounts[status] = (statusCounts[status] || 0) + 1;
            boroughCounts[borough] = (boroughCounts[borough] || 0) + 1;
            categoryCounts[category] = (categoryCounts[category] || 0) + 1;
        });

// 1. Agency Workload Chart
const agencyCanvas = document.getElementById("agencyChart");

if (agencyChartInstance) {
    agencyChartInstance.destroy();
}

agencyChartInstance = new Chart(agencyCanvas, {
    type: "bar",
    data: {
        labels: Object.keys(agencyCounts),
        datasets: [{
            label: "Complaints",
            data: Object.values(agencyCounts),
            backgroundColor: "#4e79d9",
            borderRadius: 6
        }]
    },
    options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
            legend: {
                display: false
            }
        },
        scales: {
            y: {
                beginAtZero: true,
                ticks: {
                    precision: 0
                }
            }
        }
    }
});

// 2. Complaint Status Chart
const statusCanvas = document.getElementById("statusChart");

if (statusChartInstance) {
    statusChartInstance.destroy();
}

statusChartInstance = new Chart(statusCanvas, {
    type: "doughnut",
    data: {
        labels: Object.keys(statusCounts),
        datasets: [{
            label: "Complaints",
            data: Object.values(statusCounts),
            backgroundColor: [
                "#4e79d9",
                "#f5a623",
                "#38a169",
                "#e05252",
                "#8b5cf6"
            ]
        }]
    },
    options: {
        responsive: true,
        maintainAspectRatio: false
    }
});

// 3. Complaints by Borough Chart
const boroughCanvas = document.getElementById("boroughChart");

if (boroughChartInstance) {
    boroughChartInstance.destroy();
}

boroughChartInstance = new Chart(boroughCanvas, {
    type: "bar",
    data: {
        labels: Object.keys(boroughCounts),
        datasets: [{
            label: "Complaints",
            data: Object.values(boroughCounts),
            backgroundColor: "#38a169",
            borderRadius: 6
        }]
    },
    options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
            legend: {
                display: false
            }
        },
        scales: {
            y: {
                beginAtZero: true,
                ticks: {
                    precision: 0
                }
            }
        }
    }
});

// 4. Top Complaint Categories Chart
const categoryCanvas = document.getElementById("categoryChart");

if (categoryChartInstance) {
    categoryChartInstance.destroy();
}

const sortedCategories = Object.entries(categoryCounts)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 10);

categoryChartInstance = new Chart(categoryCanvas, {
    type: "bar",
    data: {
        labels: sortedCategories.map(item => item[0]),
        datasets: [{
            label: "Complaints",
            data: sortedCategories.map(item => item[1]),
            backgroundColor: "#8b5cf6",
            borderRadius: 6
        }]
    },
    options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
            legend: {
                display: false
            }
        },
        scales: {
            x: {
                beginAtZero: true,
                ticks: {
                    precision: 0
                }
            }
        }
    }
});

    } catch (error) {
        console.error("Analytics loading error:", error);
    }
}

// Initialize dashboard
loadDashboard();
loadComplaints();
loadAnalytics();
