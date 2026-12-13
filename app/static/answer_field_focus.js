// On a touch screen a focused field opens the on-screen keyboard, which covers the exercise
// before the child has read it. So the field is focused only where typing needs no such keyboard.
const deviceIsUsedWithMouse = window.matchMedia("(hover: hover) and (pointer: fine)").matches;

if (deviceIsUsedWithMouse) {
  document.querySelector("[data-answer-field]")?.focus();
}
