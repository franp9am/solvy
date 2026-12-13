const SVG_NAMESPACE = "http://www.w3.org/2000/svg";
const SNAP_DISTANCE_PX = 12;
const HALF_LENGTH_OF_DRAWN_LINE_CM = 200;
const GIVEN_POINT_CROSS_ARM_CM = 0.1;
const DRAWN_POINT_RADIUS_CM = 0.06;
const DRAWN_LABEL_OFFSET_CM = 0.15;
const PICKED_POSITION_RADIUS_CM = 0.14;
const SNAP_MARKER_RADIUS_CM = 0.18;
const SMALLEST_USABLE_LENGTH_CM = 0.000001;

const widget = document.querySelector("[data-construction]");
const paper = widget.querySelector("[data-construction-paper]");
const hint = widget.querySelector("[data-construction-hint]");
const answerInput = widget.querySelector("[data-construction-answer]");
const given = JSON.parse(widget.querySelector("[data-construction-given]").textContent);
const storageKey = `construction:${widget.dataset.construction}`;

const TOOLS = {
  point: {
    picks: [{ picked: "position", hint: "Klikni tam, kde má být bod." }],
    shapesFromPicks: () => [],
  },
  line: {
    picks: [
      { picked: "position", hint: "Klikni na první bod přímky." },
      { picked: "position", hint: "Klikni na druhý bod přímky." },
    ],
    shapesFromPicks: ([firstPosition, secondPosition]) => [
      { kind: "line", start: firstPosition, end: secondPosition },
    ],
  },
  perpendicular: {
    picks: [
      { picked: "line", hint: "Klikni na přímku, ke které má být kolmice kolmá." },
      { picked: "position", hint: "Klikni na bod, kterým má kolmice procházet." },
    ],
    shapesFromPicks: ([line, position]) => [
      {
        kind: "line",
        start: position,
        end: {
          x: position.x - (line.end.y - line.start.y),
          y: position.y + (line.end.x - line.start.x),
        },
      },
    ],
  },
  parallel: {
    picks: [
      { picked: "line", hint: "Klikni na přímku, se kterou má být rovnoběžná." },
      { picked: "position", hint: "Klikni na bod, kterým má rovnoběžka procházet." },
    ],
    shapesFromPicks: ([line, position]) => [
      {
        kind: "line",
        start: position,
        end: {
          x: position.x + (line.end.x - line.start.x),
          y: position.y + (line.end.y - line.start.y),
        },
      },
    ],
  },
  circle: {
    picks: [
      { picked: "position", hint: "Klikni na střed kružnice." },
      { picked: "position", hint: "Klikni na bod, kterým má kružnice procházet." },
    ],
    shapesFromPicks: ([center, positionOnCircle]) => [
      { kind: "circle", center: center, radius: distanceBetween(center, positionOnCircle) },
    ],
  },
  circleWithRadiusInCm: {
    picks: [{ picked: "position", hint: "Klikni na střed kružnice. Potom napíšeš její poloměr v centimetrech." }],
    shapesFromPicks: ([center]) => {
      const typedRadius = (window.prompt("Poloměr kružnice v centimetrech:") ?? "").replace(",", ".");
      const radius = Number.parseFloat(typedRadius);
      return Number.isFinite(radius) && radius > 0 ? [{ kind: "circle", center: center, radius: radius }] : [];
    },
  },
  compass: {
    picks: [
      { picked: "position", hint: "Nabíráš délku do kružítka: klikni na její první bod." },
      { picked: "position", hint: "Klikni na druhý bod délky." },
      { picked: "position", hint: "Klikni na střed kružnice s touto délkou jako poloměrem." },
    ],
    shapesFromPicks: ([lengthStart, lengthEnd, center]) => [
      { kind: "circle", center: center, radius: distanceBetween(lengthStart, lengthEnd) },
    ],
  },
  midpoint: {
    picks: [
      { picked: "position", hint: "Klikni na první krajní bod úsečky." },
      { picked: "position", hint: "Klikni na druhý krajní bod úsečky." },
    ],
    shapesFromPicks: ([firstPosition, secondPosition]) => [
      {
        kind: "point",
        position: {
          x: (firstPosition.x + secondPosition.x) / 2,
          y: (firstPosition.y + secondPosition.y) / 2,
        },
      },
    ],
  },
  label: {
    picks: [{ picked: "position", hint: "Klikni na bod, který chceš pojmenovat." }],
    shapesFromPicks: ([position]) => {
      const name = (window.prompt("Jak se má bod jmenovat?") ?? "").trim();
      return name === "" ? [] : [{ kind: "label", position: position, name: name }];
    },
  },
};
const TRACE_TOOL_NAME = "trace";
const TRACE_HINT = "Klikej postupně na vrcholy výsledného útvaru. Nakonec klikni znovu na první vrchol.";

const givenShapes = [
  ...given.points.map((point) => ({ kind: "point", position: point.position })),
  ...given.lines.map((line) => ({ kind: "line", start: line.start, end: line.end, extent: line.extent })),
  ...given.circles.map((circle) => ({ kind: "circle", center: circle.center, radius: circle.radius_cm })),
];
let drawingSteps = JSON.parse(sessionStorage.getItem(storageKey) ?? "[]");
let selectedToolName = "line";
let picksOfUnfinishedStep = [];
const snapMarker = svgElement("circle", { class: "snap-marker", r: SNAP_MARKER_RADIUS_CM, visibility: "hidden" });

function distanceBetween(first, second) {
  return Math.hypot(first.x - second.x, first.y - second.y);
}

function unitDirectionOfLine(line) {
  const length = distanceBetween(line.start, line.end);
  return { x: (line.end.x - line.start.x) / length, y: (line.end.y - line.start.y) / length };
}

function distanceFromStartAlongLine(position, line) {
  const direction = unitDirectionOfLine(line);
  return (position.x - line.start.x) * direction.x + (position.y - line.start.y) * direction.y;
}

function positionAlongLine(line, distanceFromStart) {
  const direction = unitDirectionOfLine(line);
  return { x: line.start.x + distanceFromStart * direction.x, y: line.start.y + distanceFromStart * direction.y };
}

function distanceFromStartKeptWithinExtent(line, distanceFromStart) {
  if (line.extent === "ray") {
    return Math.max(0, distanceFromStart);
  }
  if (line.extent === "segment") {
    return Math.min(Math.max(0, distanceFromStart), distanceBetween(line.start, line.end));
  }
  return distanceFromStart;
}

function footOnLineIgnoringExtent(position, line) {
  return positionAlongLine(line, distanceFromStartAlongLine(position, line));
}

function nearestPositionOnLine(position, line) {
  const distanceFromStart = distanceFromStartAlongLine(position, line);
  return positionAlongLine(line, distanceFromStartKeptWithinExtent(line, distanceFromStart));
}

function positionIsWithinExtentOfCurve(position, curve) {
  if (curve.kind !== "line") {
    return true;
  }
  const distanceFromStart = distanceFromStartAlongLine(position, curve);
  const keptWithinExtent = distanceFromStartKeptWithinExtent(curve, distanceFromStart);
  return Math.abs(distanceFromStart - keptWithinExtent) < SMALLEST_USABLE_LENGTH_CM;
}

function nearestPositionOnCircle(position, circle) {
  const distanceFromCenter = distanceBetween(position, circle.center);
  if (distanceFromCenter < SMALLEST_USABLE_LENGTH_CM) {
    return { x: circle.center.x + circle.radius, y: circle.center.y };
  }
  const scale = circle.radius / distanceFromCenter;
  return {
    x: circle.center.x + (position.x - circle.center.x) * scale,
    y: circle.center.y + (position.y - circle.center.y) * scale,
  };
}

function nearestPositionOnCurve(position, curve) {
  return curve.kind === "line" ? nearestPositionOnLine(position, curve) : nearestPositionOnCircle(position, curve);
}

function intersectionsOfTwoLines(first, second) {
  const firstDirection = unitDirectionOfLine(first);
  const secondDirection = unitDirectionOfLine(second);
  const crossOfDirections = firstDirection.x * secondDirection.y - firstDirection.y * secondDirection.x;
  if (Math.abs(crossOfDirections) < SMALLEST_USABLE_LENGTH_CM) {
    return [];
  }
  const distanceAlongFirst =
    ((second.start.x - first.start.x) * secondDirection.y - (second.start.y - first.start.y) * secondDirection.x) /
    crossOfDirections;
  return [
    {
      x: first.start.x + distanceAlongFirst * firstDirection.x,
      y: first.start.y + distanceAlongFirst * firstDirection.y,
    },
  ];
}

function intersectionsOfLineAndCircle(line, circle) {
  const direction = unitDirectionOfLine(line);
  const footOfCenter = footOnLineIgnoringExtent(circle.center, line);
  const squaredHalfChord = circle.radius ** 2 - distanceBetween(footOfCenter, circle.center) ** 2;
  if (squaredHalfChord < 0) {
    return [];
  }
  const halfChord = Math.sqrt(squaredHalfChord);
  return [
    { x: footOfCenter.x - halfChord * direction.x, y: footOfCenter.y - halfChord * direction.y },
    { x: footOfCenter.x + halfChord * direction.x, y: footOfCenter.y + halfChord * direction.y },
  ];
}

function intersectionsOfTwoCircles(first, second) {
  const distanceOfCenters = distanceBetween(first.center, second.center);
  if (distanceOfCenters < SMALLEST_USABLE_LENGTH_CM) {
    return [];
  }
  const distanceFromFirstCenterToChord =
    (distanceOfCenters ** 2 + first.radius ** 2 - second.radius ** 2) / (2 * distanceOfCenters);
  const towardsSecondCenter = unitDirectionOfLine({ start: first.center, end: second.center });
  const chordMiddle = {
    x: first.center.x + distanceFromFirstCenterToChord * towardsSecondCenter.x,
    y: first.center.y + distanceFromFirstCenterToChord * towardsSecondCenter.y,
  };
  const commonChord = {
    start: chordMiddle,
    end: { x: chordMiddle.x - towardsSecondCenter.y, y: chordMiddle.y + towardsSecondCenter.x },
  };
  return intersectionsOfLineAndCircle(commonChord, first);
}

function intersectionsOfCurves(first, second) {
  if (first.kind === "line" && second.kind === "line") {
    return intersectionsOfTwoLines(first, second);
  }
  if (first.kind === "circle" && second.kind === "circle") {
    return intersectionsOfTwoCircles(first, second);
  }
  return first.kind === "line" ? intersectionsOfLineAndCircle(first, second) : intersectionsOfLineAndCircle(second, first);
}

function allShapes() {
  return givenShapes.concat(drawingSteps.flat());
}

function curves() {
  return allShapes().filter((shape) => shape.kind === "line" || shape.kind === "circle");
}

function pointPositions() {
  return allShapes()
    .filter((shape) => shape.kind === "point")
    .map((point) => point.position);
}

function intersectionsOfAllCurves() {
  const allCurves = curves();
  const intersections = [];
  for (let first = 0; first < allCurves.length; first++) {
    for (let second = first + 1; second < allCurves.length; second++) {
      const onBothWholeCurves = intersectionsOfCurves(allCurves[first], allCurves[second]);
      intersections.push(
        ...onBothWholeCurves.filter(
          (position) =>
            positionIsWithinExtentOfCurve(position, allCurves[first]) &&
            positionIsWithinExtentOfCurve(position, allCurves[second]),
        ),
      );
    }
  }
  return intersections;
}

function paperPositionOfPointer(event) {
  const position = new DOMPoint(event.clientX, event.clientY).matrixTransform(paper.getScreenCTM().inverse());
  return { x: position.x, y: position.y };
}

function snapDistanceCm() {
  return SNAP_DISTANCE_PX / paper.getScreenCTM().a;
}

function nearestWithinSnapDistance(candidatePositions, pointerPosition) {
  let nearest = null;
  for (const candidate of candidatePositions) {
    const distance = distanceBetween(candidate, pointerPosition);
    if (distance <= snapDistanceCm() && (nearest === null || distance < distanceBetween(nearest, pointerPosition))) {
      nearest = candidate;
    }
  }
  return nearest;
}

function positionSnappedToDrawing(pointerPosition) {
  const pickedPositions = picksOfUnfinishedStep.filter((pick) => pick.picked === "position").map((pick) => pick.value);
  const positionsOnCurves = curves().map((curve) => nearestPositionOnCurve(pointerPosition, curve));
  return (
    nearestWithinSnapDistance(pointPositions().concat(pickedPositions), pointerPosition) ??
    nearestWithinSnapDistance(intersectionsOfAllCurves(), pointerPosition) ??
    nearestWithinSnapDistance(positionsOnCurves, pointerPosition) ??
    pointerPosition
  );
}

function lineNearPointer(pointerPosition) {
  const lines = allShapes().filter((shape) => shape.kind === "line");
  const nearestPositions = lines.map((line) => nearestPositionOnLine(pointerPosition, line));
  const nearest = nearestWithinSnapDistance(nearestPositions, pointerPosition);
  return nearest === null ? null : lines[nearestPositions.indexOf(nearest)];
}

function positionsCoincide(first, second) {
  return distanceBetween(first, second) < SMALLEST_USABLE_LENGTH_CM;
}

function pointsNotYetDrawnAt(positions) {
  const drawnPositions = pointPositions();
  const newPoints = [];
  for (const position of positions) {
    if (!drawnPositions.concat(newPoints.map((point) => point.position)).some((drawn) => positionsCoincide(drawn, position))) {
      newPoints.push({ kind: "point", position: position });
    }
  }
  return newPoints;
}

function labelsNotReplacedByLaterOnes() {
  const labels = drawingSteps.flat().filter((shape) => shape.kind === "label");
  return labels.filter(
    (label, order) => !labels.slice(order + 1).some((later) => positionsCoincide(later.position, label.position)),
  );
}

function shapeCannotBeDrawn(shape) {
  if (shape.kind === "line") {
    return positionsCoincide(shape.start, shape.end);
  }
  if (shape.kind === "circle") {
    return shape.radius < SMALLEST_USABLE_LENGTH_CM;
  }
  return false;
}

function pickExpectedNext() {
  return TOOLS[selectedToolName].picks[picksOfUnfinishedStep.length];
}

function finishStepWithShapes(shapes) {
  const pickedPositions = picksOfUnfinishedStep.filter((pick) => pick.picked === "position").map((pick) => pick.value);
  picksOfUnfinishedStep = [];
  if (shapes.some(shapeCannotBeDrawn)) {
    showDrawing("Ty dva body leží na stejném místě. Zkus to znovu.");
    return;
  }
  const stepShapes = pointsNotYetDrawnAt(pickedPositions).concat(shapes);
  if (stepShapes.length > 0) {
    drawingSteps.push(stepShapes);
    sessionStorage.setItem(storageKey, JSON.stringify(drawingSteps));
  }
  showDrawing();
}

function addPickOfSelectedTool(pointerPosition) {
  const expected = pickExpectedNext();
  const value = expected.picked === "line" ? lineNearPointer(pointerPosition) : positionSnappedToDrawing(pointerPosition);
  if (value === null) {
    return;
  }
  picksOfUnfinishedStep.push({ picked: expected.picked, value: value });
  if (picksOfUnfinishedStep.length < TOOLS[selectedToolName].picks.length) {
    showDrawing();
    return;
  }
  finishStepWithShapes(TOOLS[selectedToolName].shapesFromPicks(picksOfUnfinishedStep.map((pick) => pick.value)));
}

function addTracedVertex(pointerPosition) {
  const position = positionSnappedToDrawing(pointerPosition);
  const tracedVertices = picksOfUnfinishedStep.map((pick) => pick.value);
  const closesPolygon = tracedVertices.length >= 3 && positionsCoincide(position, tracedVertices[0]);
  if (closesPolygon) {
    finishStepWithShapes([{ kind: "polygon", vertices: tracedVertices }]);
    return;
  }
  if (!tracedVertices.some((vertex) => positionsCoincide(vertex, position))) {
    picksOfUnfinishedStep.push({ picked: "position", value: position });
  }
  showDrawing();
}

function undoLastStep() {
  if (picksOfUnfinishedStep.length > 0) {
    picksOfUnfinishedStep = [];
  } else {
    drawingSteps.pop();
    sessionStorage.setItem(storageKey, JSON.stringify(drawingSteps));
  }
  showDrawing();
}

function selectTool(toolName) {
  selectedToolName = toolName;
  picksOfUnfinishedStep = [];
  for (const button of widget.querySelectorAll("[data-tool]")) {
    button.setAttribute("aria-pressed", String(button.dataset.tool === toolName));
  }
  showDrawing();
}

function svgElement(name, attributes) {
  const element = document.createElementNS(SVG_NAMESPACE, name);
  for (const [attribute, value] of Object.entries(attributes)) {
    element.setAttribute(attribute, value);
  }
  return element;
}

function svgOfLine(line, cssClass) {
  const beginsInStart = line.extent === "ray" || line.extent === "segment";
  const drawnStart = beginsInStart ? line.start : positionAlongLine(line, -HALF_LENGTH_OF_DRAWN_LINE_CM);
  const drawnEnd = line.extent === "segment" ? line.end : positionAlongLine(line, HALF_LENGTH_OF_DRAWN_LINE_CM);
  return svgElement("line", { class: cssClass, x1: drawnStart.x, y1: drawnStart.y, x2: drawnEnd.x, y2: drawnEnd.y });
}

function svgOfGivenCircle(circle) {
  return svgElement("circle", { class: "given-line", cx: circle.center.x, cy: circle.center.y, r: circle.radius_cm });
}

function svgOfGivenPoint(point) {
  const { x, y } = point.position;
  const arm = GIVEN_POINT_CROSS_ARM_CM;
  return svgElement("path", {
    class: "given-point",
    d: `M ${x - arm} ${y - arm} L ${x + arm} ${y + arm} M ${x - arm} ${y + arm} L ${x + arm} ${y - arm}`,
  });
}

function svgOfLabel(labelled) {
  const label = svgElement("text", { class: "given-label", x: labelled.label_position.x, y: labelled.label_position.y });
  label.textContent = labelled.label;
  return label;
}

function svgOfDrawnLabel(label) {
  const text = svgElement("text", {
    class: "drawn-label",
    x: label.position.x + DRAWN_LABEL_OFFSET_CM,
    y: label.position.y - DRAWN_LABEL_OFFSET_CM,
  });
  text.textContent = label.name;
  return text;
}

function svgOfDrawnShape(shape) {
  if (shape.kind === "line") {
    return svgOfLine(shape, "drawn-curve");
  }
  if (shape.kind === "circle") {
    return svgElement("circle", { class: "drawn-curve", cx: shape.center.x, cy: shape.center.y, r: shape.radius });
  }
  if (shape.kind === "polygon") {
    const corners = shape.vertices.map((vertex) => `${vertex.x},${vertex.y}`).join(" ");
    return svgElement("polygon", { class: "traced-polygon", points: corners });
  }
  return svgElement("circle", { class: "drawn-point", cx: shape.position.x, cy: shape.position.y, r: DRAWN_POINT_RADIUS_CM });
}

function svgOfPick(pick) {
  if (pick.picked === "line") {
    return svgOfLine(pick.value, "picked-line");
  }
  return svgElement("circle", { class: "picked-position", cx: pick.value.x, cy: pick.value.y, r: PICKED_POSITION_RADIUS_CM });
}

function svgOfUnfinishedTrace() {
  const corners = picksOfUnfinishedStep.map((pick) => `${pick.value.x},${pick.value.y}`).join(" ");
  return svgElement("polyline", { class: "traced-polygon", points: corners });
}

function showDrawing(messageInsteadOfToolHint) {
  const drawnShapes = drawingSteps.flat();
  paper.replaceChildren(
    ...drawnShapes.filter((shape) => shape.kind === "line" || shape.kind === "circle").map(svgOfDrawnShape),
    ...drawnShapes.filter((shape) => shape.kind === "polygon").map(svgOfDrawnShape),
    ...given.lines.map((line) => svgOfLine(line, "given-line")),
    ...given.circles.map(svgOfGivenCircle),
    ...(selectedToolName === TRACE_TOOL_NAME ? [svgOfUnfinishedTrace()] : []),
    ...drawnShapes.filter((shape) => shape.kind === "point").map(svgOfDrawnShape),
    ...given.points.map(svgOfGivenPoint),
    ...given.points.concat(given.lines, given.circles).map(svgOfLabel),
    ...labelsNotReplacedByLaterOnes().map(svgOfDrawnLabel),
    ...picksOfUnfinishedStep.map(svgOfPick),
    snapMarker,
  );
  const toolHint = selectedToolName === TRACE_TOOL_NAME ? TRACE_HINT : pickExpectedNext().hint;
  hint.textContent = messageInsteadOfToolHint ?? toolHint;
}

function moveSnapMarker(event) {
  const expectsPosition = selectedToolName === TRACE_TOOL_NAME || pickExpectedNext().picked === "position";
  if (!expectsPosition) {
    snapMarker.setAttribute("visibility", "hidden");
    return;
  }
  const position = positionSnappedToDrawing(paperPositionOfPointer(event));
  snapMarker.setAttribute("cx", position.x);
  snapMarker.setAttribute("cy", position.y);
  snapMarker.setAttribute("visibility", "visible");
}

function putTracedPolygonsIntoAnswer(event) {
  const tracedPolygons = drawingSteps.flat().filter((shape) => shape.kind === "polygon");
  if (tracedPolygons.length === 0) {
    event.preventDefault();
    showDrawing("Nejdřív výsledný útvar obtáhni nástrojem Obtáhnout.");
    return;
  }
  answerInput.value = JSON.stringify(tracedPolygons.map((polygon) => ({ vertices: polygon.vertices })));
}

paper.addEventListener("click", (event) => {
  const pointerPosition = paperPositionOfPointer(event);
  if (selectedToolName === TRACE_TOOL_NAME) {
    addTracedVertex(pointerPosition);
  } else {
    addPickOfSelectedTool(pointerPosition);
  }
});
paper.addEventListener("pointermove", moveSnapMarker);
paper.addEventListener("pointerleave", () => snapMarker.setAttribute("visibility", "hidden"));
for (const button of widget.querySelectorAll("[data-tool]")) {
  button.addEventListener("click", () => selectTool(button.dataset.tool));
}
widget.querySelector("[data-undo]").addEventListener("click", undoLastStep);
widget.closest("form").addEventListener("submit", putTracedPolygonsIntoAnswer);
selectTool(selectedToolName);
