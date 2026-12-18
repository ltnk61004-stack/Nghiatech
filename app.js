(() => {
  const video = document.getElementById("camera");
  if (!video) return;
  const status = document.getElementById("face-status");
  const placeholder = document.getElementById("camera-placeholder");
  let stream = null, modelsReady = false;

  async function loadModels() {
    if (modelsReady) return;
    status.textContent = "Đang tải mô hình nhận diện khuôn mặt...";
    const url = "https://cdn.jsdelivr.net/gh/justadudewhohacks/face-api.js@master/weights";
    await Promise.all([
      faceapi.nets.tinyFaceDetector.loadFromUri(url),
      faceapi.nets.faceLandmark68Net.loadFromUri(url),
      faceapi.nets.faceRecognitionNet.loadFromUri(url)
    ]);
    modelsReady = true;
  }
  async function openCamera() {
    try {
      await loadModels();
      stream = await navigator.mediaDevices.getUserMedia({video:{facingMode:"user"},audio:false});
      video.srcObject = stream;
      video.style.display = "block";
      placeholder.style.display = "none";
      status.textContent = "Camera đã sẵn sàng. Nhìn thẳng vào camera.";
    } catch (e) {
      status.textContent = "Không mở được camera. Hãy cấp quyền camera và dùng HTTPS hoặc localhost.";
    }
  }
  async function getDescriptor() {
    if (!stream) await openCamera();
    if (!stream) throw new Error("Chưa mở được camera.");
    await loadModels();
    const result = await faceapi.detectSingleFace(video,new faceapi.TinyFaceDetectorOptions()).withFaceLandmarks().withFaceDescriptor();
    if (!result) throw new Error("Không tìm thấy khuôn mặt. Hãy nhìn thẳng và đủ ánh sáng.");
    return Array.from(result.descriptor);
  }
  document.getElementById("start-camera").addEventListener("click", openCamera);
  document.getElementById("register-face").addEventListener("click", async () => {
    try {
      const descriptor = await getDescriptor();
      const response = await fetch("/api/face",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({descriptor})});
      const data = await response.json();
      status.textContent = data.message;
    } catch(e) { status.textContent = e.message; }
  });
  document.getElementById("attendance-btn").addEventListener("click", async (ev) => {
    const btn = ev.currentTarget;
    btn.disabled = true;
    try {
      const descriptor = await getDescriptor();
      const response = await fetch("/api/attendance",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({descriptor})});
      const data = await response.json();
      status.textContent = data.message || "Có lỗi xảy ra.";
      if (data.ok) setTimeout(() => location.reload(), 1000);
    } catch(e) { status.textContent = e.message; }
    finally { btn.disabled = false; }
  });
})();
