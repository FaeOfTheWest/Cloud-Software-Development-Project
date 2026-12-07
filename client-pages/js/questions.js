const get_question_form = document.getElementById("getQuestionForm");


get_question_form.addEventListener("submit", async function (e) {
   e.preventDefault();
   
    const questionId = document.getElementById("questionId").value;

   try {
        const response = await fetch(`http://127.0.0.1:5000/v1/questions/${questionId}`);
        const response_message = document.getElementById("message");

        const data = await response.json();

        if(!response.ok){
            response_message.textContent = "Could not find the question."
            return;
        }

        response_message.textContent = "Question found!"
        console.log(JSON.stringify(data, null, 2));
   }
   catch(error){
    console.error("Error:",error);
   }
});

