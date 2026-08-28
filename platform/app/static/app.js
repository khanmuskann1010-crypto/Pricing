document.addEventListener("DOMContentLoaded", () => {
  const steps = Array.from(document.querySelectorAll(".step"));
  const dots = Array.from(document.querySelectorAll(".step-dot"));
  let current = 0;

  function showStep(index) {
    steps.forEach((el, i) => el.classList.toggle("active", i === index));
    dots.forEach((el, i) => {
      el.classList.toggle("bg-emerald-600", i <= index);
      el.classList.toggle("bg-stone-200", i > index);
    });
    current = index;
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function currentStepValid() {
    const fields = steps[current].querySelectorAll("input, select, textarea");
    for (const f of fields) {
      if (!f.checkValidity()) {
        f.reportValidity();
        return false;
      }
    }
    return true;
  }

  document.querySelectorAll("[data-next]").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (!currentStepValid()) return;
      showStep(Math.min(current + 1, steps.length - 1));
    });
  });
  document.querySelectorAll("[data-back]").forEach((btn) => {
    btn.addEventListener("click", () => showStep(Math.max(current - 1, 0)));
  });

  if (steps.length) showStep(0);

  // Show the seniority question only for services that actually price by
  // seniority -- avoids asking an irrelevant question for e.g. a flat
  // monthly retainer service.
  const serviceSelect = document.getElementById("service_id");
  const seniorityField = document.getElementById("seniority-field");
  function syncSeniorityVisibility() {
    if (!serviceSelect || !seniorityField) return;
    const opt = serviceSelect.selectedOptions[0];
    const supports = opt && opt.dataset.supportsSeniority === "true";
    seniorityField.style.display = supports ? "" : "none";
  }
  if (serviceSelect) {
    serviceSelect.addEventListener("change", syncSeniorityVisibility);
    syncSeniorityVisibility();
  }

  // A percentage-of-salary service (e.g. "18% of first-year salary") has
  // no currency to convert -- hide the currency picker and adjust the
  // current-price hint so it doesn't imply money for those services.
  const currencyField = document.getElementById("currency-field");
  const currentPriceHint = document.getElementById("current-price-hint");
  function syncCurrencyVisibility() {
    if (!serviceSelect || !currencyField) return;
    const opt = serviceSelect.selectedOptions[0];
    const isPercentage = opt && opt.dataset.billingUnit === "percentage_of_salary";
    currencyField.style.display = isPercentage ? "none" : "";
    if (currentPriceHint) {
      currentPriceHint.textContent = isPercentage
        ? "Enter as a percentage, e.g. 20 for 20%."
        : "Same unit as the service you selected (e.g. monthly), in the currency you picked above.";
    }
  }
  if (serviceSelect) {
    serviceSelect.addEventListener("change", syncCurrencyVisibility);
    syncCurrencyVisibility();
  }

  // Prevent a double-submit (double-click, slow network) and give visible feedback.
  const form = document.getElementById("estimate-form");
  const submitBtn = document.getElementById("submit-btn");
  if (form && submitBtn) {
    form.addEventListener("submit", () => {
      submitBtn.disabled = true;
      submitBtn.textContent = "Calculating...";
    });
  }
});
