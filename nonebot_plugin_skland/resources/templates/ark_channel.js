window.paginateArkChannel = maxHeight => {
  const output = document.getElementById("ark-channel-pages");
  const template = document.getElementById("ark-channel-page-template");
  const source = document.getElementById("ark-channel-source").content;
  const pages = [];
  let segmenter;

  function newPage() {
    const element = template.content.firstElementChild.cloneNode(true);
    output.replaceChildren(element);
    const feed = element.querySelector(".ark-channel-feed");
    const gap = parseFloat(getComputedStyle(feed).getPropertyValue("--ark-channel-gap"));
    const inset = feed.getBoundingClientRect().top - element.getBoundingClientRect().top;
    const limit = Math.floor(maxHeight - inset - parseFloat(getComputedStyle(element).paddingBottom));
    pages.push(element);
    return { feed, gap, limit, bottoms: element.classList.contains("ark-channel-detail") ? [0] : [0, 0] };
  }

  function put(page, card, column, top) {
    card.dataset.column = column;
    card.style.top = `${top}px`;
    page.feed.append(card);
  }

  function recordBottom(page, column, bottom) {
    page.bottoms[column] = bottom;
    page.feed.style.height = `${Math.max(...page.bottoms)}px`;
  }

  function placeWhole(page, card) {
    const column = page.bottoms[1] < page.bottoms[0] ? 1 : 0;
    const top = page.bottoms[column] ? page.bottoms[column] + page.gap : 0;
    put(page, card, column, top);
    const heading = card.querySelector(".ark-channel-cover-caption > h2");
    // An oversized title belongs in the pageable copy rather than clipping on the cover.
    if (heading && heading.parentElement.scrollHeight > heading.parentElement.clientHeight) {
      card.querySelector(".ark-channel-copy").prepend(heading);
    }
    const bottom = top + card.getBoundingClientRect().height;
    if (bottom <= page.limit) {
      recordBottom(page, column, bottom);
      return true;
    }
    card.remove();
    return false;
  }

  let page = newPage();

  function splitCard(card) {
    const [header, , copy, ...illustrations] = card.children;
    const parts = [...copy.children];
    copy.replaceChildren();
    for (const illustration of illustrations) illustration.remove();
    let fragment = card;
    let body = copy;
    put(page, fragment, 0, 0);
    const fits = () => fragment.getBoundingClientRect().height <= page.limit;

    function finishFragment() {
      if (!body.firstElementChild) body.remove();
      recordBottom(page, 0, fragment.getBoundingClientRect().height);
    }

    function continueCard() {
      finishFragment();
      fragment = card.cloneNode(false);
      body = copy.cloneNode(false);
      const bar = header.cloneNode(true);
      bar.querySelector(".ark-channel-continuation").hidden = false;
      fragment.append(bar, body);
      page = newPage();
      put(page, fragment, 0, 0);
    }

    function fitText(piece, text, start) {
      // Probe short prefixes first, rather than repeatedly laying out the whole remainder.
      const fitsThrough = end => {
        piece.textContent = text.slice(start, end);
        return fits();
      };
      let low = start;
      let high = Math.min(text.length, start + 256);
      while (fitsThrough(high)) {
        low = high;
        if (low === text.length) return low;
        high = Math.min(text.length, start + (high - start) * 2);
      }
      while (high - low > 1) {
        const middle = low + Math.floor((high - low) / 2);
        if (fitsThrough(middle)) low = middle;
        else high = middle;
      }
      segmenter ??= new Intl.Segmenter(undefined, { granularity: "grapheme" });
      const end = segmenter.segment(text).containing(low).index;
      piece.textContent = text.slice(start, end);
      return end;
    }

    function splitBlock(block) {
      let line = block.cloneNode(false);
      body.append(line);
      function continueBlock() {
        if (!line.firstChild) line.remove();
        continueCard();
        line = block.cloneNode(false);
        body.append(line);
      }

      // The template emits text, runs with a single text child, and atomic images/line breaks.
      for (const node of [...block.childNodes]) {
        line.append(node);
        if (fits()) continue;
        node.remove();
        const text = node.nodeType === Node.TEXT_NODE ||
          (node.childNodes.length === 1 && node.firstChild.nodeType === Node.TEXT_NODE)
          ? node.textContent : null;
        if (!text) {
          continueBlock();
          line.append(node);
          continue;
        }
        for (let start = 0; start < text.length;) {
          const piece = node.cloneNode(false);
          line.append(piece);
          let end = fitText(piece, text, start);
          if (end === start) {
            piece.remove();
            continueBlock();
            line.append(piece);
            end = fitText(piece, text, start);
            if (end === start) throw new Error("Channel text does not fit a blank sheet");
          }
          start = end;
          if (start < text.length) continueBlock();
        }
      }
    }

    // The leading media on each card is bounded; the copy can flow across sheets.
    for (const part of parts) {
      body.append(part);
      if (fits()) continue;
      part.remove();
      splitBlock(part);
    }
    // Gallery images are indivisible and follow the copy in their original order.
    for (const illustration of illustrations) {
      fragment.append(illustration);
      if (fits()) continue;
      illustration.remove();
      continueCard();
      fragment.append(illustration);
    }
    finishFragment();
  }

  if (source.firstElementChild.matches(".ark-channel-empty")) {
    page.feed.append(source.firstElementChild);
  } else {
    while (source.firstElementChild) {
      const card = source.firstElementChild;
      if (placeWhole(page, card)) continue;
      if (page.feed.childElementCount) {
        page = newPage();
        if (placeWhole(page, card)) continue;
      }
      splitCard(card);
    }
  }

  for (const [index, element] of pages.entries()) {
    const label = element.querySelector(".ark-channel-sheet-number");
    if (pages.length > 1) {
      label.textContent = `第 ${index + 1} / ${pages.length} 张`;
      label.hidden = false;
    }
  }
  output.replaceChildren();
  window.showArkChannelPage = index => {
    const element = pages[index];
    if (output.firstElementChild === element) return;
    output.querySelectorAll("img[src]").forEach(image => image.removeAttribute("src"));
    output.replaceChildren(element);
    // Load and decode only the current sheet's assets; dimensions are reserved by CSS.
    element.querySelectorAll("img[data-src]").forEach(image => image.setAttribute("src", image.dataset.src));
  };
  return pages.length;
};
