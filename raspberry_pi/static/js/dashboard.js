let socket = null;
const reconnectInterval = 3000;
let debounceTimeout = null;

// Get DOM Elements
const systemStatusText = document.getElementById("system-status-text");
const statusPulse = document.getElementById("status-pulse");
const deviceStatusText = document.getElementById("device-status-text");
const deviceIcon = document.getElementById("device-icon");
const modelSelect = document.getElementById("model-mode-select");
const thresholdRange = document.getElementById("threshold-range");
const thresholdVal = document.getElementById("threshold-val");
const logTableBody = document.getElementById("log-table-body");

// Class config color mapper for progress bars
const binConfig = {
    organik: { bar: "capacity-organik-bar", text: "capacity-organik-text", color: "from-emerald-500 to-teal-400" },
    plastik: { bar: "capacity-plastik-bar", text: "capacity-plastik-text", color: "from-blue-500 to-cyan-400" },
    kertas: { bar: "capacity-kertas-bar", text: "capacity-kertas-text", color: "from-amber-500 to-orange-400" },
    logam_kaca: { bar: "capacity-logam_kaca-bar", text: "capacity-logam_kaca-text", color: "from-indigo-500 to-violet-400" }
};

// Initialize WebSocket Connection
function connectWebSocket() {
    const wsProto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const wsUrl = `${wsProto}//${window.location.host}/ws/dashboard`;
    
    console.log(`Menghubungkan WebSocket ke: ${wsUrl}`);
    socket = new WebSocket(wsUrl);
    
    socket.onopen = () => {
        console.log("Koneksi WebSocket berhasil.");
        systemStatusText.innerText = "Terhubung (Standby)";
        statusPulse.className = "relative inline-flex rounded-full h-2 w-2 bg-emerald-500";
    };
    
    socket.onclose = () => {
        console.log("WebSocket terputus. Mencoba menghubungkan kembali...");
        systemStatusText.innerText = "Koneksi terputus...";
        statusPulse.className = "relative inline-flex rounded-full h-2 w-2 bg-red-500";
        deviceStatusText.innerText = "ESP32: Offline";
        deviceIcon.className = "fa-solid fa-microchip text-slate-500";
        
        setTimeout(connectWebSocket, reconnectInterval);
    };
    
    socket.onerror = (error) => {
        console.error("WebSocket Error:", error);
    };
    
    socket.onmessage = (event) => {
        const payload = JSON.parse(event.data);
        handleSocketMessage(payload);
    };
}

// Route WebSocket messages
function handleSocketMessage(payload) {
    switch (payload.type) {
        case "init":
            updateStatusText(payload.status);
            updateCapacities(payload.capacities);
            updateHistoryTable(payload.history);
            updateConfigUI(payload.config);
            break;
            
        case "status_update":
            updateStatusText(payload.status);
            break;
            
        case "capacity_update":
            updateCapacities(payload.capacities);
            // If capacity update is received, it means ESP32 is online and sending data
            updateDeviceStatus(true);
            break;
            
        case "detection":
            updateStatusText(payload.status);
            updateHistoryTable(payload.history);
            flashDetectionEffect(payload.data.class);
            break;
            
        case "config_update":
            updateConfigUI(payload.data);
            break;
    }
}

// Update ESP32 online/offline status UI
function updateDeviceStatus(isOnline) {
    if (isOnline) {
        deviceStatusText.innerText = "ESP32: Online";
        deviceStatusText.classList.remove("text-slate-400");
        deviceStatusText.classList.add("text-emerald-400");
        deviceIcon.className = "fa-solid fa-microchip text-emerald-400 animate-pulse";
    } else {
        deviceStatusText.innerText = "ESP32: Offline";
        deviceStatusText.classList.remove("text-emerald-400");
        deviceStatusText.classList.add("text-slate-400");
        deviceIcon.className = "fa-solid fa-microchip text-slate-500";
    }
}

// Update system status text and indicator animation
function updateStatusText(status) {
    systemStatusText.innerText = status;
    if (status.startsWith("Memproses")) {
        statusPulse.className = "relative inline-flex rounded-full h-2 w-2 bg-amber-500 animate-ping";
    } else {
        statusPulse.className = "relative inline-flex rounded-full h-2 w-2 bg-emerald-500";
    }
}

// Update progress bars visually based on capacity
function updateCapacities(capacities) {
    for (const [bin, value] of Object.entries(capacities)) {
        const binUi = binConfig[bin];
        if (!binUi) continue;
        
        const barElem = document.getElementById(binUi.bar);
        const textElem = document.getElementById(binUi.text);
        
        if (barElem && textElem) {
            textElem.innerText = `${Math.round(value)}%`;
            barElem.style.width = `${value}%`;
            
            // Dynamic color thresholding
            barElem.className = "h-full rounded-full transition-all duration-500 bg-gradient-to-r";
            if (value >= 80) {
                // Bin Full - Red Alert
                barElem.classList.add("from-red-500", "to-rose-400");
            } else if (value >= 50) {
                // Warning - Orange
                barElem.classList.add("from-amber-500", "to-orange-400");
            } else {
                // Safe - Default Gradient
                const colors = binUi.color.split(" ");
                barElem.classList.add(colors[0], colors[1]);
            }
        }
    }
}

// Populate / Append to table log
function updateHistoryTable(history) {
    if (!history || history.length === 0) {
        logTableBody.innerHTML = `
            <tr class="no-log-row">
                <td colspan="4" class="px-4 py-6 text-center text-slate-500 italic">Belum ada riwayat aktivitas sampah.</td>
            </tr>
        `;
        return;
    }
    
    let html = "";
    history.forEach(log => {
        let classColor = "text-slate-300";
        let classIcon = "fa-trash";
        
        if (log.class === "organik") { classColor = "text-emerald-400"; classIcon = "fa-apple-whole"; }
        else if (log.class === "plastik") { classColor = "text-blue-400"; classIcon = "fa-bottle-water"; }
        else if (log.class === "kertas") { classColor = "text-amber-400"; classIcon = "fa-newspaper"; }
        else if (log.class === "logam_kaca") { classColor = "text-indigo-400"; classIcon = "fa-wine-glass"; }

        html += `
            <tr class="hover:bg-slate-900/30 transition duration-150">
                <td class="px-4 py-3 whitespace-nowrap text-slate-400">${log.time}</td>
                <td class="px-4 py-3 whitespace-nowrap font-medium ${classColor} flex items-center gap-1.5">
                    <i class="fa-solid ${classIcon}"></i> ${log.class.toUpperCase()}
                </td>
                <td class="px-4 py-3 whitespace-nowrap font-semibold">${log.confidence}</td>
                <td class="px-4 py-3 whitespace-nowrap text-slate-400">${log.action}</td>
            </tr>
        `;
    });
    
    logTableBody.innerHTML = html;
}

// Sync UI inputs with RPi state
function updateConfigUI(config) {
    if (config.active_mode) {
        modelSelect.value = config.active_mode;
    }
    if (config.confidence_threshold) {
        const thresholdPct = Math.round(config.confidence_threshold * 100);
        thresholdRange.value = thresholdPct;
        thresholdVal.innerText = `${thresholdPct}%`;
    }
}

// Send manual API call to control ESP32 servo for testing
async function testServo(wasteClass) {
    try {
        console.log(`Mengirim perintah uji manual servo: ${wasteClass}`);
        const response = await fetch("/api/test_servo", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ class: wasteClass })
        });
        const resData = await response.json();
        if (resData.status === "success") {
            console.log("Uji servo berhasil dikirim.");
        } else {
            console.error("Gagal mengirim uji servo:", resData.message);
        }
    } catch (e) {
        console.error("API Error testing servo:", e);
    }
}

// Visual flash/glow animation on classification
function flashDetectionEffect(className) {
    const binUi = binConfig[className];
    if (!binUi) return;
    
    const barElem = document.getElementById(binUi.bar);
    if (barElem) {
        const parentCard = barElem.closest(".glass-card");
        if (parentCard) {
            // Apply flash class
            parentCard.style.boxShadow = "0 0 30px rgba(16, 185, 129, 0.4)";
            parentCard.style.borderColor = "rgba(16, 185, 129, 0.5)";
            setTimeout(() => {
                parentCard.style.boxShadow = "";
                parentCard.style.borderColor = "";
            }, 2000);
        }
    }
}

// Event Listeners for controls
modelSelect.addEventListener("change", async (e) => {
    const newMode = e.target.value;
    try {
        console.log(`Mengubah mode klasifikasi ke: ${newMode}`);
        await fetch("/api/config", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ active_mode: newMode })
        });
    } catch (err) {
        console.error("Gagal update config mode:", err);
    }
});

thresholdRange.addEventListener("input", (e) => {
    const val = e.target.value;
    thresholdVal.innerText = `${val}%`;
    
    // Debounce API calls to prevent flooding the server
    clearTimeout(debounceTimeout);
    debounceTimeout = setTimeout(async () => {
        try {
            const floatVal = parseFloat(val) / 100.0;
            console.log(`Mengubah threshold ke: ${floatVal}`);
            await fetch("/api/config", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ confidence_threshold: floatVal })
            });
        } catch (err) {
            console.error("Gagal update threshold:", err);
        }
    }, 500);
});

// Run connection on page load
connectWebSocket();

// Periodic heart-beat/ping to check if ESP32 goes offline when inactive
setInterval(() => {
    if (socket && socket.readyState === WebSocket.OPEN) {
        socket.send(JSON.stringify({ type: "ping" }));
    }
}, 10000);
