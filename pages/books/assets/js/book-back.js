const bookBack = document.querySelector(".book-back");
const catalogue = new URL(bookBack.href);
const previous = document.referrer && new URL(document.referrer);

if (previous && previous.origin === catalogue.origin &&
    previous.pathname.replace(/index\.html$/, "") === catalogue.pathname.replace(/index\.html$/, "")) {
  if (previous.searchParams.get("view") === "map") {
    catalogue.searchParams.set("view", "map");
    bookBack.href = catalogue.href;
    bookBack.textContent = "← Back to map";
  }

  // Restore the catalogue's scroll position when it is the previous history entry.
  bookBack.addEventListener("click", (event) => {
    if (event.button || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    if (history.length > 1) {
      event.preventDefault();
      history.back();
    }
  });
}
