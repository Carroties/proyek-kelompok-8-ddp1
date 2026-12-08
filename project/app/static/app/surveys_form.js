(() => {
    const ESTIMATE_URL = document.body.dataset.estimateUrl;
    const IS_AUTHENTICATED = document.body.dataset.isAuthenticated === "true";
    const LOGIN_URL = document.body.dataset.loginUrl;

    const surveyForm = document.getElementById("survey-form");
    const estimateSummary = document.getElementById("estimate-summary");
    const quotaSelect = document.getElementById("quota-select");
    const openFormBtn = document.getElementById("open-form");

    if (!surveyForm || !estimateSummary || !quotaSelect || !openFormBtn) return;

    function getCookie(name) {
        const match = document.cookie.match(new RegExp(`(?:^|; )${name}=([^;]*)`));
        return match ? decodeURIComponent(match[1]) : "";
    }

    function formatRupiah(num) {
        return `Rp${Number(num).toLocaleString("id-ID")}`;
    }

    async function refreshEstimate() {
        const fd = new FormData(surveyForm);
        const payload = {
            q_pilihan: fd.get("q_pilihan") || 0,
            q_skala: fd.get("q_skala") || 0,
            q_grid: fd.get("q_grid") || 0,
            q_singkat: fd.get("q_singkat") || 0,
            q_esai: fd.get("q_esai") || 0,
        };

        try {
            const res = await fetch(ESTIMATE_URL, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": getCookie("csrftoken"),
                },
                body: JSON.stringify(payload),
            });
            const data = await res.json();
            if (!res.ok) {
                estimateSummary.textContent = data.error || "Isi minimal 1 pertanyaan.";
                quotaSelect.replaceChildren();
                return;
            }

            estimateSummary.textContent =
                `Estimasi: ${data.estimasi} menit (± ${data.duration_minutes} menit) · Poin dasar ${data.poin_dasar} poin/responden`;
            const prev = quotaSelect.value;
            quotaSelect.replaceChildren(
                ...data.options.map((opt) => {
                    const option = document.createElement("option");
                    option.textContent = `${opt.target} responden — ${formatRupiah(opt.harga)}`;
                    option.value = opt.target;
                    return option;
                })
            );
            if (prev && [...quotaSelect.options].some((o) => o.value === prev)) {
                quotaSelect.value = prev;
            }
        } catch (error) {
            estimateSummary.textContent = "Gagal menghitung estimasi.";
            console.error(error);
        }
    }

    for (const name of ["q_pilihan", "q_skala", "q_grid", "q_singkat", "q_esai"]) {
        if (surveyForm.elements[name]) {
            surveyForm.elements[name].addEventListener("input", refreshEstimate);
        }
    }

    openFormBtn.addEventListener(
        "click",
        (event) => {
            if (!IS_AUTHENTICATED) {
                event.stopImmediatePropagation();
                window.location.href = LOGIN_URL;
                return;
            }
            refreshEstimate();
        },
        { capture: true }
    );
})();
