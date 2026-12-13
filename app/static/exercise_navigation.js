function typedAnswerIsInProgress() {
  const focusedElement = document.activeElement;
  return focusedElement instanceof HTMLInputElement && focusedElement.value !== "";
}

document.addEventListener("keydown", (event) => {
  if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) {
    return;
  }
  if (typedAnswerIsInProgress()) {
    return;
  }
  if (event.key === "ArrowLeft") {
    document.querySelector("[data-previous-exercise]")?.click();
  }
  if (event.key === "ArrowRight") {
    document.querySelector("[data-next-exercise]")?.click();
  }
});
