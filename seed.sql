-- Run once on a fresh local database, after schema.sql.
START TRANSACTION;

SET @demo_password_hash = 'scrypt:32768:8:1$7ruVeDA6jN7vsB0k$335bec7393b63ce76b72b4a10b7a3951d089e09404b287f4c35244def05bab83f49208afc68d0c7d7a23197358484f1ebd73d50168f5ae24f853e08e8982f15c';

-- The API has no faculty login route. This row owns the scenario.
INSERT INTO Faculty (fname, lname, username, password)
VALUES ('Demo', 'Instructor', 'demo_faculty', 'login-disabled');
SET @faculty_id = LAST_INSERT_ID();

INSERT INTO Students (fname, lname, username, password, email)
VALUES (
    'Demo',
    'Student',
    'demo_student',
    @demo_password_hash,
    'demo.student@example.test'
);
SET @student_id = LAST_INSERT_ID();

INSERT INTO Scenarios (faculty_id, name, description, status)
VALUES (
    @faculty_id,
    'Fairfax Industries Quality Assurance',
    'A scenario where a worker needs to know if the products of Fairfax Industries meet quality standards.',
    'active'
);
SET @scenario_id = LAST_INSERT_ID();

INSERT INTO Characters (scenario_id, name, role, role_description)
VALUES (
    @scenario_id,
    'Deadman Danny',
    'Test Lead',
    'The lead tester of Fairfax Industries, responsible for ensuring the quality and safety of Fairfax Industries'' military products.'
);
SET @character_id = LAST_INSERT_ID();

-- Create the last question first so the first can reference it.
INSERT INTO Questions (scenario_id, character_id, text, next_question_id)
VALUES (
    @scenario_id,
    @character_id,
    'Well that is a pickle, then how should we proceed to prevent a Deadlock in business operations?',
    NULL
);
SET @last_question_id = LAST_INSERT_ID();

INSERT INTO Questions (scenario_id, character_id, text, next_question_id)
VALUES (
    @scenario_id,
    @character_id,
    'The Chimera MK1 seems to be overheating after a few seconds of operation. Should we still offer a presentation by next tuesday?',
    @last_question_id
);
SET @first_question_id = LAST_INSERT_ID();

INSERT INTO Answer (question_id, answer_text)
VALUES
    (@first_question_id, 'We should postpone the presentation till Thursday, to ensure the Chimera MK1 is safe.'),
    (@first_question_id, 'The Chimera MK1 is perfectly safe for operation and should be sold immediately.'),
    (@last_question_id, 'Have the presentation on a currently functioning product.'),
    (@last_question_id, 'Offer a discount on the Chimera MK1 preorders to compensate for the delay.');

INSERT INTO Briefing (
    scenario_id, character_id, role_description, company_info,
    first_question_id
)
VALUES (
    @scenario_id,
    @character_id,
    'You are providing quality assurance for Fairfax Industries products.',
    'Fairfax Industries is a leading manufacturer of military-grade magical technology products.',
    @first_question_id
);

INSERT INTO Assignments (
    student_id, scenario_id, due_date, attempts_allowed, status
)
VALUES (@student_id, @scenario_id, NULL, 3, 'assigned');

COMMIT;