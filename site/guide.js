"use strict";

const frames = [...document.querySelectorAll(".frame")];
const stages = document.querySelector("#stages");
const back = document.querySelector("#back");
const forward = document.querySelector("#forward");
const approve = document.querySelector("#approve");
const clarify = document.querySelector("#clarify");
let step = 0;
let revised = false;
let approved = false;

function show(index) {
  step = index;
  frames.forEach((frame, i) => {
    frame.hidden = i !== step;
    stages.children[i].disabled = i > 2 && !approved;
    stages.children[i].setAttribute("aria-pressed", String(i === step));
  });
  const units = [1, 3, 3, 6, 8][step] + (revised ? 3 : 0);
  document.querySelector("#units").textContent = units + (units === 1 ? " call unit" : " call units") + " of 32";
  document.querySelector("#counter").textContent = `Step ${step + 1} of ${frames.length} · ${frames[step].dataset.stage}`;
  back.disabled = step === 0;
  forward.disabled = step === 2 && !approved;
  forward.textContent = step === frames.length - 1 ? "Restart run" : "Next step";
  approve.setAttribute("aria-pressed", String(approved));
  approve.disabled = approved;
  clarify.hidden = revised;
  document.querySelector("#plan").textContent = (revised ? "Review B" : "Review A") +
    (approved ? " · approved" : " · awaiting approval");
  document.querySelector("#decision").textContent = approved ?
    "Approval recorded. Choose Next step to implement." : revised ?
    "You asked for a README note about the staging route. Shinobi refreshed the brief and Shogun added the note to the plan. Review B needs fresh approval." :
    "Approve this exact plan or ask for a README note as well.";
  document.querySelector("#extra").textContent = revised ? " Document the staging route in the README." : "";
  document.querySelector("#note").textContent = revised ? " The README now names the staging route." : "";
  document.querySelector("#accepted").textContent = revised ? " README.md:12 names /ready for staging." : "";
}

frames.forEach((frame, i) => {
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = frame.dataset.stage;
  button.addEventListener("click", () => show(i));
  stages.append(button);
});
back.addEventListener("click", () => show(step - 1));
forward.addEventListener("click", () => {
  if (step === frames.length - 1) revised = approved = false;
  show((step + 1) % frames.length);
});
approve.addEventListener("click", () => {
  approved = true;
  show(step);
  forward.focus();
});
clarify.addEventListener("click", () => {
  revised = true;
  approved = false;
  show(step);
  approve.focus();
});
show(0);
stages.hidden = document.querySelector(".playback").hidden = document.querySelector(".samples").hidden = false;

document.querySelectorAll("[data-copy]").forEach(button => {
  if (!navigator.clipboard) return;
  button.hidden = false;
  const label = button.textContent;
  let timer;
  button.addEventListener("click", async () => {
    const source = document.getElementById(button.dataset.copy);
    const status = document.querySelector("#copy-status");
    try {
      await navigator.clipboard.writeText(source.textContent.trim());
      button.textContent = "Copied";
      status.textContent = "Copied to clipboard.";
    } catch {
      const range = document.createRange();
      range.selectNodeContents(source);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      button.textContent = "Text selected";
      status.textContent = "Use the copy command to copy the selected text.";
    }
    clearTimeout(timer);
    timer = setTimeout(() => { button.textContent = label; status.textContent = ""; }, 2500);
  });
});
