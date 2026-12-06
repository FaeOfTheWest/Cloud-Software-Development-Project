//For Get_Student
const get_student_form = document.getElementById("getStudentForm");

get_student_form.addEventListener("submit", async function(e){

    e.preventDefault();

    try {
        const studentId = document.getElementById("get_student_id").value;
        const response = await fetch(`http://127.0.0.1:5000/v1/students/${studentId}`);

        const student = await response.json();
        const studentResponse = document.getElementById("get_student_response");

        if(!response.ok){
            studentResponse.textContent = "Student not found";
            return;
        }
        
        studentResponse.textContent = "First Name: " + student.fname + 
        "    Last Name: " + student.lname +
        "    Email: " + student.email; 
    }
    catch(error){
        console.error("Error:", error);
    }
});

//For Update_Student
const update_student_form = document.getElementById("updateStudentForm");

update_student_form.addEventListener("submit", async function(e) {
    
    e.preventDefault();

    const updateData = {
        fname: document.getElementById("fname").value,
        lname: document.getElementById("lname").value,
        email: document.getElementById("email")
    };

    try{
        const studentId = document.getElementById("update_student_id").value;
        const response = await fetch(`http://127.0.0.1:5000/v1/students/${studentId}`,{
            method: "PATCH",
            headers:{
                "Content-Type": "application/json"
            },
            body: JSON.stringify(updateData)
        });

        const data = await response.json();

        if(response.ok){
            document.getElementById("update_student_response").textContent = "Student information updated!";

            console.log(JSON.stringify(data, null, 2));
        }
        else{
            document.getElementById("update_student_response").textContent = "Failed to update student information.";
        }
    }
    catch(error){
        console.error("Error:", error);
    }
});

//For List_Student_Scenarios
const get_scenario_form = document.getElementById("getScenarioForm");

get_scenario_form.addEventListener("submit", async function(e) {
    
    e.preventDefault();

    try{
        const studentId = document.getElementById("studentId3").value;

        const response = await fetch(`http://127.0.0.1:5000/v1/students/${studentId}/scenarios/`);

        const scenarios = await response.json();
        const scenario_message = document.getElementById("scenario_response");

        if(!response.ok){
            scenario_message.textContent = "Student not found.";
            return;
        }
        
        scenario_message.textContent = "Student scenario list found!";
        console.log(JSON.stringify(scenarios, null, 2));

    }
    catch(error){
        console.error("Error:", error);
    }
});

//For Student_Scenario_Details
const get_detail_form = document.getElementById("");

get_detail_form.addEventListener("submit", async function(e) {
    
    e.preventDefault();

    try{
        const studentId = document.getElementById("studentId4").value;
        const scenarioId = document.getElementById("scenarioId").value;

        const response = await fetch(`http://127.0.0.1:5000/v1/students/${studentId}/scenarios/${scenarioId}`);

        const details = await response.json();
        const message = document.getElementById("detail_response");

        if(!response.ok){
            message.textContent = "Assignment not found.";
            return;
        }
        
        message.textContent = "Assignment found!";
        console.log(JSON.stringify(details, null, 2));
    }
    catch(error){
        console.error("Error:", error);
    }
});