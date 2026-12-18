const modal = document.querySelector("#entryModal");
const modalTitle = document.querySelector("#modalTitle");
const entryForm = document.querySelector("#entryForm");
const toast = document.querySelector("#toast");
let selectedCampaign = "";
let backendAvailable = false;
let otpVerified = false;

async function detectBackend() {
  try {
    const response = await fetch("/api/admin/me", {cache: "no-store"});
    backendAvailable = response.status === 401 || response.ok;
  } catch {
    backendAvailable = false;
  }
  document.querySelector("#otpRequest").style.display = backendAvailable ? "block" : "none";
  document.querySelector("#otpField").style.display = backendAvailable ? "block" : "none";
  if (backendAvailable) entryForm.elements.otp.required = true;
}

detectBackend();

document.querySelector("#otpRequest").addEventListener("click", async () => {
  const phone = entryForm.elements.phone.value.trim();
  if (!/^01[3-9][0-9]{8}$/.test(phone)) {
    toast.textContent = "প্রথমে সঠিক মোবাইল নম্বর দিন";
    toast.classList.add("show");
    window.setTimeout(() => toast.classList.remove("show"), 3000);
    return;
  }
  try {
    const response = await fetch("/api/otp/request", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({phone}),
    });
    const body = await response.json();
    if (!response.ok) throw new Error(body.error || "OTP পাঠানো যায়নি");
    toast.textContent = "OTP আপনার নম্বরে পাঠানো হয়েছে";
    toast.classList.add("show");
    window.setTimeout(() => toast.classList.remove("show"), 3500);
  } catch (error) {
    toast.textContent = error.message;
    toast.classList.add("show");
  }
});

document.querySelectorAll(".join-button").forEach((button) => {
  button.addEventListener("click", () => {
    selectedCampaign = button.dataset.title;
    modalTitle.textContent = `${selectedCampaign} - অংশ নিন`;
    modal.classList.add("open");
    modal.setAttribute("aria-hidden", "false");
    entryForm.elements.name.focus();
  });
});

document.querySelector(".modal-close").addEventListener("click", closeModal);
modal.addEventListener("click", (event) => {
  if (event.target === modal) closeModal();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") closeModal();
});

function closeModal() {
  modal.classList.remove("open");
  modal.setAttribute("aria-hidden", "true");
}

entryForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const name = entryForm.elements.name.value.trim();
  const phone = entryForm.elements.phone.value;
  if (!/^01[3-9][0-9]{8}$/.test(phone)) {
    toast.textContent = "সঠিক ১১ সংখ্যার মোবাইল নম্বর লিখুন";
    toast.classList.add("show");
    window.setTimeout(() => toast.classList.remove("show"), 3500);
    return;
  }

  if (backendAvailable) {
    const otp = entryForm.elements.otp.value.trim();
    if (!/^[0-9]{6}$/.test(otp)) {
      toast.textContent = "৬ সংখ্যার OTP লিখুন";
      toast.classList.add("show");
      window.setTimeout(() => toast.classList.remove("show"), 3500);
      return;
    }
    try {
      const verifyResponse = await fetch("/api/otp/verify", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({phone, code: otp}),
      });
      const verifyBody = await verifyResponse.json();
      if (!verifyResponse.ok) throw new Error(verifyBody.error || "OTP ভুল");

      const entryResponse = await fetch("/api/entries", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({
          campaign: selectedCampaign,
          name,
          phone,
          otp_verified: true,
        }),
      });
      const entryBody = await entryResponse.json();
      if (!entryResponse.ok) throw new Error(entryBody.error || "আবেদন গ্রহণ হয়নি");
    } catch (error) {
      toast.textContent = error.message;
      toast.classList.add("show");
      window.setTimeout(() => toast.classList.remove("show"), 3500);
      return;
    }
  }

  let submissions = [];
  try {
    submissions = JSON.parse(localStorage.getItem("jitunbdEntries") || "[]");
  } catch {
    submissions = [];
  }
  submissions.push({
    campaign: selectedCampaign,
    name,
    createdAt: new Date().toISOString()
  });
  localStorage.setItem("jitunbdEntries", JSON.stringify(submissions));
  closeModal();
  entryForm.reset();
  toast.textContent = `${name}, আপনার অংশগ্রহণ সফলভাবে গ্রহণ করা হয়েছে`;
  toast.classList.add("show");
  window.setTimeout(() => toast.classList.remove("show"), 3500);
});

document.querySelectorAll(".filter").forEach((button) => {
  button.addEventListener("click", () => {
    document.querySelector(".filter.active")?.classList.remove("active");
    button.classList.add("active");
    const filter = button.dataset.filter;
    document.querySelectorAll(".campaign-card").forEach((card) => {
      card.classList.toggle("hidden", filter !== "all" && card.dataset.category !== filter);
    });
  });
});

function updateCountdowns() {
  document.querySelectorAll(".countdown").forEach((countdown) => {
    const end = new Date(countdown.dataset.end).getTime();
    const remaining = Math.max(0, end - Date.now());
    const days = Math.floor(remaining / 86400000);
    const hours = Math.floor((remaining % 86400000) / 3600000);
    const minutes = Math.floor((remaining % 3600000) / 60000);
    countdown.querySelector('[data-unit="days"]').textContent = String(days).padStart(2, "0");
    countdown.querySelector('[data-unit="hours"]').textContent = String(hours).padStart(2, "0");
    countdown.querySelector('[data-unit="minutes"]').textContent = String(minutes).padStart(2, "0");
  });
}

updateCountdowns();
window.setInterval(updateCountdowns, 60000);

document.querySelector("#profileButton").addEventListener("click", () => {
  toast.textContent = "ডেমো অ্যাকাউন্টে লগইন প্রয়োজন নেই";
  toast.classList.add("show");
  window.setTimeout(() => toast.classList.remove("show"), 3000);
});

document.querySelectorAll("[data-info]").forEach((button) => {
  button.addEventListener("click", () => {
    const privacy = button.dataset.info === "privacy";
    toast.textContent = privacy
      ? "গোপনীয়তা: ফোন নম্বর কোথাও সংরক্ষণ করা হয় না"
      : "শর্তাবলী: এই সাইটটি সম্পূর্ণ ডেমো";
    toast.classList.add("show");
    window.setTimeout(() => toast.classList.remove("show"), 3500);
  });
});
