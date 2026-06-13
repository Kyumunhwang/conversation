// UI Elements
const btnScience = document.getElementById('mode-science');
const btnLeigh = document.getElementById('mode-leigh');
const sectionLesson = document.getElementById('lesson-plan-section');
const lessonPlanInput = document.getElementById('lesson-plan');
const chatLog = document.getElementById('chat-log');
const pttBtn = document.getElementById('ptt-btn');
const statusText = document.getElementById('status-text');
const aiAudio = document.getElementById('ai-audio');

let currentMode = 'science';

// Toggle Modes
btnScience.addEventListener('click', () => {
    currentMode = 'science';
    btnScience.classList.add('active');
    btnLeigh.classList.remove('active');
    sectionLesson.style.display = 'flex';
});

btnLeigh.addEventListener('click', () => {
    currentMode = 'leigh_king';
    btnLeigh.classList.add('active');
    btnScience.classList.remove('active');
    sectionLesson.style.display = 'none';
});

// Add message to UI
function addMessage(sender, text, isFeedback = false) {
    const msgDiv = document.createElement('div');
    msgDiv.classList.add('message', sender);
    
    const bubble = document.createElement('div');
    bubble.classList.add('bubble');
    if (isFeedback) bubble.classList.add('feedback');
    else bubble.classList.add('response');
    
    bubble.innerText = text;
    msgDiv.appendChild(bubble);
    chatLog.appendChild(msgDiv);
    
    // Scroll to bottom
    const mainContainer = document.getElementById('chat-container');
    mainContainer.scrollTop = mainContainer.scrollHeight;
}

// Audio Recording via AudioContext (Generates PCM WAV directly!)
let audioContext;
let mediaStream;
let mediaStreamSource;
let processor;
let recordingData = [];
let isRecording = false;

function encodeWAV(samples, sampleRate) {
    let buffer = new ArrayBuffer(44 + samples.length * 2);
    let view = new DataView(buffer);

    function writeString(view, offset, string) {
        for (let i = 0; i < string.length; i++) {
            view.setUint8(offset + i, string.charCodeAt(i));
        }
    }

    writeString(view, 0, 'RIFF');
    view.setUint32(4, 36 + samples.length * 2, true);
    writeString(view, 8, 'WAVE');
    writeString(view, 12, 'fmt ');
    view.setUint32(16, 16, true);
    view.setUint16(20, 1, true); // PCM
    view.setUint16(22, 1, true); // 1 channel
    view.setUint32(24, sampleRate, true);
    view.setUint32(28, sampleRate * 2, true);
    view.setUint16(32, 2, true);
    view.setUint16(34, 16, true); // 16 bit
    writeString(view, 36, 'data');
    view.setUint32(40, samples.length * 2, true);

    let offset = 44;
    for (let i = 0; i < samples.length; i++, offset += 2) {
        let s = Math.max(-1, Math.min(1, samples[i]));
        view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7FFF, true);
    }

    return new Blob([view], { type: 'audio/wav' });
}

async function startRecording() {
    if (isRecording) return;
    try {
        aiAudio.pause(); // Stop AI speaking if user interrupts
        
        mediaStream = await navigator.mediaDevices.getUserMedia({ audio: true });
        audioContext = new (window.AudioContext || window.webkitAudioContext)({ sampleRate: 16000 });
        mediaStreamSource = audioContext.createMediaStreamSource(mediaStream);
        processor = audioContext.createScriptProcessor(4096, 1, 1);
        
        recordingData = [];

        processor.onaudioprocess = function(e) {
            let inputData = e.inputBuffer.getChannelData(0);
            recordingData.push(new Float32Array(inputData));
        };

        mediaStreamSource.connect(processor);
        processor.connect(audioContext.destination);
        
        isRecording = true;
        pttBtn.classList.add('recording');
        statusText.innerText = "Recording... Release to send";
    } catch (err) {
        console.error("Microphone error:", err);
        alert("Please allow microphone access.");
    }
}

async function stopRecording() {
    if (!isRecording) return;
    isRecording = false;
    pttBtn.classList.remove('recording');
    statusText.innerText = "Processing...";
    
    processor.disconnect();
    mediaStreamSource.disconnect();
    
    // Release mic stream
    mediaStream.getTracks().forEach(track => track.stop());
    
    // Flatten arrays
    let totalLength = recordingData.reduce((acc, val) => acc + val.length, 0);
    let result = new Float32Array(totalLength);
    let offset = 0;
    for(let i = 0; i < recordingData.length; i++) {
        result.set(recordingData[i], offset);
        offset += recordingData[i].length;
    }
    
    let wavBlob = encodeWAV(result, 16000);
    await sendAudioToServer(wavBlob);
}

// Event Listeners for Push-To-Talk
pttBtn.addEventListener('mousedown', startRecording);
pttBtn.addEventListener('mouseup', stopRecording);
pttBtn.addEventListener('mouseleave', stopRecording);
// Touch support
pttBtn.addEventListener('touchstart', (e) => { e.preventDefault(); startRecording(); });
pttBtn.addEventListener('touchend', (e) => { e.preventDefault(); stopRecording(); });

async function sendAudioToServer(wavBlob) {
    const formData = new FormData();
    formData.append('audio_file', wavBlob, 'recording.wav');
    formData.append('mode', currentMode);
    
    if (currentMode === 'science') {
        formData.append('lesson_plan', lessonPlanInput.value);
    }
    
    try {
        const response = await fetch('/api/chat', {
            method: 'POST',
            body: formData
        });
        
        if (!response.ok) throw new Error("Server Error");
        
        const data = await response.json();
        
        // Show User Text
        addMessage('user', data.user_text);
        
        // Show Feedback Text (if provided)
        if (data.feedback && data.feedback.trim() !== "") {
            addMessage('ai', "📝 " + data.feedback, true);
        }
        
        // Show AI Response Text
        addMessage('ai', data.response);
        
        // Play AI Voice
        if (data.audio_base64) {
            aiAudio.src = "data:audio/mp3;base64," + data.audio_base64;
            aiAudio.play();
            statusText.innerText = "AI is speaking...";
            aiAudio.onended = () => { statusText.innerText = "Ready"; };
        } else {
            statusText.innerText = "Ready";
        }
        
    } catch (err) {
        console.error(err);
        statusText.innerText = "Error occurred. Try again.";
    }
}
