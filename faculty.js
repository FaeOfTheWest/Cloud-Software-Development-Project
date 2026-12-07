
// Send requests to the Faculty API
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
        throw new Error(data.error_message || "Request failed.");
    }

    return data;
}

// Get text from a form field
function getValue(id) {
    return document.getElementById(id).value.trim();
}

// Get a number from a form field
function getNumber(id) {
    const value = getValue(id);
    return value === "" ? null : Number(value);
}

// Display a success or error message
function showMessage(id, message, success) {
    const element = document.getElementById(id);

    element.textContent = message;
    element.className = success ? "success" : "error";
}

// Handle form submissions
function handleForm(formId, messageId, action) {
    const form = document.getElementById(formId);

    form.addEventListener("submit", async function (event) {
        event.preventDefault();

        const button = form.querySelector("button");
        button.disabled = true;

        showMessage(messageId, "", true);

        try {
            await action();
        } catch (error) {
            showMessage(messageId, error.message, false);
        } finally {
            button.disabled = false;
        }
    });
}

// Create a scenario
handleForm("scenario-form", "scenario-message", async function () {
    const data = await apiRequest(
        "/private/v1/scenarios/",
        "POST",
        {
            faculty_id: getNumber("faculty-id"),
            name: getValue("scenario-name"),
            description: getValue("scenario-description")
        }
    );

    showMessage(
        "scenario-message",
        `Scenario created! Scenario ID: ${data.scenario_id}`,
        true
    );
});

// Create a character
handleForm("character-form", "character-message", async function () {
    const data = await apiRequest(
        "/private/v1/characters/",
        "POST",
        {
            scenario_id: getNumber("character-scenario-id"),
            name: getValue("character-name"),
            role: getValue("character-role"),
            role_description: getValue("character-description")
        }
    );

    showMessage(
        "character-message",
        `Character created! Character ID: ${data.character_id}`,
        true
    );
});

// Create a question
handleForm("question-form", "question-message", async function () {
    const data = await apiRequest(
        "/private/v1/questions/",
        "POST",
        {
            scenario_id: getNumber("question-scenario-id"),
            character_id: getNumber("question-character-id"),
            text: getValue("question-text"),
            next_question_id: getNumber("next-question-id")
        }
    );

    showMessage(
        "question-message",
        `Question created! Question ID: ${data.question_id}`,
        true
    );
});

// Create an answer choice
handleForm("answer-form", "answer-message", async function () {
    const data = await apiRequest(
        "/private/v1/answers/",
        "POST",
        {
            question_id: getNumber("answer-question-id"),
            answer_text: getValue("answer-text")
        }
    );

    showMessage(
        "answer-message",
        `Answer created! Answer ID: ${data.answer_id}`,
        true
    );
});

// Create a scenario briefing
handleForm("briefing-form", "briefing-message", async function () {
    const data = await apiRequest(
        "/private/v1/briefings/",
        "POST",
        {
            scenario_id: getNumber("briefing-scenario-id"),
            character_id: getNumber("briefing-character-id"),
            role_description: getValue("briefing-role-description"),
            company_info: getValue("company-info"),
            first_question_id: getNumber("first-question-id")
        }
    );

    showMessage(
        "briefing-message",
        `Briefing created for Scenario ID: ${data.scenario_id}`,
        true
    );
});

// Assign a scenario to a student
handleForm("assignment-form", "assignment-message", async function () {
    const data = await apiRequest(
        "/private/v1/assignments/",
        "POST",
        {
            student_id: getNumber("assignment-student-id"),
            scenario_id: getNumber("assignment-scenario-id"),
            due_date: getValue("due-date") || null,
            attempts_allowed: getNumber("attempts-allowed")
        }
    );

    showMessage(
        "assignment-message",
        `Scenario assigned! Assignment ID: ${data.assignment_id}`,
        true
    );
});

// View a student's saved responses
handleForm("responses-form", "responses-message", async function () {
    const attemptId = getNumber("response-attempt-id");
    const list = document.getElementById("responses-list");

    list.replaceChildren();

    const data = await apiRequest(
        `/private/v1/attempts/${attemptId}/responses/`
    );

    if (data.array.length === 0) {
        showMessage(
            "responses-message",
            "No responses found for this attempt.",
            true
        );
        return;
    }

    for (const response of data.array) {
        const paragraph = document.createElement("p");

        paragraph.textContent =
            `Question ${response.question_id}: ${response.answer_text}`;

        list.appendChild(paragraph);
    }

    showMessage(
        "responses-message",
        `${data.array.length} response(s) retrieved.`,
        true
    );
});
