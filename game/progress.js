function simulation(path, body, stop) {
  const job = {path, stop};
  if (path === "/api/advance" && S) {
    job.start = Date.parse(S.date);
    job.end = Date.parse(body.to === "date" ? body.date : S.next?.date || S.year + "-12-30");
  }
  return job;
}

function showSimulation(job, data) {
  if (!job || document.getElementById("overlay").hidden) return;
  const el = document.getElementById("overlay-text");
  let label, value, total;
  if (data.phase) {
    label = data.phase + "…";
    value = data.number;
    total = 18;
  } else if (data.day && job.path !== "/api/season") {
    const day = new Date(data.day + "T12:00:00");
    label = "Simulating " + day.toLocaleDateString("en-GB", {day:"numeric",month:"short",year:"numeric"}) + "…";
    value = Date.parse(data.day) - job.start;
    total = job.end - job.start;
  } else return;
  if (!job.caption || !el.contains(job.caption)) {
    job.caption = document.createElement("div");
    el.replaceChildren(job.caption);
    if (total > 0) {
      job.bar = document.createElement("progress");
      job.bar.max = total;
      el.append(job.bar);
    }
    if (job.path === "/api/advance") {
      const button = document.createElement("button");
      button.textContent = "Stop after this day";
      button.onclick = () => {
        button.disabled = true;
        button.textContent = "Stopping after this day…";
        job.stop();
      };
      el.append(button);
    }
  }
  job.caption.textContent = label;
  if (job.bar) {
    job.bar.value = Math.max(0, value);
    job.bar.setAttribute("aria-label", label);
  }
}
