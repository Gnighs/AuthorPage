const viewerUrl = document.currentScript.src;
const pdfJsScriptPath = new URL("../vendor/pdfjs/pdf.min.js", viewerUrl).href;
const pdfJsWorkerPath = new URL("../vendor/pdfjs/pdf.worker.min.js", viewerUrl).href;
const maxPdfOutputScale = 4;
const mobilePdfOutputScale = 4;
const minPdfZoom = 0.5;
const maxPdfZoom = 3;
const pdfZoomStep = 0.1;
const pdfRenderStatusDelay = 1200;
let activePdfViewerId = 0;
let pdfRenderSequence = 0;
let pdfJsLoadPromise = null;

function documentViewer(file) {
  const article = document.createElement("article");
  article.className = "archive-document-viewer";

  if (localFileProtocol) {
    const frame = document.createElement("iframe");
    frame.className = "archive-pdf-frame";
    frame.src = directFileHref(file);
    frame.title = `${plainText(file.title)} PDF`;
    article.append(frame);
    return article;
  }

  article.setAttribute("aria-busy", "true");

  const status = document.createElement("div");
  status.className = "archive-pdf-status";
  status.textContent = "Loading PDF";

  const toolbar = document.createElement("div");
  toolbar.className = "archive-pdf-toolbar";

  const pageControls = document.createElement("div");
  pageControls.className = "archive-pdf-page-controls";

  const previousPage = document.createElement("button");
  previousPage.type = "button";
  previousPage.className = "archive-pdf-control";
  previousPage.textContent = "<";
  previousPage.setAttribute("aria-label", "Previous page");

  const pageLabel = document.createElement("span");
  pageLabel.className = "archive-pdf-page-label";
  pageLabel.setAttribute("aria-live", "polite");
  pageLabel.textContent = "Page 1 / 1";

  const nextPage = document.createElement("button");
  nextPage.type = "button";
  nextPage.className = "archive-pdf-control";
  nextPage.textContent = ">";
  nextPage.setAttribute("aria-label", "Next page");

  pageControls.append(previousPage, pageLabel, nextPage);

  const zoomControls = document.createElement("div");
  zoomControls.className = "archive-pdf-zoom-controls";

  const zoomOut = document.createElement("button");
  zoomOut.type = "button";
  zoomOut.className = "archive-pdf-control";
  zoomOut.textContent = "-";
  zoomOut.setAttribute("aria-label", "Zoom out");

  const zoomLabel = document.createElement("span");
  zoomLabel.className = "archive-pdf-zoom-label";
  zoomLabel.setAttribute("aria-live", "polite");
  zoomLabel.textContent = "100%";

  const zoomIn = document.createElement("button");
  zoomIn.type = "button";
  zoomIn.className = "archive-pdf-control";
  zoomIn.textContent = "+";
  zoomIn.setAttribute("aria-label", "Zoom in");

  zoomControls.append(zoomOut, zoomLabel, zoomIn);

  const openPdfLink = document.createElement("a");
  openPdfLink.className = "archive-pdf-open-link";
  openPdfLink.href = directFileHref(file);
  openPdfLink.target = "_blank";
  openPdfLink.rel = "noopener";
  openPdfLink.textContent = "Open PDF";

  toolbar.append(pageControls, zoomControls, openPdfLink);

  const pages = document.createElement("div");
  pages.className = "archive-pdf-pages";
  pages.setAttribute("aria-label", `${plainText(file.title)} PDF`);

  const viewport = document.createElement("div");
  viewport.className = "archive-pdf-viewport";
  viewport.append(pages);

  article.append(toolbar, status, viewport);
  renderPdfViewer(file, article, pages, status, {
    pageControls,
    previousPage,
    pageLabel,
    nextPage,
    zoomOut,
    zoomIn,
    zoomLabel,
    viewport
  });
  return article;
}

function pdfViewerIsActive(viewerId, article) {
  return viewerId === activePdfViewerId && article.isConnected;
}

function loadPdfJs() {
  if (window.pdfjsLib) return Promise.resolve(window.pdfjsLib);
  if (pdfJsLoadPromise) return pdfJsLoadPromise;

  pdfJsLoadPromise = new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = pdfJsScriptPath;
    script.async = true;
    script.onload = () => {
      if (window.pdfjsLib) {
        resolve(window.pdfjsLib);
      } else {
        reject(new Error("PDF.js loaded without exposing pdfjsLib."));
      }
    };
    script.onerror = () => reject(new Error(`Unable to load ${pdfJsScriptPath}.`));
    document.head.append(script);
  });

  return pdfJsLoadPromise;
}

async function renderPdfPages(pdfjs, pdf, article, pages, viewerId, renderVersion, zoom) {
  if (!pdfViewerIsActive(viewerId, article)) return;

  const containerWidth = Math.floor(pages.clientWidth);
  if (!containerWidth) return;

  const minimumOutputScale = mobileViewport.matches ? mobilePdfOutputScale : 1.5;
  const outputScale = Math.min(Math.max(window.devicePixelRatio || 1, minimumOutputScale), maxPdfOutputScale);
  // Show the first page immediately on open or language change.
  // Keep the existing pages visible during zoom and resize.
  const nextPages = pages.hasChildNodes() ? document.createDocumentFragment() : pages;

  for (let pageNumber = 1; pageNumber <= pdf.numPages; pageNumber += 1) {
    if (!pdfViewerIsActive(viewerId, article) || renderVersion !== article.dataset.renderVersion) return;

    const page = await pdf.getPage(pageNumber);
    if (!pdfViewerIsActive(viewerId, article) || renderVersion !== article.dataset.renderVersion) return;

    const baseViewport = page.getViewport({ scale: 1 });
    const fitScale = containerWidth / baseViewport.width;
    const scale = fitScale * zoom;
    const viewport = page.getViewport({ scale });

    const canvas = document.createElement("canvas");
    const context = canvas.getContext("2d", { alpha: false });
    const pageShell = document.createElement("figure");
    pageShell.className = "archive-pdf-page";
    pageShell.dataset.pageNumber = String(pageNumber);
    pageShell.setAttribute("aria-label", `Page ${pageNumber} of ${pdf.numPages}`);
    pageShell.style.width = `${Math.floor(viewport.width)}px`;
    pageShell.style.height = `${Math.floor(viewport.height)}px`;

    canvas.width = Math.floor(viewport.width * outputScale);
    canvas.height = Math.floor(viewport.height * outputScale);
    canvas.style.width = `${Math.floor(viewport.width)}px`;
    canvas.style.height = `${Math.floor(viewport.height)}px`;

    const textLayer = document.createElement("div");
    textLayer.className = "archive-pdf-text-layer textLayer";
    textLayer.style.width = `${Math.floor(viewport.width)}px`;
    textLayer.style.height = `${Math.floor(viewport.height)}px`;

    pageShell.append(canvas, textLayer);

    await page.render({
      canvasContext: context,
      viewport,
      transform: outputScale === 1 ? null : [outputScale, 0, 0, outputScale, 0, 0]
    }).promise;
    if (!pdfViewerIsActive(viewerId, article) || renderVersion !== article.dataset.renderVersion) return;

    const textContent = await page.getTextContent();
    if (!pdfViewerIsActive(viewerId, article) || renderVersion !== article.dataset.renderVersion) return;

    await pdfjs.renderTextLayer({
      textContentSource: textContent,
      container: textLayer,
      viewport,
      textDivs: []
    }).promise;
    if (!pdfViewerIsActive(viewerId, article) || renderVersion !== article.dataset.renderVersion) return;
    nextPages.append(pageShell);
  }

  if (nextPages !== pages) pages.replaceChildren(nextPages);
}

async function renderPdfViewer(file, article, pages, status, controls) {
  const viewerId = (activePdfViewerId += 1);
  let pdf = null;
  let zoom = 1;
  let currentPage = 1;
  let isRendering = false;
  let needsRender = false;
  let scrollUpdateFrame = 0;

  try {
    const pdfjs = await loadPdfJs();
    if (!pdfViewerIsActive(viewerId, article)) return;

    pdfjs.GlobalWorkerOptions.workerSrc = pdfJsWorkerPath;
    const loadingTask = pdfjs.getDocument(directFileHref(file));
    pdf = await loadingTask.promise;
    if (!pdfViewerIsActive(viewerId, article)) return;

    status.hidden = true;
    article.removeAttribute("aria-busy");

    const syncZoomControls = () => {
      controls.zoomLabel.textContent = `${Math.round(zoom * 100)}%`;
      controls.zoomOut.disabled = isRendering || zoom <= minPdfZoom + 0.001;
      controls.zoomIn.disabled = isRendering || zoom >= maxPdfZoom - 0.001;
    };
    const syncPageControls = () => {
      const totalPages = pdf?.numPages ?? 1;
      const pageDigits = String(totalPages).length;
      const leadingPlaceholder = "0".repeat(
        Math.max(0, pageDigits - String(currentPage).length)
      );
      controls.pageControls.style.setProperty(
        "--archive-pdf-page-label-width",
        `${8 + pageDigits * 2}ch`
      );
      controls.pageLabel.replaceChildren();
      controls.pageLabel.append("Page ");
      if (leadingPlaceholder) {
        const placeholder = document.createElement("span");
        placeholder.className = "archive-pdf-leading-placeholder";
        placeholder.setAttribute("aria-hidden", "true");
        placeholder.textContent = leadingPlaceholder;
        controls.pageLabel.append(placeholder);
      }
      controls.pageLabel.append(`${currentPage} / ${totalPages}`);
      controls.pageLabel.setAttribute("aria-label", `Page ${currentPage} of ${totalPages}`);
      controls.previousPage.disabled = currentPage <= 1;
      controls.nextPage.disabled = currentPage >= totalPages;
    };
    const updateCurrentPageFromScroll = () => {
      const pageElements = Array.from(pages.querySelectorAll(".archive-pdf-page"));
      if (!pageElements.length) return;

      const viewportRect = controls.viewport.getBoundingClientRect();
      const viewportCenter = viewportRect.top + viewportRect.height / 2;
      let nearestPage = currentPage;
      let nearestDistance = Number.POSITIVE_INFINITY;

      pageElements.forEach((pageElement) => {
        const rect = pageElement.getBoundingClientRect();
        const pageCenter = rect.top + rect.height / 2;
        const distance = Math.abs(pageCenter - viewportCenter);
        if (distance < nearestDistance) {
          nearestDistance = distance;
          nearestPage = Number(pageElement.dataset.pageNumber) || nearestPage;
        }
      });

      if (nearestPage !== currentPage) {
        currentPage = nearestPage;
        syncPageControls();
      }
    };
    const scheduleCurrentPageUpdate = () => {
      if (scrollUpdateFrame) return;
      scrollUpdateFrame = window.requestAnimationFrame(() => {
        scrollUpdateFrame = 0;
        updateCurrentPageFromScroll();
      });
    };
    const scrollToPage = (pageNumber) => {
      const targetPage = pages.querySelector(`[data-page-number="${pageNumber}"]`);
      if (!targetPage) return;
      controls.viewport.scrollTo({
        top: targetPage.offsetTop - pages.offsetTop,
        behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth"
      });
    };

    const renderCurrentSize = async () => {
      if (!pdfViewerIsActive(viewerId, article)) return;
      if (isRendering) {
        needsRender = true;
        return;
      }
      isRendering = true;
      syncZoomControls();
      const renderVersion = String((pdfRenderSequence += 1));
      const hasRenderedPages = pages.hasChildNodes();
      let renderStatusTimeout = null;
      article.dataset.renderVersion = renderVersion;
      status.textContent = "Rendering PDF";
      if (hasRenderedPages) {
        status.hidden = true;
        renderStatusTimeout = window.setTimeout(() => {
          if (pdfViewerIsActive(viewerId, article) && renderVersion === article.dataset.renderVersion) {
            status.hidden = false;
          }
        }, pdfRenderStatusDelay);
      } else {
        status.hidden = false;
      }
      try {
        await renderPdfPages(pdfjs, pdf, article, pages, viewerId, renderVersion, zoom);
        if (pdfViewerIsActive(viewerId, article) && renderVersion === article.dataset.renderVersion) {
          status.hidden = true;
          updateCurrentPageFromScroll();
          syncPageControls();
        }
      } finally {
        if (renderStatusTimeout) window.clearTimeout(renderStatusTimeout);
        isRendering = false;
        syncZoomControls();
      }
      if (needsRender && pdfViewerIsActive(viewerId, article)) {
        needsRender = false;
        await renderCurrentSize();
      }
    };

    const changeZoom = async (step) => {
      if (isRendering) return;
      const nextZoom = Math.max(minPdfZoom, Math.min(maxPdfZoom, zoom + step));
      if (Math.abs(nextZoom - zoom) < 0.001) return;

      const scrollRange = controls.viewport.scrollHeight - controls.viewport.clientHeight;
      const previousScrollRatio = scrollRange > 0 ? controls.viewport.scrollTop / scrollRange : 0;
      zoom = Math.round(nextZoom * 10) / 10;
      syncZoomControls();
      await renderCurrentSize();

      const nextScrollRange = controls.viewport.scrollHeight - controls.viewport.clientHeight;
      controls.viewport.scrollTop = previousScrollRatio * nextScrollRange;
      updateCurrentPageFromScroll();
    };

    controls.zoomOut.addEventListener("click", () => {
      changeZoom(-pdfZoomStep).catch((error) => {
        console.error("PDF zoom unavailable", error);
      });
    });
    controls.zoomIn.addEventListener("click", () => {
      changeZoom(pdfZoomStep).catch((error) => {
        console.error("PDF zoom unavailable", error);
      });
    });
    controls.previousPage.addEventListener("click", () => {
      scrollToPage(Math.max(1, currentPage - 1));
    });
    controls.nextPage.addEventListener("click", () => {
      scrollToPage(Math.min(pdf.numPages, currentPage + 1));
    });
    controls.viewport.addEventListener("scroll", scheduleCurrentPageUpdate, { passive: true });

    syncZoomControls();
    syncPageControls();
    await renderCurrentSize();
  } catch (error) {
    console.error("PDF preview unavailable", error);
    if (!pdfViewerIsActive(viewerId, article)) return;
    article.removeAttribute("aria-busy");
    status.hidden = false;
    status.textContent = "PDF preview unavailable. Use Open PDF to view the file.";
  }
}
