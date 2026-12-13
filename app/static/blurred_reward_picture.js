const BLUR_AS_SHARE_OF_PICTURE_WIDTH_BEFORE_FIRST_SOLVED_EXERCISE = 0.05;
const SHARPENING_CURVE_EXPONENT = 1.25;

function blurAsShareOfPictureWidth(exerciseCount, solvedExerciseCount) {
  const unsolvedShare = (exerciseCount - solvedExerciseCount) / exerciseCount;
  return BLUR_AS_SHARE_OF_PICTURE_WIDTH_BEFORE_FIRST_SOLVED_EXERCISE * unsolvedShare ** SHARPENING_CURVE_EXPONENT;
}

function blurPicture(picture) {
  const blurShare = blurAsShareOfPictureWidth(
    Number(picture.dataset.exerciseCount),
    Number(picture.dataset.solvedExerciseCount),
  );
  picture.style.filter = `blur(${blurShare * picture.clientWidth}px)`;
  picture.classList.remove("hidden-until-blurred");
}

const blurredPictures = document.querySelectorAll(".blurred-reward-picture");

for (const picture of blurredPictures) {
  if (picture.complete) {
    blurPicture(picture);
  } else {
    picture.addEventListener("load", () => blurPicture(picture));
  }
}

window.addEventListener("resize", () => blurredPictures.forEach(blurPicture));
