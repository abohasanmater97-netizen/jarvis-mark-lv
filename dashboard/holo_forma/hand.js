// Coordinates are normalized to the embedded surface, independent of DPI or web zoom.
const at = (x, y) => document.elementFromPoint(x * innerWidth, y * innerHeight);
function layer() {
  return document.querySelector("dialog[open]") || document.body;
}
const dot = document.createElement("div");
dot.id = "holo-dot";
window.formaPoint = (x, y, down) => {
  if (x < 0) {
    dot.remove();
    return;
  }
  if (dot.parentNode !== layer()) layer().append(dot);
  dot.classList.toggle("down", down);
  dot.style.left = x * innerWidth + "px";
  dot.style.top = y * innerHeight + "px";
};
window.formaScroll = (x, y, dy) => {
  let el = at(x, y);
  while (
    el &&
    !(
      el.scrollHeight > el.clientHeight &&
      /auto|scroll/.test(getComputedStyle(el).overflowY)
    )
  )
    el = el.parentElement;
  (el || document.scrollingElement).scrollTop += dy * innerHeight;
};
let keys,
  field,
  buffer = "",
  shift = false,
  arabic = false;
function keyboard(input) {
  keys?.remove();
  field = input;
  buffer = input.value;
  keys = document.createElement("section");
  keys.id = "holo-keys";
  layer().append(keys);
  draw();
}
function draw() {
  const type = field.type;
  const digits =
    ["number", "time", "date"].includes(type) ||
    ["decimal", "numeric"].includes(field.inputMode);
  const rows = digits
    ? ["12345", "67890", type === "time" ? ":" : type === "date" ? "-" : "."]
    : arabic
      ? ["1234567890", "ضصثقفغعهخحجد", "شسيبلاتنمكط", "ئءؤرلاىةوزظ", "أإآذ.-"]
      : ["1234567890", "qwertyuiop", "asdfghjkl", "zxcvbnm.-"];
  const display = document.createElement("output");
  display.textContent = buffer || "…";
  keys.replaceChildren(display);
  for (const chars of [
    ...rows,
    digits
      ? ["Clear", "⌫", "Cancel", "Done"]
      : [
          arabic ? "EN" : "عربي",
          "Shift",
          "Space",
          "Clear",
          "⌫",
          "Cancel",
          "Done",
        ],
  ]) {
    const row = document.createElement("div");
    for (const c of chars) {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = shift && c.length === 1 ? c.toUpperCase() : c;
      b.onpointerdown = (e) => e.preventDefault();
      b.onclick = () => {
        if (c === "Done") {
          let next = buffer;
          if (type === "time" && /^\d{3,4}$/.test(next))
            next = next.padStart(4, "0").replace(/(..)(..)/, "$1:$2");
          const setter = Object.getOwnPropertyDescriptor(
            Object.getPrototypeOf(field),
            "value",
          ).set;
          const old = field.value;
          setter.call(field, next);
          if (next && !field.value) {
            setter.call(field, old);
            display.textContent = "Check value · " + buffer;
            return;
          }
          field.dispatchEvent(new Event("input", { bubbles: true }));
          field.dispatchEvent(new Event("change", { bubbles: true }));
          field.blur();
          keys.remove();
        } else if (c === "Cancel") keys.remove();
        else {
          if (c === "EN" || c === "عربي") arabic = !arabic;
          else if (c === "Shift") shift = !shift;
          else if (c === "Clear") buffer = "";
          else if (c === "⌫") buffer = buffer.slice(0, -1);
          else buffer += c === "Space" ? " " : b.textContent;
          draw();
        }
      };
      row.append(b);
    }
    keys.append(row);
  }
}
window.formaTap = (x, y) => {
  const el = at(x, y);
  if (!el || el.disabled) return;
  if (keys?.isConnected && !keys.contains(el)) {
    keys.remove();
    return;
  }
  if (
    el.matches(
      "input:not([type=checkbox],[type=radio],[type=file],[type=range],[type=color]), textarea",
    ) &&
    !el.readOnly
  ) {
    el.focus({ preventScroll: true });
    keyboard(el);
  } else if (el.closest("button.grab")) {
    const handle = el.closest("button.grab");
    keys = document.createElement("section");
    keys.id = "holo-keys";
    layer().append(keys);
    for (const [label, key] of [
      ["↑  Earlier", "ArrowUp"],
      ["↓  Later", "ArrowDown"],
      ["Cancel", ""],
    ]) {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = label;
      b.onclick = () => {
        if (key)
          handle.dispatchEvent(
            new KeyboardEvent("keydown", { key, bubbles: true }),
          );
        keys.remove();
      };
      keys.append(b);
    }
  } else if (el.matches("select")) {
    keys = document.createElement("section");
    keys.id = "holo-keys";
    keys.style.maxHeight = "65vh";
    keys.style.overflow = "auto";
    for (const opt of el.options) {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = opt.text;
      b.disabled = opt.disabled;
      b.onclick = () => {
        el.value = opt.value;
        el.dispatchEvent(new Event("change", { bubbles: true }));
        keys.remove();
      };
      keys.append(b);
    }
    layer().append(keys);
  } else (el.closest("button, label, summary, a, [role=button]") || el).click();
};
