// Alamat API diambil dari atribut data-api-url di <body> (diisi Django)
const API_URL = document.body.dataset.apiUrl;

const list = document.getElementById("survey-list");
const statusText = document.getElementById("status");
const filterForm = document.getElementById("filter-form");

const dialog = document.getElementById("survey-dialog");
const surveyForm = document.getElementById("survey-form");
const formError = document.getElementById("form-error");

const detailDialog = document.getElementById("detail-dialog");
const detailTitle = document.getElementById("detail-title");
const detailBy = document.getElementById("detail-by");
const detailFacts = document.getElementById("detail-facts");
const detailReward = document.getElementById("detail-reward");
const detailLink = document.getElementById("detail-link");

/* ---------- Bantuan kecil ---------- */

function getCookie(name) {
    const match = document.cookie.match(new RegExp(`(?:^|; )${name}=([^;]*)`));
    return match ? decodeURIComponent(match[1]) : "";
}

function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
}

function isSafeLink(link) {
    try {
        const url = new URL(link);
        return url.protocol === "http:" || url.protocol === "https:";
    } catch {
        return false;
    }
}

function daysLeft(expiresAt) {
    const ms = new Date(expiresAt) - new Date();
    const days = Math.ceil(ms / (1000 * 60 * 60 * 24));
    if (days <= 1) return "Hari terakhir";
    return `Sisa ${days} hari`;
}

/* ---------- Ringkasan kartu saat diklik ---------- */

function openDetailDialog(survey) {
    detailTitle.textContent = survey.title;
    detailBy.textContent = `oleh ${survey.sender_name} (${survey.contact})`;

    detailFacts.replaceChildren();
    const addFact = (label, value) => {
        detailFacts.append(el("dt", "", label), el("dd", "", value));
    };
    addFact("Durasi", `± ${survey.duration_minutes} menit`);
    addFact("Butuh", `${survey.quota} responden`);
    addFact("Prodi", survey.target_prodi || "Semua prodi");
    addFact("Angkatan", survey.target_angkatan || "Semua angkatan");
    addFact("Batas waktu", daysLeft(survey.expires_at));

    if (survey.reward) {
        detailReward.textContent = `Insentif: ${survey.reward}`;
        detailReward.hidden = false;
    } else {
        detailReward.hidden = true;
    }

    if (isSafeLink(survey.link)) {
        detailLink.href = survey.link;
        detailLink.hidden = false;
    } else {
        detailLink.hidden = true;
    }

    detailDialog.showModal();
}

document.getElementById("close-detail").addEventListener("click", () => detailDialog.close());

/* ---------- Menampilkan satu kertas survei ---------- */

function renderFlyer(survey, isNew = false) {
    const item = el("li", "flyer");
    const tilt = ((survey.id * 37) % 5 - 2) * 0.7;
    item.style.setProperty("--tilt", `${tilt}deg`);
    if (survey.id % 3 === 0) item.classList.add("is-yellow");
    if (isNew) item.classList.add("is-new");

    item.append(el("h2", "", survey.title));
    item.append(el("p", "by", `oleh ${survey.sender_name}`));
    if (survey.push_aktif) {
        item.append(el("p", "badge-push", `Bonus +${survey.bonus} poin`));
    }

    const facts = el("dl", "facts");
    const addFact = (label, value) => {
        facts.append(el("dt", "", label), el("dd", "", value));
    };
    addFact("Durasi", `± ${survey.duration_minutes} menit`);
    addFact("Butuh", `${survey.quota} responden`);
    addFact("Prodi", survey.target_prodi || "Semua prodi");
    addFact("Angkatan", survey.target_angkatan || "Semua angkatan");
    addFact("Kontak", survey.contact);
    if (survey.poin_per_klaim) {
        const bonus = survey.bonus ? ` (+${survey.bonus} bonus)` : "";
        addFact("Poin", `${survey.poin_per_klaim}${bonus}`);
    }
    item.append(facts);

    if (survey.reward) {
        item.append(el("p", "reward", `Insentif: ${survey.reward}`));
    }

    const footer = el("div", "flyer-footer");
    footer.append(el("span", "", daysLeft(survey.expires_at)));
    if (isSafeLink(survey.link)) {
        const link = el("a", "", "Isi survei");
        link.href = survey.link;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        footer.append(link);
    }
    item.append(footer);

    // Kotak klaim kode: dikirim ke claim_api (views.py) -> proses_klaim (klaim.py)
    const claim = el("form", "claim");
    const codeInput = el("input");
    codeInput.name = "code";
    codeInput.placeholder = "Kode";
    codeInput.setAttribute("aria-label", "Kode penyelesaian");
    const claimButton = el("button", "btn btn-yellow", "Klaim insentif");
    claimButton.type = "submit";
    claim.append(codeInput, claimButton);
    item.append(claim);

    const claimMessage = el("p", "claim-message");
    claimMessage.setAttribute("role", "status");
    item.append(claimMessage);

    // Survei milik sendiri: kotak klaim tidak ditampilkan
    const userId = document.body.dataset.userId;
    if (userId && String(survey.owner_id) === userId) {
        claim.remove();
        claimMessage.textContent = "Ini surveimu, jadi tidak bisa kamu klaim.";
    }

    claim.addEventListener("submit", async (event) => {
        event.preventDefault();
        const code = codeInput.value.trim();
        if (!code) {
            claimMessage.textContent = "Isi dulu kodenya.";
            codeInput.focus();
            return;
        }

        claimButton.disabled = true;
        claimMessage.textContent = "Memeriksa kode...";
        try {
            const response = await fetch(`${API_URL}${survey.id}/klaim/`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": getCookie("csrftoken"),
                },
                body: JSON.stringify({ code }),
            });
            const result = await response.json();
            claimMessage.textContent = result.pesan;
            if (result.ok) {
                codeInput.value = "";
                codeInput.disabled = true;
                return; // tombol tetap mati: satu survei cuma bisa diklaim sekali
            }
            if (result.sisa_coba === 0) {
                codeInput.disabled = true;
                return;
            }
        } catch (error) {
            claimMessage.textContent = "Tidak tersambung ke server. Pastikan server Django sedang jalan.";
            console.error(error);
        }
        claimButton.disabled = false;
    });

    item.addEventListener("click", (event) => {
        if (event.target.closest("a, button, input, form.claim")) return;
        openDetailDialog(survey);
    });

    return item;
}

/* ---------- Mengambil daftar survei (GET) ---------- */

async function loadSurveys(newId = null) {
    const params = new URLSearchParams();
    for (const [key, value] of new FormData(filterForm)) {
        if (value.trim()) params.set(key, value.trim());
    }

    statusText.textContent = "Memuat survei...";
    try {
        const response = await fetch(`${API_URL}?${params}`);
        if (!response.ok) throw new Error(response.status);
        const data = await response.json();

        list.replaceChildren(...data.surveys.map((s) => renderFlyer(s, s.id === newId)));

        if (data.surveys.length === 0) {
            statusText.textContent = params.toString()
                ? "Belum ada survei yang cocok. Coba hapus sebagian filter."
                : "Papan masih kosong. Tempel survei pertama lewat tombol Pasang survei.";
        } else {
            statusText.textContent = `${data.surveys.length} survei sedang mencari responden.`;
        }
    } catch (error) {
        statusText.textContent = "Daftar survei gagal dimuat. Pastikan server Django sedang jalan, lalu muat ulang halaman.";
        console.error(error);
    }
}

let typingTimer;
filterForm.addEventListener("input", () => {
    clearTimeout(typingTimer);
    typingTimer = setTimeout(loadSurveys, 300);
});
filterForm.addEventListener("submit", (event) => {
    event.preventDefault();
    loadSurveys();
});

/* ---------- Form pasang survei (POST) ---------- */

document.getElementById("open-form").addEventListener("click", () => {
    formError.textContent = "";
    dialog.showModal();
});
document.getElementById("close-form").addEventListener("click", () => dialog.close());

surveyForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    formError.textContent = "";

    if (!surveyForm.checkValidity()) {
        const firstInvalid = surveyForm.querySelector(":invalid");
        const label = firstInvalid.closest(".field").querySelector("span").firstChild.textContent.trim();
        formError.textContent = `Periksa lagi isian "${label}".`;
        firstInvalid.focus();
        return;
    }

    const data = Object.fromEntries(new FormData(surveyForm));
    const submitButton = surveyForm.querySelector("[type=submit]");
    submitButton.disabled = true;

    try {
        const response = await fetch(API_URL, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": getCookie("csrftoken"),
            },
            body: JSON.stringify(data),
        });
        const result = await response.json();

        if (!response.ok) {
            formError.textContent = result.error || "Survei gagal ditempel. Coba lagi.";
            return;
        }

        surveyForm.reset();
        dialog.close();
        filterForm.reset();
        await loadSurveys(result.id);
    } catch (error) {
        formError.textContent = "Tidak tersambung ke server. Pastikan server Django sedang jalan.";
        console.error(error);
    } finally {
        submitButton.disabled = false;
    }
});

/* ---------- Mulai ---------- */
loadSurveys();
