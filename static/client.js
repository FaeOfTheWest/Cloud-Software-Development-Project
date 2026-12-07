
// Store the current student's simulation information
let studentId = null;
let scenarioId = null;
let attemptId = null;
let currentQuestionId = null;

// Send requests to the Flask API
async function apiRequest(url, method = "GET", body = null) {
    const options = {
        method: method,
        headers: {
            "Content-Type": "application/json"
        }
    };

    if (body !== null) {
        options.body = JSON.stringify(body);
    }

    const response = await fetch(url, options);
    const data = await response.json();

    if (!response.ok) {
        const error = new Error(
            data.error_message || "Request failed."
        );
        error.status = response.status;
        throw error;
    }

    return data;
}

// Display one section at a time
function showSection(sectionId) {
    document.querySelectorAll("main section").forEach(section => {
        section.hidden = section.id !== sectionId;
    });

    showMessage("");
}

// Display error messages
function showMessage(message) {
    document.getElementById("message").textContent = message;
}

// Handle student login
document.getElementById("login-form").addEventListener(
    "submit",
    async function (event) {
        event.preventDefault();

        const username = document.getElementById("username").value;
        const password = document.getElementById("password").value;
        const button = this.querySelector("button");

        button.disabled = true;
        showMessage("");

        try {
            const data = await apiRequest("/v1/login/", "POST", {
                username: username,
                password: password
            });

            studentId = data.student_id;

            await loadScenarios();
            document.getElementById("password").value = "";
        } catch (error) {
            showMessage(error.message);
        } finally {
            button.disabled = false;
        }
    }
);

// Load the student's assigned scenarios
async function loadScenarios() {
    const student = await apiRequest(
        `/v1/students/${studentId}`
    );

    document.getElementById("student-name").textContent =
        `Welcome, ${student.fname} ${student.lname}!`;

    const assigned = await apiRequest(
        `/v1/students/${studentId}/scenarios/`
    );

    const list = document.getElementById("scenario-list");
    list.replaceChildren();

    if (assigned.array.length === 0) {
        list.textContent = "No scenarios assigned.";
    }

    for (const id of assigned.array) {
        const scenario = await apiRequest(
            `/v1/students/${studentId}/scenarios/${id}`
        );

        const button = document.createElement("button");
        button.textContent = scenario.name;

        button.addEventListener("click", async function () {
            button.disabled = true;

            try {
                await loadBriefing(id);
            } catch (error) {
                showMessage(error.message);
            } finally {
                button.disabled = false;
            }
        });

        list.appendChild(button);
    }

    showSection("scenario-section");
}

// Load the selected scenario's briefing
async function loadBriefing(id) {
    const briefing = await apiRequest(
        `/v1/scenarios/${id}/briefing/`
    );

    scenarioId = id;
    attemptId = null;
    currentQuestionId = null;

    const content = document.getElementById("briefing-content");
    content.replaceChildren();

    const fields = [
        ["Character", briefing.character_name],
        ["Role", briefing.character_role],
        ["Role Description", briefing.role_description],
        ["Company Information", briefing.company_info]
    ];

    for (const [label, value] of fields) {
        const paragraph = document.createElement("p");
        const heading = document.createElement("strong");

        heading.textContent = label + ": ";
        paragraph.appendChild(heading);
        paragraph.append(value || "Not available");

        content.appendChild(paragraph);
    }

    showSection("briefing-section");
}

// Start a new simulation
document.getElementById("start-button").addEventListener(
    "click",
    async function () {
        this.disabled = true;
        showMessage("");

        try {
            const data = await apiRequest(
                "/v1/questions/next/",
                "POST",
                {
                    student_id: studentId,
                    scenario_id: scenarioId
                }
            );

            await displayQuestion(data);
        } catch (error) {
            showMessage(error.message);
        } finally {
            this.disabled = false;
        }
    }
);

// Display a question and its answer choices
async function displayQuestion(data) {
    attemptId = data.attempt_id;

    if (data.finished) {
        await loadResults();
        return;
    }

    currentQuestionId = data.question_id;

    document.getElementById("question-text").textContent =
        data.question_text;

    const list = document.getElementById("answer-list");
    list.replaceChildren();

    for (const answer of data.array) {
        const button = document.createElement("button");

        button.textContent = answer.answer_text;

        button.addEventListener("click", function () {
            submitAnswer(answer.answer_id);
        });

        list.appendChild(button);
    }

    showSection("question-section");
}

// Submit the selected answer
async function submitAnswer(answerId) {
    const buttons = document.querySelectorAll("#answer-list button");

    buttons.forEach(button => {
        button.disabled = true;
    });

    showMessage("");

    try {
        const data = await apiRequest(
            "/v1/questions/next/",
            "POST",
            {
                student_id: studentId,
                scenario_id: scenarioId,
                attempt_id: attemptId,
                current_question_id: currentQuestionId,
                answer_id: answerId
            }
        );

        await displayQuestion(data);
    } catch (error) {
        showMessage(error.message);

        buttons.forEach(button => {
            button.disabled = false;
        });
    }
}


// Display the self-rating form
async function loadResults() {
    showSection("results-section");

    const form = document.getElementById("rating-form");
    form.reset();
    form.hidden = false;

    document.getElementById("results-content").replaceChildren();
}

// Submit the self-rating and retrieve the results
document.getElementById("rating-form").addEventListener(
    "submit",
    async function (event) {
        event.preventDefault();

        const rating = Number(
            document.getElementById("self-rating").value
        );

        const button = this.querySelector("button");
        const content = document.getElementById("results-content");
        const backButton = document.getElementById("back-button");

        button.disabled = true;
        backButton.disabled = true;
        showMessage("");

        try {
            await apiRequest("/v1/self-rating/", "POST", {
                student_id: studentId,
                scenario_id: scenarioId,
                attempt_id: attemptId,
                self_rating: rating
            });

            const data = await apiRequest(
                `/v1/results/${scenarioId}`,
                "POST",
                {
                    student_id: studentId,
                    attempt_id: attemptId
                }
            );

            content.replaceChildren();

            const heading = document.createElement("h3");
            heading.textContent = "Your Simulation Results";
            content.appendChild(heading);

            const image = document.createElement("img");
            image.src = "data:image/png;base64," + data.graphic;
            image.alt = "Assessment score and self-rating chart";

            content.appendChild(image);

            this.hidden = true;

        } catch (error) {
            showMessage(error.message);
        } finally {
            button.disabled = false;
            backButton.disabled = false;
        }
    }
);


// Return to the assigned scenarios
document.getElementById("back-button").addEventListener(
    "click",
    async function () {
        this.disabled = true;

        try {
            await loadScenarios();
        } catch (error) {
            showMessage(error.message);
        } finally {
            this.disabled = false;
        }
    }
);
