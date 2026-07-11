async function uploadPDF() {
    const file = document.getElementById("pdfFile").files[0];

    if (!file) {
        alert("Please select a PDF first.");
        return;
    }

    const formData = new FormData();
    formData.append("pdf", file);

    const response = await fetch("/upload", {
        method: "POST",
        body: formData
    });

    const result = await response.json();
    alert(result.message);
}