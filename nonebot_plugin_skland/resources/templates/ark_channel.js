window.layoutArkChannel = maxHeight => {
  const page = document.querySelector(".ark-channel-page");
  const feed = page.querySelector(".ark-channel-feed");
  for (const heading of feed.querySelectorAll(".ark-channel-cover-caption > h2")) {
    // Keep oversized titles readable instead of clipping them on the cover.
    if (heading.parentElement.scrollHeight > heading.parentElement.clientHeight) {
      heading.closest("article").querySelector(".ark-channel-copy").prepend(heading);
    }
  }

  if (!page.classList.contains("ark-channel-detail") && feed.firstElementChild.matches(".ark-channel-card")) {
    const cards = Array.from(feed.children);
    const gap = parseFloat(getComputedStyle(feed).getPropertyValue("--ark-channel-gap"));
    const heights = cards.map(card => card.getBoundingClientRect().height);
    const bottoms = [0, 0];
    cards.forEach((card, index) => {
      const column = bottoms[1] < bottoms[0] ? 1 : 0;
      const top = bottoms[column] ? bottoms[column] + gap : 0;
      card.dataset.column = column;
      card.style.top = `${top}px`;
      bottoms[column] = top + heights[index];
    });
    feed.style.height = `${Math.max(...bottoms)}px`;
  }

  const height = Math.ceil(page.getBoundingClientRect().height);
  if (height > maxHeight) {
    // Scale the already laid-out sheet without changing wrapping or card positions.
    page.style.transformOrigin = "top left";
    page.style.transform = `scale(${maxHeight / height})`;
  }
};
