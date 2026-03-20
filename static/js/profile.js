// Image Preview
document.getElementById("imageUpload").addEventListener("change", function(event) {

    const reader = new FileReader();

    reader.onload = function() {
        document.getElementById("profilePreview").src = reader.result;
    }

    reader.readAsDataURL(event.target.files[0]);
});
