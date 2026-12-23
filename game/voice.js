// The saved career stays in IndexedDB. Only model files are downloaded.
const bookVoice = {
  worker:null, status:"", busy:false,
  update(text) {
    this.status = text;
    const el = document.querySelector(".story-status");
    if (el && localStorage.getItem("brfut-story-voice") !== "archive") el.textContent = text;
  },
  stop(message) {
    this.worker?.terminate();
    this.worker = null;
    this.busy = false;
    this.update(message);
    const button = document.getElementById("story-ai");
    if (button) button.textContent = "Narrate on this device";
  },
  async start() {
    if (this.busy) return this.stop("Narration stopped. Completed passages are saved.");
    if (!confirm("Download Qwen 2.5 3B for on-device narration? The first download takes several GB. Use Wi-Fi and a device with enough memory. Your story stays on this device.")) return;
    this.busy = true;
    document.getElementById("story-ai").textContent = "Stop narration";
    this.update("Preparing the narrator…");
    const fail = () => this.stop("The narrator is unavailable. You can still read the full first-person memoir.");
    try {
      const worker = this.worker = new Worker("/voice-worker.js?v=8dab928d9f8c", {type:"module"});
      worker.onerror = fail;
      let job, attempt;
      worker.onmessage = async ({data}) => {
        if (this.worker !== worker) return;
        if (data.failed) return fail();
        if (data.progress) return this.update(data.progress);
        try {
          if (!data.ready) {
            const answer = await api("/voice/check", {key:job.key,text:data.text,last:attempt >= job.tries});
            if (this.worker !== worker) return;
            if (!answer.retry) job = null;
          }
          if (!job) {
            job = await api("/voice/next", {});
            attempt = 0;
          }
          if (this.worker !== worker) return;
          if (!job || !document.querySelector(".story") || localStorage.getItem("brfut-story-voice") === "archive") {
            this.stop("");
            if (document.querySelector(".story")) await viewMyStory(true);
            return;
          }
          this.update("Narrating and checking each passage against the archive…");
          worker.postMessage({messages:job.messages,attempt:++attempt});
        } catch { fail(); }
      };
      worker.postMessage({init:true});
    } catch { fail(); }
  }
};
