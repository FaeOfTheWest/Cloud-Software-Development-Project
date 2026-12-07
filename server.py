"""
server.py - Flask server for the Client App API (public routes under /v1/,
private faculty routes under /private/v1/).

Run:      python server.py
Requires: pip install flask pymysql matplotlib
Config:   environment variables DB_HOST, DB_USER, DB_PASS, DB_NAME

Every response is JSON and includes `status` and `error_message`.
On success `error_message` is an empty string.
"""
from pathlib import Path
import base64
import io
import os
import secrets

import matplotlib

# "Agg" renders charts to memory instead of opening a window.
# It must be set before pyplot is imported, because the server has no display.
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pymysql
from flask import Flask, jsonify, request
from dotenv import load_dotenv
from flask_cors import CORS
from werkzeug.exceptions import BadRequest, HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

load_dotenv(Path(__file__).with_name(".env"))
required_env = ("DB_USER", "DB_PASS", "DB_NAME")
missing_env = [name for name in required_env if not os.getenv(name)]
if missing_env:
    raise RuntimeError(
        "Copy .env.example to .env and set: " + ", ".join(missing_env)
    )
app = Flask(__name__)

cors_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "").split(",")
    if origin.strip()
]
if cors_origins:
    CORS(app, resources={r"/v1/.*": {"origins": cors_origins}})
# Accept both "/v1/students" and "/v1/students/" so clients don't get a 404
# or redirect because of a trailing slash.
app.url_map.strict_slashes = False

# MySQL returns datetime and Decimal values, which JSON can't serialize.
# This hook turns datetimes into ISO-8601 strings and Decimals into floats.
app.json.default = lambda value: (
    value.isoformat() if hasattr(value, "isoformat") else float(value)
)


# ======================================================================
# Helper functions (only two, to keep the code small)
# ======================================================================
def run_query(sql, params=(), fetch_one=False, is_write=False):
    """Run a single SQL statement and return the result.

    How it works:
      1. Opens a new MySQL connection, using the environment variables.
         autocommit=True means each statement is saved right away.
      2. Executes `sql`, filling the %s placeholders from `params`.
         Placeholders prevent SQL injection, so never build SQL with
         string formatting on user input.
      3. Returns one of:
           - the new row's id (lastrowid) if is_write=True (INSERT/UPDATE)
           - a single row (dict) or None if fetch_one=True
           - a list of rows (dicts) otherwise
      4. The `with` block closes the connection and cursor automatically.
    """
    connection = pymysql.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASS"],
        database=os.environ["DB_NAME"],
        connect_timeout=3,
        cursorclass=pymysql.cursors.DictCursor,  # rows come back as dicts
        autocommit=True,
    )
    with connection, connection.cursor() as cursor:
        cursor.execute(sql, params)
        if is_write:
            return cursor.lastrowid
        return cursor.fetchone() if fetch_one else cursor.fetchall()


def json_response(status_code=200, error_message="", **extra_fields):
    """Build the standard JSON response used by every endpoint.

    How it works:
      Puts `status` and `error_message` first, then adds any extra keyword
      arguments as more JSON fields. For example,
      json_response(student_id=5) gives
      {"status": 200, "error_message": "", "student_id": 5}.
      The status code is also used as the HTTP status code, so clients can
      check either one.
    """
    body = jsonify(
        status=status_code, error_message=error_message, **extra_fields
    )
    return body, status_code

def read_json_object():
    data = request.get_json()
    if not isinstance(data, dict):
        raise BadRequest("Request body must be a JSON object.")
    return data


@app.get("/v1/health")
def health():
    try:
        run_query("SELECT 1 FROM Students LIMIT 1", fetch_one=True)
    except pymysql.MySQLError:
        app.logger.exception("Database health check failed")
        return json_response(503, "Database unavailable or schema not loaded")

    return json_response(database="ok")

# ======================================================================
# Global error handlers
# ======================================================================
@app.errorhandler(HTTPException)
def handle_http_error(error):
    """Return Flask/Werkzeug errors (404 unknown URL, 405 wrong method, etc.)
    in our JSON format instead of the default HTML error page."""
    return json_response(error.code, error.description)


@app.errorhandler(pymysql.err.IntegrityError)
def handle_database_integrity_error(error):
    """Catch MySQL constraint violations, such as a duplicate username or
    email, or a foreign key that points to a missing row. Return 409 Conflict
    instead of letting the server crash with a 500."""
    return json_response(409, "Duplicate value or invalid reference")


# ======================================================================
# Login
# ======================================================================
@app.post("/v1/login/")
def login():
    """POST /v1/login/ - check a student's username and password.

    How it works:
      1. Reads the JSON body ({"username": ..., "password": ...}).
         silent=True returns None on bad JSON instead of raising,
         and `or {}` turns that into an empty dict.
      2. Looks up the student by username (usernames are unique).
      3. Compares the submitted password with the stored hash.
         The database never holds plain-text passwords.
      4. Returns the student_id on success, or 401 on failure. The same
         message is used for "no such user" and "wrong password", so
         attackers can't tell which usernames exist.
    """
    request_data = read_json_object()

    student_row = run_query(
        "SELECT student_id, password FROM Students WHERE username=%s",
        (request_data.get("username"),),
        fetch_one=True,
    )

    password_is_valid = student_row and check_password_hash(
        student_row["password"], request_data.get("password") or ""
    )
    if not password_is_valid:
        return json_response(401, "Invalid username or password", student_id=None)

    return json_response(student_id=student_row["student_id"])


# ======================================================================
# Students
# ======================================================================
@app.post("/v1/students/")
def create_student():
    """POST /v1/students/ - register a new student.

    How it works:
      1. Checks that fname, lname, email and password are all present.
         The password isn't in the original spec, but Students.password is
         NOT NULL, so it is required.
      2. Hashes the password, then inserts the row. If no `username` is
         given, the email is used as the username.
      3. Returns the new student_id with HTTP 201 (Created).
         A duplicate username or email is caught by
         handle_database_integrity_error, which returns 409.
    """
    request_data = read_json_object()

    required_fields = ("fname", "lname", "email")
    if not all(request_data.get(field) for field in required_fields):
        return json_response(400, "fname, lname and email are required")

    new_student_id = run_query(
        "INSERT INTO Students (fname, lname, username, password, email) "
        "VALUES (%s, %s, %s, %s, %s)",
        (
            request_data["fname"],
            request_data["lname"],
            request_data.get("username") or request_data["email"],
            generate_password_hash(request_data.get("password") or secrets.token_urlsafe(32)),
            request_data["email"],
        ),
        is_write=True,
    )
    return json_response(201, student_id=new_student_id)


@app.get("/v1/students/<int:student_id>")
def get_student(student_id):
    """GET /v1/students/<id> - return a student's name and email.

    How it works:
      Selects only fname, lname and email. The password hash is never
      selected, so it can't leak. If no row matches, returns 404. The
      row's columns are spread straight into the JSON response.
    """
    student_row = run_query(
        "SELECT fname, lname, email FROM Students WHERE student_id=%s",
        (student_id,),
        fetch_one=True,
    )
    if not student_row:
        return json_response(404, "Student not found")
    return json_response(**student_row)


@app.patch("/v1/students/<int:student_id>")
def update_student(student_id):
    """PATCH /v1/students/<id> - update any of fname, lname, email.

    How it works:
      1. Keeps only the allowed fields that were actually sent. Anything
         else (like student_id or password) is ignored, so clients can't
         change those through this endpoint.
      2. Confirms the student exists, otherwise returns 404.
      3. Builds the UPDATE with only the sent columns, for example
         "UPDATE Students SET fname=%s, email=%s WHERE student_id=%s".
         Column names come from the fixed allow-list above, never from user
         input, so building the SQL this way is safe. Values still go
         through placeholders.
    """
    request_data = read_json_object()

    allowed_fields = ("fname", "lname", "email")
    fields_to_update = {
        field: request_data[field]
        for field in allowed_fields
        if field in request_data
    }
    if not fields_to_update:
        return json_response(400, "Provide fname, lname and/or email")

    student_exists = run_query(
        "SELECT 1 AS found FROM Students WHERE student_id=%s",
        (student_id,),
        fetch_one=True,
    )
    if not student_exists:
        return json_response(404, "Student not found")

    set_clause = ", ".join(f"{column}=%s" for column in fields_to_update)
    run_query(
        f"UPDATE Students SET {set_clause} WHERE student_id=%s",
        (*fields_to_update.values(), student_id),
        is_write=True,
    )
    return json_response()


@app.get("/v1/students/<int:student_id>/scenarios/")
def list_student_scenarios(student_id):
    """GET /v1/students/<id>/scenarios/ - list the scenario ids assigned to
    a student.

    How it works:
      Reads the Assignments table (the student-to-scenario link) and
      flattens the rows into a plain list of ids, e.g. [1, 4, 7].
      A student with no assignments gets an empty list, not a 404.
    """
    assignment_rows = run_query(
        "SELECT scenario_id FROM Assignments WHERE student_id=%s",
        (student_id,),
    )
    return json_response(
        array=[row["scenario_id"] for row in assignment_rows]
    )


@app.get("/v1/students/<int:student_id>/scenarios/<int:scenario_id>")
def get_student_scenario_details(student_id, scenario_id):
    """GET /v1/students/<id>/scenarios/<scenario_id> - one assignment's
    progress, due date, best grade, and attempt ids.

    How it works:
      1. Finds the assignment for this student and scenario, joined with
         Scenarios to get the name. If none exists, the scenario was never
         assigned to this student, so return 404.
      2. Gets all attempts for the assignment, in attempt order.
      3. Finds the best (highest) score across the attempts' Results rows.
         It is None if nothing has been graded yet.
      4. `startdata` is the first attempt's start
         time, or None if the student hasn't started.
    """
    assignment_row = run_query(
        "SELECT a.assignment_id, a.status, a.due_date, s.name "
        "FROM Assignments a "
        "JOIN Scenarios s ON s.scenario_id = a.scenario_id "
        "WHERE a.student_id=%s AND a.scenario_id=%s",
        (student_id, scenario_id),
        fetch_one=True,
    )
    if not assignment_row:
        return json_response(404, "Scenario not assigned to student")

    attempt_rows = run_query(
        "SELECT attempt_id, started_at FROM Attempts "
        "WHERE assignment_id=%s ORDER BY attempt_number",
        (assignment_row["assignment_id"],),
    )

    best_score = run_query(
        "SELECT MAX(r.score) AS best_score FROM Results r "
        "JOIN Attempts t ON t.attempt_id = r.attempt_id "
        "WHERE t.assignment_id=%s",
        (assignment_row["assignment_id"],),
        fetch_one=True,
    )["best_score"]

    return json_response(
        name=assignment_row["name"],
        progress=assignment_row["status"],
        max_grade=float(best_score) if best_score is not None else None,
        duedate=assignment_row["due_date"],
        startdata=attempt_rows[0]["started_at"] if attempt_rows else None,
        array=[row["attempt_id"] for row in attempt_rows],
    )


# ======================================================================
# Scenarios
# ======================================================================
@app.get("/v1/scenarios/")
def list_scenarios():
    """GET /v1/scenarios/ - list every scenario's id and name.

    How it works:
      One SELECT on Scenarios. The `name` column is renamed to
      `scenario_name` in SQL, so each row already matches the spec.
    """
    scenario_rows = run_query(
        "SELECT scenario_id, name AS scenario_name FROM Scenarios"
    )
    return json_response(array=scenario_rows)


@app.get("/v1/scenarios/<int:scenario_id>/briefing/")
def get_scenario_briefing(scenario_id):
    """GET /v1/scenarios/<scenario_id>/briefing/ - return the landing page of
    a scenario.

    How it works:
      1. Loads the Briefing row for this scenario, joined with Characters to
         get the character's name and role. If no briefing exists, returns 404.
      2. Returns the briefing text, the character, and the company info.
         first_question_id is left out, so clients can't skip ahead in the
         scenario. The client starts the scenario with POST /v1/questions/next/.
    """
    briefing_row = run_query(
        "SELECT b.character_id, c.name AS character_name, c.role AS character_role, "
        "b.role_description, b.company_info "
        "FROM Briefing b "
        "JOIN Characters c ON c.scenario_id = b.scenario_id "
        "AND c.character_id = b.character_id "
        "WHERE b.scenario_id=%s",
        (scenario_id,),
        fetch_one=True,
    )
    if not briefing_row:
        return json_response(404, "Briefing not found")
    return json_response(**briefing_row)


# ======================================================================
# Questions
# ======================================================================
@app.post("/v1/questions/next/")
def get_next_question():
    """POST /v1/questions/next/ - save the student's answer and return the
    next question.

    Input: scenario_id, student_id, and optionally attempt_id,
           current_question_id and answer_id.

    How it works:
      STEP 1 - Check the assignment.
        Finds the Assignment for this student and scenario. If there isn't
        one, return 404.

      STEP 2 - Find or create the attempt.
        - No attempt_id sent: this is a new run. Count the existing
          attempts. If the count has reached `attempts_allowed`, return 403.
          Otherwise insert a new Attempt (number = count + 1).
        - attempt_id sent: confirm it belongs to this assignment and isn't
          already completed.

      STEP 3 - Work out which question comes next.
        - No current_question_id: the student is starting, so use
          Briefing.first_question_id.
        - current_question_id sent: check that answer_id is one of that
          question's choices, save it in Responses (overwriting any earlier
          choice for the same question), then follow that question's
          next_question_id.

      STEP 4 - Respond.
        - If there is no next question, the scenario is over. Mark the
          attempt completed, set ended_at, and return finished=True.
        - Otherwise, load the question text and its answer choices and
          return them with finished=False.

      The response also includes `attempt_id` (not in the spec), so the
      client can send it back on later calls.
    """
    request_data = read_json_object()
    student_id = request_data.get("student_id")
    scenario_id = request_data.get("scenario_id")
    current_question_id = request_data.get("current_question_id")
    selected_answer_id = request_data.get("answer_id")
    attempt_id = request_data.get("attempt_id")

    # ---- STEP 1: the scenario must be assigned to this student ----
    assignment_row = run_query(
        "SELECT assignment_id, attempts_allowed FROM Assignments "
        "WHERE student_id=%s AND scenario_id=%s",
        (student_id, scenario_id),
        fetch_one=True,
    )
    if not assignment_row:
        return json_response(404, "Scenario not assigned to student")

    # ---- STEP 2: start a new attempt or validate the existing one ----
    if attempt_id is None:
        attempts_used = run_query(
            "SELECT COUNT(*) AS total FROM Attempts WHERE assignment_id=%s",
            (assignment_row["assignment_id"],),
            fetch_one=True,
        )["total"]

        if attempts_used >= assignment_row["attempts_allowed"]:
            return json_response(403, "No attempts remaining")

        attempt_id = run_query(
            "INSERT INTO Attempts "
            "(scenario_id, assignment_id, attempt_number, status) "
            "VALUES (%s, %s, %s, 'in_progress')",
            (scenario_id, assignment_row["assignment_id"], attempts_used + 1),
            is_write=True,
        )
    else:
        attempt_row = run_query(
            "SELECT status FROM Attempts "
            "WHERE attempt_id=%s AND assignment_id=%s",
            (attempt_id, assignment_row["assignment_id"]),
            fetch_one=True,
        )
        if not attempt_row:
            return json_response(404, "Attempt not found")
        if attempt_row["status"] == "completed":
            return json_response(409, "Attempt already completed")

    # ---- STEP 3: figure out the next question id ----
    if current_question_id is None:
        # Beginning of the scenario: the Briefing names the first question.
        next_question_row = run_query(
            "SELECT first_question_id AS next_question_id FROM Briefing "
            "WHERE scenario_id=%s",
            (scenario_id,),
            fetch_one=True,
        )
    else:
        if selected_answer_id is None:
            return json_response(
                400, "answer_id is required with current_question_id"
            )

        # The chosen answer must be one of this question's choices.
        answer_is_valid = run_query(
            "SELECT 1 AS found FROM Answer "
            "WHERE answer_id=%s AND question_id=%s",
            (selected_answer_id, current_question_id),
            fetch_one=True,
        )
        if not answer_is_valid:
            return json_response(400, "answer_id is not valid for this question")

        # Save the student's choice. If they already answered this question
        # in this attempt, the duplicate key triggers an update instead.
        run_query(
            "INSERT INTO Responses (attempt_id, question_id, answer_id) "
            "VALUES (%s, %s, %s) "
            "ON DUPLICATE KEY UPDATE answer_id = VALUES(answer_id)",
            (attempt_id, current_question_id, selected_answer_id),
            is_write=True,
        )

        # Follow the link to the next question. The scenario_id check stops
        # a client from jumping into a question from another scenario.
        next_question_row = run_query(
            "SELECT next_question_id FROM Questions "
            "WHERE question_id=%s AND scenario_id=%s",
            (current_question_id, scenario_id),
            fetch_one=True,
        )

    if not next_question_row:
        return json_response(404, "Question or briefing not found")

    next_question_id = next_question_row["next_question_id"]

    # ---- STEP 4a: no next question means the scenario is finished ----
    if next_question_id is None:
        run_query(
            "UPDATE Attempts SET status='completed', ended_at=NOW() "
            "WHERE attempt_id=%s",
            (attempt_id,),
            is_write=True,
        )

        run_query(
            "UPDATE Assignments SET status='completed' "
            "WHERE assignment_id=%s",
            (assignment_row["assignment_id"],),
            is_write=True,
        )

        return json_response(
            finished=True,
            attempt_id=attempt_id,
            question_id=None,
            question_text=None,
            array=[],
        )

    # ---- STEP 4b: load the next question and its answer choices ----
    question_row = run_query(
        "SELECT question_id, text FROM Questions WHERE question_id=%s",
        (next_question_id,),
        fetch_one=True,
    )
    answer_choice_rows = run_query(
        "SELECT answer_id, answer_text FROM Answer WHERE question_id=%s",
        (next_question_id,),
    )
    return json_response(
        finished=False,
        attempt_id=attempt_id,
        question_id=question_row["question_id"],
        question_text=question_row["text"],
        array=answer_choice_rows,
    )


@app.get("/v1/questions/<int:question_id>")
def get_question(question_id):
    """GET /v1/questions/<question_id> - return one question and all of its
    answer choices.

    How it works:
      1. Loads the question's id and text. If no row matches, returns 404.
      2. Loads every Answer row for this question_id.
      3. Returns the same shape as POST /v1/questions/next/: question_id,
         question_text, and array (the answer choices, each with answer_id and
         answer_text). next_question_id is left out, so clients can't read the
         scenario flow from this endpoint.
    """
    question_row = run_query(
        "SELECT question_id, text FROM Questions WHERE question_id=%s",
        (question_id,),
        fetch_one=True,
    )
    if not question_row:
        return json_response(404, "Question not found")

    answer_choice_rows = run_query(
        "SELECT answer_id, answer_text FROM Answer WHERE question_id=%s "
        "ORDER BY answer_id",
        (question_id,),
    )
    return json_response(
        question_id=question_row["question_id"],
        question_text=question_row["text"],
        array=answer_choice_rows,
    )

@app.post("/v1/self-rating/")
def submit_self_rating():
    data = read_json_object()

    student_id = data.get("student_id")
    scenario_id = data.get("scenario_id")
    attempt_id = data.get("attempt_id")
    rating = data.get("self_rating")

    if type(rating) is not int or not 0 <= rating <= 100:
        return json_response(400, "Rating must be between 0 and 100")

    attempt = run_query(
        "SELECT t.attempt_id FROM Attempts t "
        "JOIN Assignments a ON a.assignment_id = t.assignment_id "
        "WHERE t.attempt_id=%s AND t.scenario_id=%s "
        "AND a.student_id=%s AND t.status='completed'",
        (attempt_id, scenario_id, student_id),
        fetch_one=True,
    )

    if not attempt:
        return json_response(404, "Completed attempt not found")

    # Prototype grading rules for the seeded Fairfax scenario.
    if scenario_id != 1:
        return json_response(400, "Grading rules not configured for this scenario")

    responses = run_query(
        "SELECT question_id, answer_id FROM Responses "
        "WHERE attempt_id=%s",
        (attempt_id,),
    )

    correct_answers = {2: 1, 1: 3}

    score = sum(
        50 for response in responses
        if correct_answers.get(response["question_id"])
        == response["answer_id"]
    )

    run_query(
        "INSERT INTO Results (attempt_id, score, selfRating) "
        "VALUES (%s, %s, %s) "
        "ON DUPLICATE KEY UPDATE selfRating=VALUES(selfRating)",
        (attempt_id, score, rating),
        is_write=True,
    )

    return json_response()

# ======================================================================
# Results
# ======================================================================
@app.post("/v1/results/<int:scenario_id>")
def get_results_graphic(scenario_id):
    """POST /v1/results/<scenario_id> - return a chart image of an attempt's
    result.

    How it works:
      1. Reads student_id and attempt_id from the JSON body.
      2. Looks up the Results row. The joins also check that the attempt
         belongs to this scenario and this student, so a student can't view
         someone else's result by guessing an attempt_id.
      3. If nothing is found (not graded yet, or no match), returns 404.
      4. Draws a bar chart comparing the score with the student's
         self-rating, saves it as a PNG in memory (no file on disk), and
         base64-encodes it so it can travel inside JSON. The client can
         show it with "data:image/png;base64,<graphic>".
    """
    request_data = read_json_object()

    result_row = run_query(
        "SELECT r.score, r.selfRating FROM Results r "
        "JOIN Attempts t ON t.attempt_id = r.attempt_id "
        "JOIN Assignments a ON a.assignment_id = t.assignment_id "
        "WHERE r.attempt_id=%s AND t.scenario_id=%s AND a.student_id=%s",
        (request_data.get("attempt_id"), scenario_id,
         request_data.get("student_id")),
        fetch_one=True,
    )
    if not result_row:
        return json_response(404, "No result for this attempt (not graded yet?)")

    figure, axes = plt.subplots(figsize=(4, 3))
    axes.bar(
        ["Score", "Self rating"],
        [result_row["score"], result_row["selfRating"]],
    )
    axes.set_title("Simulation Results")
    axes.set_ylim(0, 100)
    axes.set_ylabel("Score (%)")

    image_buffer = io.BytesIO()
    figure.savefig(image_buffer, format="png", bbox_inches="tight")
    plt.close(figure)  # free the figure's memory, or the server leaks it

    encoded_image = base64.b64encode(image_buffer.getvalue()).decode()
    return json_response(graphic=encoded_image)


# ======================================================================
# Private API (all routes under /private/v1/)
# ======================================================================
# Faculty-side routes: create answers, characters and briefings, read a
# student's responses, and assign scenarios. These are NOT covered by the
# CORS rule above (which only allows /v1/), so browsers on the client app
# can't call them. Keep this prefix off the public network.
@app.post("/private/v1/scenarios/")
def create_scenario():
    """POST /private/v1/scenarios/ - create a new scenario.

    How it works:
      1. Checks that faculty_id and name are present.
      2. Fills in defaults: description=NULL, status='active' (the value the
         seed data uses), copied_from_id=NULL (not a copy of another scenario).
      3. Inserts the Scenarios row. An unknown faculty_id or copied_from_id
         fails the foreign key and returns 409.
      4. Returns the new scenario_id with HTTP 201 (Created).
    """
    request_data = read_json_object()

    if not all(request_data.get(field) for field in ("faculty_id", "name")):
        return json_response(400, "faculty_id and name are required")

    new_scenario_id = run_query(
        "INSERT INTO Scenarios "
        "(faculty_id, name, description, status, copied_from_id) "
        "VALUES (%s, %s, %s, %s, %s)",
        (
            request_data["faculty_id"],
            request_data["name"],
            request_data.get("description"),
            request_data.get("status") or "active",
            request_data.get("copied_from_id"),
        ),
        is_write=True,
    )
    return json_response(201, scenario_id=new_scenario_id)


@app.post("/private/v1/questions/")
def create_question():
    """POST /private/v1/questions/ - add a question to a scenario.

    How it works:
      1. Checks that scenario_id and text are present.
      2. Inserts the Questions row. character_id is optional (NULL means no
         character is prompting the question).
      3. next_question_id is optional. If it is sent, that question must
         already exist in the same scenario, so create questions in reverse
         order, the same way seed.sql does. A missing or cross-scenario
         next_question_id returns 409 through the foreign key handler.
      4. Returns the new question_id with HTTP 201 (Created).
    """
    request_data = read_json_object()

    if not all(request_data.get(field) for field in ("scenario_id", "text")):
        return json_response(400, "scenario_id and text are required")

    new_question_id = run_query(
        "INSERT INTO Questions "
        "(scenario_id, character_id, text, next_question_id) "
        "VALUES (%s, %s, %s, %s)",
        (
            request_data["scenario_id"],
            request_data.get("character_id"),
            request_data["text"],
            request_data.get("next_question_id"),
        ),
        is_write=True,
    )
    return json_response(201, question_id=new_question_id)


@app.post("/private/v1/answers/")
def create_answer():
    """POST /private/v1/answers/ - add a choice to a question.

    How it works:
      1. Checks that question_id and answer_text are present.
      2. Inserts the Answer row. If question_id doesn't exist, the foreign
         key fails and handle_database_integrity_error returns 409.
      3. Returns the new answer_id with HTTP 201 (Created).
    """
    request_data = read_json_object()

    if not all(request_data.get(field) for field in ("question_id", "answer_text")):
        return json_response(400, "question_id and answer_text are required")

    new_answer_id = run_query(
        "INSERT INTO Answer (question_id, answer_text) VALUES (%s, %s)",
        (request_data["question_id"], request_data["answer_text"]),
        is_write=True,
    )
    return json_response(201, answer_id=new_answer_id)


@app.post("/private/v1/characters/")
def create_character():
    """POST /private/v1/characters/ - add a character to a scenario.

    How it works:
      1. Checks that scenario_id, name, role and role_description are present.
      2. Inserts the Characters row. A missing scenario_id gives 409 through
         the foreign key error handler.
      3. Returns the new character_id with HTTP 201 (Created).
    """
    request_data = read_json_object()

    required_fields = ("scenario_id", "name", "role", "role_description")
    if not all(request_data.get(field) for field in required_fields):
        return json_response(
            400, "scenario_id, name, role and role_description are required"
        )

    new_character_id = run_query(
        "INSERT INTO Characters (scenario_id, name, role, role_description) "
        "VALUES (%s, %s, %s, %s)",
        (
            request_data["scenario_id"],
            request_data["name"],
            request_data["role"],
            request_data["role_description"],
        ),
        is_write=True,
    )
    return json_response(201, character_id=new_character_id)


@app.post("/private/v1/briefings/")
def create_briefing():
    """POST /private/v1/briefings/ - add the landing page for a scenario.

    How it works:
      1. Checks that every briefing column is present.
      2. Inserts the Briefing row. Briefing uses scenario_id as its primary
         key, so a second briefing for the same scenario returns 409.
         first_question_id and character_id must belong to this scenario,
         which the composite foreign keys enforce.
      3. Returns the scenario_id with HTTP 201 (Created). Briefing has no
         auto-increment id, so there is no new id to return.
    """
    request_data = read_json_object()

    required_fields = (
        "scenario_id", "character_id", "role_description",
        "company_info", "first_question_id",
    )
    if not all(request_data.get(field) for field in required_fields):
        return json_response(
            400,
            "scenario_id, character_id, role_description, company_info "
            "and first_question_id are required",
        )

    run_query(
        "INSERT INTO Briefing (scenario_id, character_id, role_description, "
        "company_info, first_question_id) VALUES (%s, %s, %s, %s, %s)",
        (
            request_data["scenario_id"],
            request_data["character_id"],
            request_data["role_description"],
            request_data["company_info"],
            request_data["first_question_id"],
        ),
        is_write=True,
    )
    return json_response(201, scenario_id=request_data["scenario_id"])


@app.get("/private/v1/attempts/<int:attempt_id>/responses/")
def list_attempt_responses(attempt_id):
    """GET /private/v1/attempts/<attempt_id>/responses/ - list the answers a
    student chose in one attempt.

    How it works:
      1. Confirms the attempt exists, so an unknown id gives 404 instead of
         an empty list.
      2. Joins Responses to Answer to get the chosen text for each question.
      3. Returns an array of {question_id, answer_id, answer_text}. An attempt
         with no answers yet gets an empty list.
    """
    attempt_exists = run_query(
        "SELECT 1 AS found FROM Attempts WHERE attempt_id=%s",
        (attempt_id,),
        fetch_one=True,
    )
    if not attempt_exists:
        return json_response(404, "Attempt not found")

    response_rows = run_query(
        "SELECT r.question_id, r.answer_id, a.answer_text "
        "FROM Responses r "
        "JOIN Answer a ON a.answer_id = r.answer_id "
        "AND a.question_id = r.question_id "
        "WHERE r.attempt_id=%s ORDER BY r.question_id",
        (attempt_id,),
    )
    return json_response(array=response_rows)


@app.post("/private/v1/assignments/")
def create_assignment():
    """POST /private/v1/assignments/ - assign a scenario to a student.

    How it works:
      1. Checks that student_id and scenario_id are present.
      2. Fills in defaults: attempts_allowed=1, status='assigned' (the value
         the seed data uses), and due_date=NULL (no deadline).
      3. Checks that attempts_allowed is a whole number of at least 1, since
         the database check constraint would otherwise fail with a 500.
      4. Inserts the Assignments row. A student can get a scenario only once,
         so a repeat assignment returns 409.
      5. Returns the new assignment_id with HTTP 201 (Created).
    """
    request_data = read_json_object()

    if not all(request_data.get(field) for field in ("student_id", "scenario_id")):
        return json_response(400, "student_id and scenario_id are required")

    attempts_allowed = request_data.get("attempts_allowed", 1)
    if (
        not isinstance(attempts_allowed, int)
        or isinstance(attempts_allowed, bool)
        or attempts_allowed < 1
    ):
        return json_response(400, "attempts_allowed must be a whole number, 1 or more")

    new_assignment_id = run_query(
        "INSERT INTO Assignments "
        "(student_id, scenario_id, due_date, attempts_allowed, status) "
        "VALUES (%s, %s, %s, %s, %s)",
        (
            request_data["student_id"],
            request_data["scenario_id"],
            request_data.get("due_date"),
            attempts_allowed,
            request_data.get("status") or "assigned",
        ),
        is_write=True,
    )
    return json_response(201, assignment_id=new_assignment_id)


# ======================================================================
# Entry point
# ======================================================================
# if __name__ == "__main__":
#     # debug=True auto-reloads on code changes. Turn it off in production.
#     app.run(debug=True)

#Entry for the local implementation
if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)