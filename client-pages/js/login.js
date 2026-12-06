const login_form = document.getElementById("loginForm");

login_form.addEventListener("submit", async function (e) {
   //Prevent default actions from refreshing the form
    e.preventDefault();

    //Get the username and password values from the form
    const username = document.getElementById("username").value;
    const password = document.getElementById("password").value;

    //Create the JSON payload for the server
    const sendData = {
        username: username,
        password: password
    };

    try {

        //Send POST request to Python server
        const response = await fetch("http://127.0.0.1:5000/v1/login/", {
            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify(sendData)
        });

        //Receive data from server
        const data = await response.json();

        //Handling success/failure
        if(response.ok){
            document.getElementById("message").textContent = "Login successful!       Student ID: " + data.student_id;
            console.log("Student ID:", data.student_id);

            //Prints the received data to the console
            console.log(JSON.stringify(data, null, 2));

            window.location.href = "home.html"
        }
        else {
            document.getElementById("message").textContent = "Login failed.";
        }
    }
    catch(error){
        console.error("Error:", error);
        document.getElementById("message").textContent = "Connection to server failed."
    }
});