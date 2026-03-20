// Countdown Timer
let timeLeft = 300;
let timerEl = document.getElementById("timer");

function formatTime(seconds) {
    let min = Math.floor(seconds / 60);
    let sec = seconds % 60;
    return min + ":" + (sec < 10 ? "0" + sec : sec);
}

setInterval(() => {
    if (timeLeft > 0) {
        timeLeft--;
        timerEl.innerText = formatTime(timeLeft);
    }
}, 1000);

// Payment Simulation
function simulatePayment() {

    let upi = document.getElementById("upiId").value;

    if (!upi.match(/^[\w.-]+@[\w.-]+$/)) {
        alert("Enter valid UPI ID (example@bank)");
        return;
    }

    document.getElementById("processingBox").classList.remove("hidden");

    let progress = document.getElementById("progressFill");
    let width = 0;

    let interval = setInterval(() => {
        width += 20;
        progress.style.width = width + "%";

        if (width >= 100) {
            clearInterval(interval);

            document.getElementById("processingBox").classList.add("hidden");
            document.getElementById("successBox").classList.remove("hidden");

            let txn = "TXN" + Math.floor(Math.random() * 100000000);
            document.getElementById("txnId").innerText = txn;
            document.getElementById("txnTime").innerText =
                "Paid on " + new Date().toLocaleString();
        }

    }, 800);
}
