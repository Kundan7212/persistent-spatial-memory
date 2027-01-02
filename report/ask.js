// What report/ask.py adds to the page of `psm serve`: example questions, arrow keys, the limit on the
// bar and the state of the places. The questions go to the same server, which gives the same answers.
const EXAMPLES = /*EXAMPLES*/[], LIMITS = /*LIMITS*/{};
const NAMES = { same_object: "Same object?", left_right: "Left or right?", last_seen: "Last seen?" };
const STATES = { observed_now: "in view now", remembered: "remembered", refuted: "last place seen empty" };
const made = (tag, name, words = "") => Object.assign(document.createElement(tag), { className: name, textContent: words });

const examples = made("div", "examples", "Examples from this clip:");
examples.append(...EXAMPLES.map(q => {
  const b = made("button", "", `${NAMES[q.type]} ${q.said}`);
  b.onclick = async () => {
    if (room !== q.room) { $("room").value = q.room; await enter(); }
    at = frames.findLastIndex(f => f.t <= q.t);
    picked = q.box_b ? { A: q.box_a, B: q.box_b } : { A: q.box_a };
    $("system").value = "ours";
    show();
    await ask(q.type);
  };
  return b;
}));
const head = made("header", "");
document.querySelector("main").prepend(head);
head.append(...document.querySelectorAll("main > h1, main > p"), ...(EXAMPLES.length ? [examples] : []));

const steps = made("div", "steps"), back = made("button", "", "◀"), on = made("button", "", "▶");
back.ariaLabel = "Previous frame"; on.ariaLabel = "Next frame";
const go = by => { at = Math.max(0, Math.min(frames.length - 1, at + by)); show(); };
back.onclick = () => go(-1); on.onclick = () => go(1);
$("time").before(steps);
steps.append(back, $("time"), on);
document.addEventListener("keydown", e => {
  if (!["ArrowLeft", "ArrowRight"].includes(e.key) || /INPUT|SELECT/.test(e.target.tagName)) return;
  e.preventDefault();
  go(e.key === "ArrowLeft" ? -1 : 1);
});

const limit = made("b", ""), states = made("div", "states");
$("sure").after(limit);
$("why").before(states);
ask = async type => {  // as in serve.html, and it also shows the limit and the states
  const system = $("system").value, body = { room, type, t: frames[at].t, box_a: picked.A, system };
  if (type !== "last_seen") body.box_b = picked.B;
  const reply = await fetch("/ask", { method: "POST", body: JSON.stringify(body) }), a = await reply.json();
  $("value").classList.toggle("not", !reply.ok || a.value === "unknown");
  limit.style.left = `${100 * LIMITS[system]}%`;
  limit.dataset.words = `answers above ${Math.round(100 * LIMITS[system])}%`;
  const seen = Object.entries(reply.ok ? a.location_status : {});
  states.replaceChildren(...seen.map(([k, v]) => made("span", v, `${k.toUpperCase()}: ${STATES[v]}`)));
  if (!reply.ok) return tell("Refused", 0, a.error);
  const turned = a.value === "unknown" && a.confidence >= LIMITS[system];
  const why = a.in_words + (turned ? " It is not said, because the best explanation says otherwise." : "");
  tell(typeof a.value === "string" ? a.value : `in ${a.value.frame_id}`, a.confidence, why, a.evidence);
};
