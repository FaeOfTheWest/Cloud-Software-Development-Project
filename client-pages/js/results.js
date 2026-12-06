const get_results_graphic = document.getElementById("getResults");

get_results_graphic.addEventListener("submit", async function (e) {
    try{
        const scenarioId = document.getElementById("scenarioId").value;
        const sendData = {
            student_id: document.getElementById("studentId").value,
            attempt_id: document.getElementById("attemptId").value
        };

        const response = await fetch(`http://127.0.0.1:5000/v1/results/${scenarioId}`, {
            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify(sendData)
        });

        const data = await response.json();

        if(!response.ok){
            document.getElementById("message").textContent = "Could not find results."
            console.error("Error:", data);
            return;
        }

        console.log(JSON.stringify(data, null, 2));

        const graphic = data.graphic;

        const imageResult = document.getElementById("resultsGraph");

        imageResult.src = `data:image/png;base64,${graphic}`;

        imageResult.style.display = "block";

    }
    catch(error){
        console.error("Error:", error);
    }
});