// Electron has no native window.prompt. Install before the translation wrapper.
window.prompt = (message, initial = "") => new Promise(resolve => {
  const box = document.createElement("dialog");
  box.className = "card";
  box.innerHTML = '<form method="dialog"><label><span></span><input style="display:block;width:100%;margin:16px 0" autofocus></label><div class="row"><button value="ok" class="primary">OK</button><button value="cancel">Cancel</button></div></form>';
  box.querySelector("span").textContent = message;
  const field = box.querySelector("input");
  field.value = initial;
  box.addEventListener("close", () => {
    box.remove();
    resolve(box.returnValue === "ok" ? field.value : null);
  }, {once:true});
  document.body.append(box);
  box.showModal();
  field.select();
});
