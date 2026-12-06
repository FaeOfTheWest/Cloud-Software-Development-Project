const list_scenario = document.getElementById("getScenarioList");

list_scenario.addEventListener("submit", async function (e) {
    
    e.preventDefault();

    try {
        const response = await fetch("http://127.0.0.1:5000/v1/scenarios/");
        const response_message = document.getElementById("message");

        const list = await response.json();

        if(response.ok){
            response_message.textContent = "Scenarios found!"
            console.log(JSON.stringify(list, null, 2));
        }
        else{
            response_message.textContent = "Scenarios not found."
        }

    }
    catch(error){
        console.error("Error:", error);
    }
});