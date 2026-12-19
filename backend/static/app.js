
const complaintForm = document.getElementById("complaintForm");
const resultBox = document.getElementById("result");
const trackingResult = document.getElementById("trackingResult");

complaintForm.addEventListener("submit", async function (event) {
    event.preventDefault();

    const submitButton = complaintForm.querySelector("button[type='submit']");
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

        resultBox.innerHTML = `
            <div class="alert alert-success">
                <h5>Complaint submitted successfully!</h5>
                <p><strong>Reference:</strong> ${data.reference_number}</p>
                <p><strong>Status:</strong> ${data.status}</p>
                <p><strong>AI recommendation:</strong>
                    ${prediction.recommended_agency || "Pending human review"}
                </p>
                <p>${prediction.message}</p>
                <p class="mb-0">Save your reference number to track your complaint.</p>
            </div>
        `;

        complaintForm.reset();

    } catch (error) {
        resultBox.innerHTML = `
            <div class="alert alert-danger">${error.message}</div>
        `;
    } finally {
        submitButton.disabled = false;
        submitButton.textContent = "Submit Complaint";
    }
});


document.getElementById("trackButton").addEventListener("click", async function () {
    const reference = document.getElementById("referenceInput").value.trim();

    if (!reference) {
        trackingResult.innerHTML =
            '<div class="alert alert-warning">Enter a reference number.</div>';
        return;
    }

    trackingResult.innerHTML = "Checking complaint...";

    try {
        const response = await fetch(
            `/api/complaints/track/${encodeURIComponent(reference)}`
        );

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Complaint not found.");
        }

        trackingResult.innerHTML = `
            <div class="alert alert-info">
                <h6>Complaint Details</h6>
                <p><strong>Reference:</strong> ${data.reference_number}</p>
                <p><strong>Type:</strong> ${data.complaint_type}</p>
                <p><strong>Status:</strong> ${data.status}</p>
                <p><strong>Recommended Agency:</strong>
                    ${data.prediction?.recommended_agency || "Human review required"}
                </p>
            </div>
        `;

    } catch (error) {
        trackingResult.innerHTML = `
            <div class="alert alert-danger">${error.message}</div>
        `;
    }
});
