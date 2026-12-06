const register_form = document.getElementById("registerForm");

register_form.addEventListener("submit", async function(e){
    //Prevent default actions from refreshing the form
    e.preventDefault();

    //Create the JSON payload for the server
    const studentData = {
        fname: document.getElementById("fname").value,
        lname: document.getElementById("lname").value,
        email: document.getElementById("email").value,
        password: document.getElementById("password").value
    };

    try{
        //Send POST request to Python Server
        const response = await fetch("http://127.0.0.1:5000/v1/students/",{
            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify(studentData)
        });

        //Receive data from server
        const data = await response.json();

        //Handling success/failure
        if (response.ok){
            document.getElementById("message").textContent = "Student registered!    Student ID: " + data.student_id;
            
             //Prints the received data to the console
            console.log(JSON.stringify(data, null, 2));

            window.location.href = "index.html"
        }
        else{
            document.getElementById("message").textContent = "Failed to register student.";
        }
    }
    catch(error){
        console.error("Error:", error);
        document.getElementById("message").textContent = "Connection to server failed.";
    }
});