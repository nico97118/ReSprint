const tabButtons = Array.from(document.querySelectorAll("[data-report-tab]"));
const tabPanels = Array.from(document.querySelectorAll("[data-report-panel]"));

function activateTab(activeTab) {
  tabButtons.forEach((button) => {
    const active = button === activeTab;
    button.setAttribute("aria-selected", String(active));
    button.tabIndex = active ? 0 : -1;
  });
  const panelId = activeTab.getAttribute("aria-controls");
  tabPanels.forEach((panel) => {
    panel.hidden = panel.id !== panelId;
    if (!panel.hidden) {
      panel.dispatchEvent(new Event("report:shown"));
    }
  });
}

tabButtons.forEach((button, index) => {
  button.addEventListener("click", () => {
    activateTab(button);
  });
  button.addEventListener("keydown", (event) => {
    const last = tabButtons.length - 1;
    let next;
    switch (event.key) {
      case "ArrowLeft":
        next = index === 0 ? last : index - 1;
        break;
      case "ArrowRight":
        next = index === last ? 0 : index + 1;
        break;
      case "Home":
        next = 0;
        break;
      case "End":
        next = last;
        break;
      default:
        return;
    }
    event.preventDefault();
    const nextTab = tabButtons[next];
    activateTab(nextTab);
    nextTab.focus();
  });
});
if (tabButtons.length) {
  activateTab(tabButtons[0]);
}

document.querySelectorAll("[data-report-disclosure-content]").forEach((content) => {
  const disclosure = content.parentElement;
  function showContent() {
    if (disclosure.open) {
      content.dispatchEvent(new Event("report:shown"));
    }
  }
  disclosure.addEventListener("toggle", showContent);
  showContent();
});

const exportMenu = document.querySelector("[data-report-export]");
const exportFormats = {
  json: {
    extension: "json",
    sourceId: "report-export-json",
    type: "application/json;charset=utf-8",
  },
  markdown: {
    extension: "md",
    sourceId: "report-export-markdown",
    type: "text/markdown;charset=utf-8",
  },
};

if (exportMenu) {
  exportMenu.querySelectorAll("[data-export-option]").forEach((button) => {
    button.addEventListener("click", () => {
      const format = button.dataset.exportOption;
      const exportConfig = exportFormats[format];
      if (!exportConfig) {
        return;
      }

      const source = document.getElementById(exportConfig.sourceId);
      if (!source) {
        return;
      }

      const content = format === "markdown" ? JSON.parse(source.textContent) : source.textContent;
      const blob = new Blob([content], {
        type: exportConfig.type,
      });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `${exportMenu.dataset.exportBasename}.${exportConfig.extension}`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      exportMenu.open = false;
    });
  });
}

const copyJqlButton = document.querySelector("[data-copy-jql]");

if (copyJqlButton) {
  let copyFeedbackTimeout;

  copyJqlButton.addEventListener("click", async () => {
    const source = document.querySelector("[data-jql-text]");
    if (!source || !navigator.clipboard) {
      return;
    }

    await navigator.clipboard.writeText(source.textContent.trim());

    const icon = copyJqlButton.querySelector(".mdi");
    if (!icon) {
      return;
    }

    const copyLabel =
      copyJqlButton.dataset.copyLabel ||
      copyJqlButton.getAttribute("aria-label");
    const copiedLabel = copyJqlButton.dataset.copiedLabel || copyLabel;

    window.clearTimeout(copyFeedbackTimeout);
    icon.classList.remove("mdi-content-copy");
    icon.classList.add("mdi-check");
    copyJqlButton.classList.add("icon-button-success");
    copyJqlButton.setAttribute("aria-label", copiedLabel);

    copyFeedbackTimeout = window.setTimeout(() => {
      icon.classList.remove("mdi-check");
      icon.classList.add("mdi-content-copy");
      copyJqlButton.classList.remove("icon-button-success");
      copyJqlButton.setAttribute("aria-label", copyLabel || "");
    }, 1400);
  });
}
