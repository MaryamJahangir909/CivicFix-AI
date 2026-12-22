
const complaintForm = document.getElementById("complaintForm");
const resultBox = document.getElementById("result");
const trackingResult = document.getElementById("trackingResult");

function showMessage(target, style, title, lines = []) {
    const box = document.createElement("div");
    box.className = "alert alert-" + style;
    const heading = document.createElement("strong");
    heading.textContent = title;
    box.append(heading);
    for (const text of lines) {
        const line = document.createElement("p");
        line.textContent = text;
        box.append(line);
    }
    target.replaceChildren(box);
}

complaintForm.addEventListener("submit", async function (event) {
    event.preventDefault();

    const submitButton = complaintForm.querySelector("button[type='submit']");
    const originalLabel = submitButton.textContent.trim();
    submitButton.disabled = true;
    submitButton.textContent = "Submitting...";

    const complaintData = {
        complaint_type: document.getElementById("complaint_type").value.trim(),
        descriptor: document.getElementById("descriptor").value.trim(),
        location_type: document.getElementById("location_type").value.trim(),
        borough: document.getElementById("borough").value.trim(),
        description: document.getElementById("description").value.trim()
    };

    try {
        const response = await fetch("/api/complaints", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(complaintData)
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Complaint submission failed.");
        }

        const prediction = data.prediction;

        showMessage(resultBox, "success", "Complaint submitted successfully!", [
            "Reference: " + data.reference_number,
            "Status: " + data.status,
            "AI recommendation: " + (prediction.recommended_agency || "Pending human review"),
            prediction.message,
            "Save your reference number to track your complaint."
        ]);
        complaintForm.reset();
    } catch (error) {
        showMessage(resultBox, "danger", error.message);
    } finally {
        submitButton.disabled = false;
        submitButton.textContent = originalLabel;
    }
});

document.getElementById("trackButton").addEventListener("click", async function () {
    const reference = document.getElementById("referenceInput").value.trim();

    if (!reference) {
        showMessage(trackingResult, "warning", "Enter a reference number.");
        return;
    }
    trackingResult.textContent = "Checking complaint...";
    try {
        const response = await fetch(
            `/api/complaints/track/${encodeURIComponent(reference)}`
        );

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Complaint not found.");
        }

        showMessage(trackingResult, "info", "Complaint details", [
            "Reference: " + data.reference_number,
            "Type: " + data.complaint_type,
            "Status: " + data.status,
            "Initial recommendation: " + (data.prediction?.recommended_agency || "Human review required"),
            "Submitted · " + new Date(data.created_at).toLocaleString(),
            ...(data.status_history || []).map(change =>
                change.status.replaceAll("_", " ") +
                (change.changed_at ? " · " + new Date(change.changed_at).toLocaleString() : "")
            )
        ]);
    } catch (error) {
        showMessage(trackingResult, "danger", error.message);
    }
});
