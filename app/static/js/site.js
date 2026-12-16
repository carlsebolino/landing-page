// The links still work without JavaScript. Only swap the changing part of a screen.
const choices = [...document.querySelectorAll("[data-choice]")];

if (choices.length) {
  const panel = document.querySelector("[data-panel]");
  let pending;

  async function select(url, push) {
    pending?.abort();
    const params = new URL(url).searchParams;
    const choice = choices.find(link => {
      const [key, value] = new URLSearchParams(link.search).entries().next().value;
      return params.get(key) === value;
    }) ?? choices[0];
    if (choice.hasAttribute("aria-current")) return;

    // The preview fields are shared by all three contribution types.
    if (panel) {
      const controller = new AbortController();
      pending = controller;
      try {
        const response = await fetch(url, { signal: controller.signal });
        if (!response.ok || response.redirected) throw new Error("Selection unavailable");
        const html = new DOMParser().parseFromString(await response.text(), "text/html");
        if (controller.signal.aborted) return;
        const focus = panel.contains(document.activeElement) && document.activeElement.id;
        panel.replaceChildren(...html.querySelector("[data-panel]").childNodes);
        if (focus) document.getElementById(focus)?.focus({ preventScroll: true });
      } catch {
        if (!controller.signal.aborted) location.assign(url);
        return;
      }
    }

    if (push) history.pushState(null, "", url);
    for (const link of choices) link.removeAttribute("aria-current");
    choice.setAttribute("aria-current", "true");
  }

  document.addEventListener("click", event => {
    if (event.defaultPrevented || event.button !== 0 || event.altKey ||
        event.ctrlKey || event.metaKey || event.shiftKey) return;
    const link = event.target.closest("a[data-choice], a[data-step]");
    if (!link) return;
    event.preventDefault();
    select(link.href, true);
  });
  window.addEventListener("popstate", () => select(location.href, false));
}
